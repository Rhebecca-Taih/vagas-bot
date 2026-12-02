import html
import re
import time
import unicodedata
from datetime import date
from urllib.parse import urljoin, urlparse

import requests

from configuracao import carregar
from fontes.base import Scraper, Vaga

PAUSA_ENTRE_REQUISICOES = 1.0
MAX_SCRIPTS_POR_PAGINA = 6
TAMANHO_MAXIMO_SCRIPT = 3_000_000
JANELA_APOS_INSCRICOES = 45
MAX_DIAS_A_FRENTE_SEM_ANO = 120

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

MESES = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
    "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}
INSCRICOES = re.compile(r"(?i)inscri[çc](?:[õo]es|[ãa]o)")
DATA_NUMERICA = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
DATA_POR_EXTENSO = re.compile(
    r"(?i)\b(\d{1,2})(?:º)?\s+de\s+(" + "|".join(MESES) + r")(?:\s+de\s+(\d{4}))?\b"
)
# nunca ler a página só pelo texto visível > Nubank e iFood montam o texto por JavaScript
SCRIPT_LOCAL = re.compile(r"""<script[^>]+src=["']([^"']+\.js)["']|["'](\.?/?assets/[\w.-]+\.js)["']""")


def _programas() -> list[tuple[str, str]]:
    programas = []
    for item in carregar.PROGRAMAS_MONITORADOS:
        nome, _, url = item.partition("|")
        if nome.strip() and url.strip():
            programas.append((nome.strip(), url.strip()))
    return programas


def _slug(texto: str) -> str:
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


def _data_sem_ano(dia: int, mes: int, hoje: date) -> date | None:
    # nunca escolher só o ano mais próximo > texto antigo "até 02/05" viraria maio do ano que vem
    for ano in (hoje.year + 1, hoje.year, hoje.year - 1):
        try:
            data = date(ano, mes, dia)
        except ValueError:
            return None
        if (data - hoje).days <= MAX_DIAS_A_FRENTE_SEM_ANO:
            return data
    return None


def _data(dia: str, mes: int, ano: str | None, hoje: date) -> date | None:
    if not 1 <= mes <= 12:
        return None
    if ano:
        ano_int = int(ano) + (2000 if len(ano) == 2 else 0)
        try:
            return date(ano_int, mes, int(dia))
        except ValueError:
            return None
    return _data_sem_ano(int(dia), mes, hoje)


def _texto_legivel(bruto: str) -> str:
    bruto = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), bruto)
    bruto = html.unescape(html.unescape(bruto))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", bruto))


def fins_de_inscricao(texto: str, hoje: date) -> list[date]:
    # nunca pegar a primeira data da janela > em "de 05/10 a 04/11" o fim é a última
    fins = []
    for m in INSCRICOES.finditer(texto):
        janela = texto[m.end():m.end() + JANELA_APOS_INSCRICOES]
        if re.search(r"(?i)encerrad", janela):
            continue
        achadas = [(d.start(), _data(d.group(1), int(d.group(2)), d.group(3), hoje))
                   for d in DATA_NUMERICA.finditer(janela)]
        achadas += [(d.start(), _data(d.group(1), MESES[d.group(2).lower()], d.group(3), hoje))
                    for d in DATA_POR_EXTENSO.finditer(janela)]
        achadas = [a for a in achadas if a[1]]
        if achadas:
            fins.append(max(achadas)[1])
    return fins


class ScraperProgramas(Scraper):
    nome_fonte = "programas"

    def __init__(self) -> None:
        self.sessao = requests.Session()
        self.sessao.headers.update(HEADERS)

    def _get(self, url: str) -> str:
        resp = self.sessao.get(url, timeout=30)
        time.sleep(PAUSA_ENTRE_REQUISICOES)
        resp.raise_for_status()
        # nunca confiar no padrão do requests sem charset > lê UTF-8 como ISO-8859-1 e "Inscrições" some
        if "charset" not in resp.headers.get("content-type", "").lower():
            resp.encoding = "utf-8"
        return resp.text

    def _conteudo(self, url: str) -> str:
        pagina = self._get(url)
        partes = [pagina]
        host = urlparse(url).netloc
        pendentes = [m.group(1) or m.group(2) for m in SCRIPT_LOCAL.finditer(pagina)]
        vistos = set()
        while pendentes and len(vistos) < MAX_SCRIPTS_POR_PAGINA:
            endereco = urljoin(url, pendentes.pop(0).lstrip("."))
            if endereco in vistos or urlparse(endereco).netloc != host:
                continue
            vistos.add(endereco)
            try:
                script = self._get(endereco)
            except requests.RequestException:
                continue
            if len(script) > TAMANHO_MAXIMO_SCRIPT or "vendor" in endereco or "antd" in endereco:
                continue
            partes.append(script)
            pendentes += [m.group(2) for m in SCRIPT_LOCAL.finditer(script) if m.group(2)]
        return _texto_legivel("\n".join(partes))

    def buscar_vagas(self) -> list[Vaga]:
        hoje = date.today()
        vagas = []
        for nome, url in _programas():
            try:
                texto = self._conteudo(url)
            except requests.RequestException as exc:
                print(f"[programas] erro em um programa: {type(exc).__name__}")
                continue
            abertas = [fim for fim in fins_de_inscricao(texto, hoje) if fim >= hoje]
            if not abertas:
                continue
            fim = max(abertas)
            vagas.append(Vaga(
                id=f"programa_{_slug(nome)}_{fim.isoformat()}",
                titulo=f"Programa de estágio {nome}: inscrições abertas",
                empresa=nome,
                local="Ver locais no programa",
                link=url,
                fonte=self.nome_fonte,
                descricao=texto,
                fim_inscricao=fim,
                eh_estagio=True,
                programa=True,
            ))
        return vagas


if __name__ == "__main__":
    hoje = date.today()
    scraper = ScraperProgramas()
    for nome, url in _programas():
        texto = scraper._conteudo(url)
        fins = sorted(set(fins_de_inscricao(texto, hoje)))
        situacao = "ABERTO" if any(f >= hoje for f in fins) else "fechado"
        print(f"{nome:18} | {situacao:7} | fins encontrados: {[f.isoformat() for f in fins]}")
