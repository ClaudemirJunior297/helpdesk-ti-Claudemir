"""Alternativa de desenvolvimento: quatro processos, HTTP e três bancos locais."""
import os
from pathlib import Path
import subprocess
import sys
import time

from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parents[1]


def main():
    ambiente = {**{k: v for k, v in dotenv_values(RAIZ/'.env').items() if v is not None}, **os.environ}
    if len(ambiente.get('JWT_SEGREDO', '')) < 32:
        raise SystemExit('Execute python scripts/configurar.py antes de iniciar.')
    portas = {'usuarios': 8001, 'inventario': 8002, 'chamados': 8003, 'gateway': 8000}
    ambiente.update({f'{n.upper()}_URL': f'http://127.0.0.1:{p}' for n, p in portas.items()})
    dados = RAIZ/'.local-data'
    dados.mkdir(exist_ok=True)
    processos = []
    try:
        for nome, porta in portas.items():
            env = {**ambiente, 'DATABASE_URL': f'sqlite:///{(dados / (nome+".db")).as_posix()}'}
            processos.append(subprocess.Popen(
                [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                 '--port', str(porta), '--no-proxy-headers'], cwd=RAIZ/'services'/nome, env=env))
        print('HelpDesk: http://localhost:8000 — Ctrl+C encerra todos os processos.', flush=True)
        while all(p.poll() is None for p in processos):
            time.sleep(.5)
        raise SystemExit('Um serviço encerrou; confira os logs acima e se as portas estão livres.')
    except KeyboardInterrupt:
        pass
    finally:
        for processo in processos:
            if processo.poll() is None:
                processo.terminate()
        for processo in processos:
            processo.wait(timeout=10)


if __name__ == '__main__':
    main()
