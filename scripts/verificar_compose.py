"""Smoke test contra o Compose já iniciado; --falha testa stop/start do Inventário."""
import argparse
import os
from pathlib import Path
import subprocess
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8000')
    parser.add_argument('--falha', action='store_true')
    args = parser.parse_args()
    senha = os.getenv('SENHA_EXEMPLO', 'Helpdesk2026')
    with httpx.Client(base_url=args.url, timeout=20, trust_env=False) as c:
        assert c.get('/').status_code == 200
        assert c.get('/saude').json()['status'] == 'ok'
        assert c.get('/chamados').status_code == 401
        headers = {}
        for nome in ('carla', 'ana'):
            r = c.post('/auth/login', json={'email': f'{nome}@empresa.com', 'senha': senha})
            assert r.status_code == 200, r.text
            headers[nome] = {'Authorization': 'Bearer '+r.json()['access_token']}
        h = headers['carla']
        tecnico = c.get('/auth/eu', headers=h).json()['id']
        ativo = c.get('/ativos', headers=h).json()[0]['id']
        dados = {'titulo': 'Demonstração automatizada', 'descricao': 'Fluxo através do gateway', 'prioridade': 'alta', 'ativo_id': ativo}
        r = c.post('/chamados', headers=h, json=dados)
        assert r.status_code == 201, r.text
        rota = f'/chamados/{r.json()["id"]}'
        assert c.get(rota, headers=headers['ana']).status_code == 404
        assert c.patch(rota+'/atribuir', headers=h, json={'tecnico_id': tecnico}).status_code == 200
        assert c.post(rota+'/comentarios', headers=h, json={'texto': 'Validação automatizada'}).status_code == 201
        for status in ('resolvido', 'fechado'):
            assert c.patch(rota+'/status', headers=h, json={'status': status}).json()['status'] == status
        assert c.get('/chamados/painel', headers=h).status_code == 200
        assert c.get('/notificacoes', headers=h).json()
        print('OK: tela, login, permissões, fluxo, comentários, painel e notificações.')
        if args.falha:
            subprocess.run(['docker', 'compose', 'stop', 'inventario'], cwd=ROOT, check=True)
            try:
                assert c.get('/usuarios', headers=h).status_code == 200
                assert c.get('/chamados', headers=h).status_code == 200
                r = c.post('/chamados', headers=h, json=dados)
                assert r.status_code == 503 and 'inventario' in r.json()['detail']
                print('OK: falha isolada retorna 503; usuários e chamados continuam acessíveis.')
            finally:
                subprocess.run(['docker', 'compose', 'start', 'inventario'], cwd=ROOT, check=True)
            for _ in range(30):
                if c.get('/ativos', headers=h).status_code == 200:
                    print('OK: Inventário recuperado.')
                    break
                time.sleep(1)
            else:
                raise AssertionError('Inventário não se recuperou.')


if __name__ == '__main__':
    main()
