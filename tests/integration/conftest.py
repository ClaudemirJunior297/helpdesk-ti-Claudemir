"""Serviços reais em processos distintos, HTTP e bancos temporários separados."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]


def porta_livre():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.fixture(scope='module')
def cluster(tmp_path_factory):
    pasta = tmp_path_factory.mktemp('servicos')
    nomes = [n for n in ('usuarios', 'inventario', 'chamados', 'gateway') if (ROOT/'services'/n).exists()]
    urls = {n: f'http://127.0.0.1:{porta_livre()}' for n in nomes}
    ambiente = {**os.environ, 'JWT_SEGREDO': secrets.token_urlsafe(48), 'DADOS_EXEMPLO': '1',
                'HTTP_TIMEOUT': '0.5', 'PYTHONUNBUFFERED': '1',
                **{f'{n.upper()}_URL': url for n, url in urls.items()}}
    processos, logs = {}, []
    def iniciar(nome, extra=None):
        log = (pasta/f'{nome}.log').open('a', encoding='utf-8')
        logs.append(log)
        env = {**ambiente, 'DATABASE_URL': f'sqlite:///{(pasta / (nome + ".db")).as_posix()}', **(extra or {})}
        processos[nome] = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
             '--port', urls[nome].rsplit(':', 1)[1], '--no-proxy-headers'],
            cwd=ROOT/'services'/nome, env=env, stdout=log, stderr=log)
        limite = time.monotonic() + 45
        while time.monotonic() < limite:
            if processos[nome].poll() is not None:
                pytest.fail((pasta/f'{nome}.log').read_text(encoding='utf-8'))
            try:
                if httpx.get(urls[nome]+'/saude', timeout=1, trust_env=False).status_code == 200:
                    return
            except httpx.RequestError:
                pass
            time.sleep(.1)
        pytest.fail(f'{nome} não iniciou: ' + (pasta/f'{nome}.log').read_text(encoding='utf-8'))

    def parar(nome):
        processos[nome].terminate()
        processos[nome].wait(timeout=10)

    try:
        for nome in nomes:
            iniciar(nome)
        yield {'urls': urls, 'pasta': pasta, 'iniciar': iniciar, 'parar': parar, 'segredo': ambiente['JWT_SEGREDO']}
    finally:
        for processo in processos.values():
            if processo.poll() is None:
                processo.terminate()
                processo.wait(timeout=10)
        for log in logs:
            log.close()


@pytest.fixture(scope='module')
def logins(cluster):
    resultado = {}
    for nome in ('admin', 'ana', 'bruno', 'carla'):
        r = httpx.post(cluster['urls']['usuarios']+'/auth/login',
                       json={'email': f'{nome}@empresa.com', 'senha': 'Helpdesk2026'}, trust_env=False)
        assert r.status_code == 200, r.text
        resultado[nome] = {'headers': {'Authorization': 'Bearer '+r.json()['access_token']},
                           'id': r.json()['usuario']['id']}
    return resultado
