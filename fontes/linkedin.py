import html
import json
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

PAUSA_ENTRE_REQUISICOES = 2.0
POR_PAGINA = 10
MAX_DETALHES_POR_BUSCA = 40

ENCERRADA = re.compile(r"(?i)no longer accepting applications|n[ãa]o aceita mais candidaturas")
HIBRIDO = re.compile(r"(?i)\bh[ií]brid[oa]s?\b|\bhybrid\b")
REMOTO = re.compile(
    r"(?i)\bremot[oa]s?\b|\bhome[- ]?office\b|\bteletrabalho\b|\bremote\b|\bwork from home\b"
    r"|qualquer\s+lugar\s+do\s+(?:brasil|pa[íi]s)"
)
PRESENCIAL = re.compile(r"(?i)\bpresencia(?:l|is)\b|\bon-?site\b")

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


def _carregar_cache() -> dict:
    if not ARQUIVO_CACHE.exists():
        return {}
    limite = (date.today() - VALIDADE_CACHE).isoformat()
    cache = json.loads(ARQUIVO_CACHE.read_text(encoding="utf-8"))
    return {vaga_id: item for vaga_id, item in cache.items() if item["data"] >= limite}


def _salvar_cache(cache: dict) -> None:
    ARQUIVO_CACHE.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _completar_com_detalhe(sessao: requests.Session, vagas: list[Vaga]) -> list[Vaga]:
    # nunca avisar vaga sem detalhe > sem descrição não dá para ver se fechou ou se é presencial
    cache = _carregar_cache()
    requisicoes = 0
    completas = []
    for vaga in vagas:
        if vaga.id not in cache:
            if requisicoes >= MAX_DETALHES_POR_BUSCA:
                continue
            resp = sessao.get(API_DETALHE.format(vaga.id.removeprefix("linkedin_")), timeout=30)
            requisicoes += 1
            time.sleep(PAUSA_ENTRE_REQUISICOES)
            if resp.status_code == 429:
                print("[linkedin] limite de requisições atingido no detalhe; restante fica para a próxima busca.")
                requisicoes = MAX_DETALHES_POR_BUSCA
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
    return completas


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

        for consulta in _consultas():
            for pagina in range(consulta.paginas):
                resp = sessao.get(
                    API,
                    params={"keywords": consulta.palavras, "f_TPR": ULTIMA_SEMANA,
                            "start": pagina * POR_PAGINA, **consulta.filtros},
                    timeout=30,
                )
                time.sleep(PAUSA_ENTRE_REQUISICOES)
                if resp.status_code == 429:
                    print("[linkedin] limite de requisições atingido; busca interrompida.")
                    return _completar_com_detalhe(sessao, self._novas(vagas))
                resp.raise_for_status()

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
                    break
        return _completar_com_detalhe(sessao, self._novas(vagas))

    @staticmethod
    def _novas(vagas: dict[str, Vaga]) -> list[Vaga]:
        return [v for v in vagas.values() if not historico.ja_notificada(v.id)]


if __name__ == "__main__":
    for v in ScraperLinkedin().buscar_vagas(ignorar_intervalo=True):
        print(f"{v.id:22} | {v.modalidade:7} | {v.empresa[:25]:25} | {v.titulo[:60]:60} | {v.local}")
