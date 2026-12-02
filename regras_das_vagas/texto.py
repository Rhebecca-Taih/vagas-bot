import re


def contem_algum(texto: str, termos: list[str]) -> bool:
    for termo in termos:
        # nunca termo curto como prefixo > "ti" casaria "atividades"
        fim = r"(?!\w)" if len(termo) <= 3 else ""
        if re.search(rf"(?<!\w){re.escape(termo)}{fim}", texto, re.IGNORECASE):
            return True
    return False


def contem_palavra(texto: str, termos: list[str]) -> bool:
    # nunca prefixo em termo de exclusão > "aprendiz" descartaria toda vaga com "aprendizado"
    return any(re.search(rf"(?<!\w){re.escape(termo)}(?!\w)", texto, re.IGNORECASE) for termo in termos)


def termos_distintos(texto: str, termos: list[str]) -> set[str]:
    achados = {t.lower() for t in termos if contem_algum(texto, [t])}
    return {t for t in achados if not any(t != outro and t in outro for outro in achados)}
