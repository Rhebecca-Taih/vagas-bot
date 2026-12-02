import html
import re
import time
from datetime import date

import requests

from configuracao import carregar
from fontes.base import NIVEL_ENTRADA, Scraper, Vaga

API = "https://{empresa}.{servidor}.myworkdayjobs.com/wday/cxs/{empresa}/{site}"
BUSCA = "Brazil"
POR_PAGINA = 20
MAX_PAGINAS = 5
PAUSA_ENTRE_REQUISICOES = 1.0
TENTATIVAS_429 = 4
PAUSA_APOS_429 = 4.0

PROGRAMA = re.compile(r"(?i)\bprogra(?:m|ma)\b")

# nunca User-Agent de navegador > o Workday responde 429 para "Mozilla/5.0"
HEADERS = {"Accept": "application/json"}


def _empresas() -> list[tuple[str, str, str, str]]:
    empresas = []
    for item in carregar.WORKDAY_EMPRESAS:
        partes = [p.strip() for p in item.split("|")]
        if len(partes) == 4 and all(partes):
            empresas.append(tuple(partes))
    return empresas


def _html_para_texto(trecho: str | None) -> str:
    sem_tags = re.sub(r"<[^>]+>", " ", trecho or "")
    return re.sub(r"\s+", " ", html.unescape(sem_tags)).strip()


def _data(texto: str | None) -> date | None:
    try:
        return date.fromisoformat((texto or "")[:10])
    except ValueError:
        return None


class ScraperWorkday(Scraper):
    nome_fonte = "workday"

    def __init__(self) -> None:
        self.sessao = requests.Session()
        self.sessao.headers.update(HEADERS)

    def _requisitar(self, metodo: str, url: str, **kwargs) -> dict:
        # nunca desistir no primeiro 429 > a 1ª resposta de sessão nova é sempre 429 com o cookie de acesso
        for tentativa in range(TENTATIVAS_429):
            resp = self.sessao.request(metodo, url, timeout=30, **kwargs)
            time.sleep(PAUSA_ENTRE_REQUISICOES)
            if resp.status_code != 429:
                break
            time.sleep(PAUSA_APOS_429 * (tentativa + 1))
        resp.raise_for_status()
        return resp.json()

    def _post(self, url: str, corpo: dict) -> dict:
        return self._requisitar("POST", url, json=corpo)

    def _get(self, url: str) -> dict:
        return self._requisitar("GET", url)

    def _vagas_da_empresa(self, empresa: str, servidor: str, site: str, nome: str) -> list[Vaga]:
        base = API.format(empresa=empresa, servidor=servidor, site=site)
        postagens = []
        for pagina in range(MAX_PAGINAS):
            dados = self._post(f"{base}/jobs", {"appliedFacets": {}, "limit": POR_PAGINA,
                                                "offset": pagina * POR_PAGINA, "searchText": BUSCA})
            postagens += dados.get("jobPostings") or []
            if len(postagens) >= (dados.get("total") or 0) or not dados.get("jobPostings"):
                break

        vagas = []
        for postagem in postagens:
            titulo = (postagem.get("title") or "").strip()
            if not NIVEL_ENTRADA.search(titulo):
                continue
            info = self._get(f"{base}{postagem['externalPath']}").get("jobPostingInfo") or {}
            vagas.append(Vaga(
                id=f"workday_{empresa}_{info.get('jobReqId') or postagem['externalPath'].rsplit('_', 1)[-1]}",
                titulo=titulo,
                empresa=nome,
                local=(postagem.get("locationsText") or info.get("location") or "").strip(),
                link=info.get("externalUrl") or "",
                fonte=self.nome_fonte,
                descricao=_html_para_texto(info.get("jobDescription")),
                fim_inscricao=_data(info.get("endDate")),
                programa=bool(PROGRAMA.search(titulo)),
            ))
        return vagas

    def buscar_vagas(self) -> list[Vaga]:
        vagas: list[Vaga] = []
        for empresa, servidor, site, nome in _empresas():
            try:
                vagas += self._vagas_da_empresa(empresa, servidor, site, nome)
            except requests.RequestException as exc:
                print(f"[workday] erro em uma empresa: {type(exc).__name__}")
        return vagas


if __name__ == "__main__":
    for v in ScraperWorkday().buscar_vagas():
        print(f"{v.id:30} | {v.empresa[:15]:15} | {v.titulo[:55]:55} | {v.fim_inscricao} | {v.local}")
