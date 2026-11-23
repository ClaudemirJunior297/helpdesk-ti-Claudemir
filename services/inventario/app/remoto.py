"""Clientes HTTP: token original, limite de espera e erros sem detalhes internos."""
import os

import httpx
from fastapi import HTTPException

TIMEOUT = float(os.getenv('HTTP_TIMEOUT', '2'))
if not 0 < TIMEOUT <= 30:
    raise RuntimeError('HTTP_TIMEOUT deve estar entre 0 e 30 segundos.')


def obter(servico: str, caminho: str, token: str) -> dict:
    url = os.getenv(f'{servico.upper()}_URL', f'http://{servico}:8000').rstrip('/')
    try:
        with httpx.Client(timeout=TIMEOUT, trust_env=False, follow_redirects=False) as cliente:
            resposta = cliente.get(url + caminho, headers={'Authorization': f'Bearer {token}'})
        if resposta.status_code in (401, 403, 404, 422):
            raise HTTPException(resposta.status_code, resposta.json().get('detail', 'Operação recusada.'))
        resposta.raise_for_status()
        dados = resposta.json()
        if not isinstance(dados, dict):
            raise ValueError('Resposta inválida')
        return dados
    except (httpx.HTTPError, ValueError) as erro:
        raise HTTPException(503, f'Serviço de {servico} indisponível. Tente novamente.') from erro
