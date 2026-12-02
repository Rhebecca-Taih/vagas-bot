import html
import json
import random
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

import requests

from configuracao import carregar
from envio import historico
from fontes.base import NIVEL_ENTRADA, Scraper, Vaga

API = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
API_DETALHE = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"
GEO_BRASIL = "106057199"
ULTIMA_SEMANA = "r604800"
REMOTO_BRASIL = {"geoId": GEO_BRASIL, "f_WT": "2"}

INTERVALO_MINIMO = timedelta(hours=3)  # nunca reduzir > risco de bloqueio do IP
ARQUIVO_ULTIMA_EXECUCAO = Path(__file__).resolve().parent.parent / "dados" / "linkedin_ultima_busca.txt"
ARQUIVO_CACHE = Path(__file__).resolve().parent.parent / "dados" / "cache_linkedin.json"
VALIDADE_CACHE = timedelta(days=14)
ARQUIVO_CURSOR = Path(__file__).resolve().parent.parent / "dados" / "linkedin_cursor.txt"

# nunca menos de 6 s > com 2 s o LinkedIn bloqueia (429) depois de poucas páginas
PAUSA_ENTRE_REQUISICOES = (6.0, 10.0)
PAUSA_APOS_429 = 30.0
POR_PAGINA = 10
MAX_DETALHES_POR_BUSCA = 40

ENCERRADA = re.compile(r"(?i)no longer accepting applications|n[ãa]o aceita mais candidaturas")
HIBRIDO = re.compile(r"(?i)\bh[ií]br[ií]d[oa]s?\b|\bhybrid\b")
REMOTO = re.compile(
    r"(?i)\bremot[oa]s?\b|\bhome[- ]?office\b|\bteletrabalho\b|\bremote\b|\bwork from home\b"
    r"|qualquer\s+lugar\s+do\s+(?:brasil|pa[íi]s)"
)
PRESENCIAL = re.compile(r"(?i)\bpresencia(?:l|is)\b|\bon-?site\b")

# nunca deixar menção solta vencer rótulo > "suporte presencial e remoto" numa vaga marcada "Presencial"
ROTULO_MODALIDADE = re.compile(
    r"(?im)^\s*(?:100%\s*)?(presencial|remoto|h[ií]br[ií]do|home[- ]?office)\s*$"
    r"|\b(?:modalidade|modelo|regime|formato|local|tipo)(?:\s+de\s+trabalho)?\s*[:\-–]\s*(?:100%\s*)?"
    r"(presencial|remoto|h[ií]br[ií]do|home[- ]?office)\b"
    r"|\|\s*(?:100%\s*)?(presencial|remoto|h[ií]br[ií]do|home[- ]?office)\s*(?:\||$)"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/128.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


class Consulta(NamedTuple):
    palavras: str
    filtros: dict
    paginas: int


def _consultas() -> list[Consulta]:
    consultas = [
        Consulta("estágio desenvolvedor", REMOTO_BRASIL, 3),
        Consulta("estágio TI", REMOTO_BRASIL, 2),
        Consulta("estágio dados", REMOTO_BRASIL, 1),
        Consulta("trainee desenvolvedor", REMOTO_BRASIL, 1),
        Consulta("desenvolvedor júnior", REMOTO_BRASIL, 2),
    ]
    if carregar.CIDADE_BASE:
        na_cidade = {"location": f"{carregar.CIDADE_BASE}, Brasil", "distance": "10"}
        consultas += [Consulta("estágio", na_cidade, 3), Consulta("júnior", na_cidade, 1)]
    return consultas


def _texto(card: str, classe: str) -> str:
    m = re.search(rf'class="[^"]*{classe}[^"]*"[^>]*>(.*?)</', card, re.S)
    if not m:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip()


def _pode_executar_agora() -> bool:
    if not ARQUIVO_ULTIMA_EXECUCAO.exists():
        return True
    try:
        ultima = datetime.fromisoformat(ARQUIVO_ULTIMA_EXECUCAO.read_text().strip())
    except ValueError:
        return True
    return datetime.now() - ultima >= INTERVALO_MINIMO


def _registrar_execucao() -> None:
    ARQUIVO_ULTIMA_EXECUCAO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_ULTIMA_EXECUCAO.write_text(datetime.now().isoformat(timespec="seconds"))


def _modalidade(titulo: str, descricao: str) -> str:
    # nunca confiar no filtro "remoto" da busca > traz vaga presencial; remoto só se o texto disser
    if PRESENCIAL.search(titulo):
        return "presencial"
    rotulo = ROTULO_MODALIDADE.search(descricao)
    if rotulo:
        valor = next(grupo for grupo in rotulo.groups() if grupo).lower()
        if valor == "presencial":
            return "presencial"
        return "hibrido" if valor.startswith("h") and "office" not in valor else "remoto"
    if HIBRIDO.search(titulo) or HIBRIDO.search(descricao):
        return "hibrido"
    if REMOTO.search(titulo) or REMOTO.search(descricao):
        return "remoto"
    return "presencial" if PRESENCIAL.search(descricao) else ""


def _descricao(pagina: str) -> str:
    inicio = re.search(r'<[^>]*class="[^"]*(?:show-more-less-html__markup|description__text)[^"]*"[^>]*>', pagina)
    if inicio:
        pagina = pagina[inicio.end():]
        fim = re.search(r"<button|</section>", pagina)
        pagina = pagina[:fim.start()] if fim else pagina
    pagina = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", pagina)
    pagina = re.sub(r"<br\s*/?>|</(?:p|li|div|h\d)>", "\n", pagina)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", pagina))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", texto)).strip()


def _pausar() -> None:
    time.sleep(random.uniform(*PAUSA_ENTRE_REQUISICOES))


def _get(sessao: requests.Session, url: str, **kwargs) -> requests.Response | None:
    # nunca desistir no primeiro 429 > costuma ser só rajada; um segundo 429 encerra a busca
    for tentativa in range(2):
        resp = sessao.get(url, timeout=30, **kwargs)
        _pausar()
        if resp.status_code != 429:
            return resp
        if tentativa == 0:
            time.sleep(PAUSA_APOS_429)
    return None


def _ler_cursor() -> int:
    try:
        return int(ARQUIVO_CURSOR.read_text().strip())
    except (FileNotFoundError, ValueError):
        return 0


def _salvar_cursor(etapa: int) -> None:
    ARQUIVO_CURSOR.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_CURSOR.write_text(str(etapa))


def _carregar_cache() -> dict:
    if not ARQUIVO_CACHE.exists():
        return {}
    limite = (date.today() - VALIDADE_CACHE).isoformat()
    cache = json.loads(ARQUIVO_CACHE.read_text(encoding="utf-8"))
    return {vaga_id: item for vaga_id, item in cache.items() if item["data"] >= limite}


def _salvar_cache(cache: dict) -> None:
    ARQUIVO_CACHE.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _completar_com_detalhe(sessao: requests.Session, vagas: list[Vaga]) -> tuple[list[Vaga], int]:
    # nunca avisar vaga sem detalhe > sem descrição não dá para ver se fechou ou se é presencial
    cache = _carregar_cache()
    requisicoes = 0
    bloqueado = False
    completas = []
    for vaga in vagas:
        if vaga.id not in cache:
            if bloqueado or requisicoes >= MAX_DETALHES_POR_BUSCA:
                continue
            resp = _get(sessao, API_DETALHE.format(vaga.id.removeprefix("linkedin_")))
            requisicoes += 1
            if resp is None:
                bloqueado = True
                continue
            if resp.status_code != 200:
                continue
            cache[vaga.id] = {"data": date.today().isoformat(),
                              "encerrada": bool(ENCERRADA.search(resp.text)),
                              "descricao": _descricao(resp.text)}
        if cache[vaga.id]["encerrada"]:
            continue
        vaga.descricao = cache[vaga.id]["descricao"]
        vaga.modalidade = _modalidade(vaga.titulo, vaga.descricao)
        if vaga.modalidade == "remoto" and vaga.local:
            vaga.local = f"Remoto · anúncio de {re.split(r' e Região', vaga.local)[0]}"
        completas.append(vaga)
    _salvar_cache(cache)
    if bloqueado:
        print("[linkedin] bloqueio (429) no detalhe; restante fica para a próxima busca.")
    return completas, requisicoes


class ScraperLinkedin(Scraper):
    nome_fonte = "linkedin"

    def buscar_vagas(self, ignorar_intervalo: bool = False) -> list[Vaga]:
        if not ignorar_intervalo and not _pode_executar_agora():
            print(f"[linkedin] ignorado: última busca há menos de {INTERVALO_MINIMO}.")
            return []
        _registrar_execucao()

        sessao = requests.Session()
        sessao.headers.update(HEADERS)
        vagas: dict[str, Vaga] = {}

        # nunca recomeçar sempre da 1ª consulta > com bloqueio, as últimas nunca rodariam
        etapas = [(consulta, pagina) for consulta in _consultas() for pagina in range(consulta.paginas)]
        inicio = _ler_cursor() if _ler_cursor() < len(etapas) else 0
        esgotadas: set[str] = set()
        paginas_lidas = 0
        proxima = 0
        for etapa in range(inicio, len(etapas)):
            consulta, pagina = etapas[etapa]
            chave = f"{consulta.palavras}|{consulta.filtros}"
            if chave in esgotadas:
                continue
            resp = _get(sessao, API, params={"keywords": consulta.palavras, "f_TPR": ULTIMA_SEMANA,
                                             "start": pagina * POR_PAGINA, **consulta.filtros})
            if resp is None:
                print("[linkedin] bloqueio (429) na busca; a próxima busca continua deste ponto.")
                proxima = etapa
                break
            resp.raise_for_status()
            paginas_lidas += 1

            cards = resp.text.split("<li>")[1:]
            for card in cards:
                m = re.search(r'href="(https://[a-z]+\.linkedin\.com/jobs/view/[^"?]*?-(\d+))[?"]', card)
                titulo = _texto(card, "base-search-card__title")
                if not m or not titulo or not NIVEL_ENTRADA.search(titulo):
                    continue
                vaga_id = f"linkedin_{m.group(2)}"
                if vaga_id in vagas:
                    continue

                vagas[vaga_id] = Vaga(
                    id=vaga_id,
                    titulo=titulo,
                    empresa=_texto(card, "base-search-card__subtitle"),
                    local=_texto(card, "job-search-card__location"),
                    link=m.group(1),
                    fonte=self.nome_fonte,
                )
            if len(cards) < POR_PAGINA:
                esgotadas.add(chave)
        _salvar_cursor(proxima)

        completas, detalhes = _completar_com_detalhe(sessao, self._novas(vagas))
        print(f"[linkedin] {paginas_lidas}/{len(etapas) - inicio} páginas, {detalhes} detalhes lidos, "
              f"{len(completas)} vagas abertas.")
        return completas

    @staticmethod
    def _novas(vagas: dict[str, Vaga]) -> list[Vaga]:
        return [v for v in vagas.values() if not historico.ja_notificada(v.id)]


if __name__ == "__main__":
    for v in ScraperLinkedin().buscar_vagas(ignorar_intervalo=True):
        print(f"{v.id:22} | {v.modalidade:7} | {v.empresa[:25]:25} | {v.titulo[:60]:60} | {v.local}")
