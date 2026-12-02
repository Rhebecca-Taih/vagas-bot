import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from datetime import time as horario
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO_RESUMO = RAIZ / "dados" / "resumo_enviado.txt"

INICIO = horario(7, 0)
FIM_DAS_BUSCAS = horario(18, 0)
RESUMO = horario(18, 5)
INTERVALO = timedelta(minutes=30)
# nunca passar de ~5h30 > o job do Actions morre em 6h e o histórico só é salvo no fim
DURACAO_MAXIMA = timedelta(hours=5, minutes=30)


def _executar(script: str) -> None:
    resultado = subprocess.run([sys.executable, str(RAIZ / "executar" / script)], cwd=RAIZ)
    if resultado.returncode != 0:
        print(f"[sessao] {script} terminou com erro (código {resultado.returncode}).")


def _resumo_enviado_hoje() -> bool:
    return ARQUIVO_RESUMO.exists() and ARQUIVO_RESUMO.read_text().strip() == date.today().isoformat()


def _marcar_resumo() -> None:
    ARQUIVO_RESUMO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_RESUMO.write_text(date.today().isoformat())


def _horario_de_hoje(h: horario) -> datetime:
    return datetime.combine(date.today(), h)


def main() -> None:
    # nunca depender só do cron do GitHub > ele pula ou atrasa horas; a sessão faz as buscas sozinha
    inicio_da_sessao = datetime.now()
    buscas = 0
    while True:
        agora = datetime.now()
        if agora.time() < INICIO:
            break
        if agora.time() >= RESUMO:
            if not _resumo_enviado_hoje():
                _executar("buscar_vagas.py")
                _executar("enviar_resumo.py")
                _marcar_resumo()
                buscas += 1
            break
        if agora.time() < FIM_DAS_BUSCAS:
            _executar("buscar_vagas.py")
            buscas += 1

        proxima = min(agora + INTERVALO, _horario_de_hoje(RESUMO))
        if proxima.time() >= FIM_DAS_BUSCAS:
            proxima = _horario_de_hoje(RESUMO)
        if proxima - inicio_da_sessao > DURACAO_MAXIMA:
            break
        time.sleep(max(0.0, (proxima - datetime.now()).total_seconds()))
    print(f"[sessao] {buscas} buscas nesta sessão.")


if __name__ == "__main__":
    main()
