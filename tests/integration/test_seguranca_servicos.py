from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sqlite3
from threading import Thread
import time

import httpx
import jwt
import pytest


@pytest.mark.parametrize('servico,rota', [('usuarios', '/usuarios'), ('inventario', '/ativos'),
                                       ('chamados', '/chamados'), ('gateway', '/chamados')])
def test_tokens_e_limites_em_cada_servico(cluster, logins, servico, rota):
    agora = datetime.now(timezone.utc)
    claims = {'sub': str(logins['admin']['id']), 'iss': 'helpdesk-ti', 'iat': agora, 'exp': agora+timedelta(hours=1)}
    segredo = cluster['segredo']
    invalidos = [
        'falso',
        jwt.encode(claims, 'outro-segredo-de-teste-com-mais-de-32-caracteres', algorithm='HS256'),
        jwt.encode(claims, None, algorithm='none'),
        jwt.encode({**claims, 'iat': agora-timedelta(hours=2), 'exp': agora-timedelta(hours=1)}, segredo, algorithm='HS256'),
        jwt.encode({k: v for k, v in claims.items() if k != 'exp'}, segredo, algorithm='HS256'),
    ]
    with httpx.Client(base_url=cluster['urls'][servico], trust_env=False) as c:
        assert c.get(rota).status_code == 401
        for token in invalidos:
            assert c.get(rota, headers={'Authorization': 'Bearer '+token}).status_code == 401
        r = c.post(rota, headers=logins['admin']['headers'], content=iter([b'x'*32000]*3))
        assert r.status_code == 413
        assert r.headers['x-frame-options'] == 'DENY'


def test_desativacao_e_perfil_atual_preservados(cluster, logins):
    # Somente a preparação do teste acessa o SQLite; serviços usam HTTP.
    with sqlite3.connect(cluster['pasta']/'usuarios.db') as db:
        db.execute('UPDATE usuarios SET ativo=0 WHERE id=?', (logins['ana']['id'],))
    try:
        for servico, rota in [('usuarios', '/auth/eu'), ('inventario', '/ativos'), ('chamados', '/chamados')]:
            assert httpx.get(cluster['urls'][servico]+rota, headers=logins['ana']['headers'], trust_env=False).status_code == 401
    finally:
        with sqlite3.connect(cluster['pasta']/'usuarios.db') as db:
            db.execute('UPDATE usuarios SET ativo=1 WHERE id=?', (logins['ana']['id'],))


def test_timeout_e_token_original_na_chamada_http(cluster, logins):
    recebidos = []
    class Lento(BaseHTTPRequestHandler):
        def do_GET(self):
            recebidos.append((self.path, self.headers.get('Authorization')))
            time.sleep(2)
            try:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"id":1}')
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(('127.0.0.1', 0), Lento)
    thread = Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    cluster['parar']('chamados')
    cluster['iniciar']('chamados', {'INVENTARIO_URL': f'http://127.0.0.1:{servidor.server_port}'})
    try:
        inicio = time.monotonic()
        r = httpx.post(cluster['urls']['chamados']+'/chamados', headers=logins['carla']['headers'],
                       json={'titulo': 'Lento', 'descricao': 'Teste', 'prioridade': 'baixa', 'ativo_id': 1},
                       timeout=5, trust_env=False)
        assert r.status_code == 503
        assert time.monotonic() - inicio < 2
        assert recebidos == [('/ativos/1', logins['carla']['headers']['Authorization'])]
        assert httpx.get(cluster['urls']['chamados']+'/chamados', headers=logins['carla']['headers'], trust_env=False).json() == []
    finally:
        cluster['parar']('chamados')
        cluster['iniciar']('chamados')
        servidor.shutdown()
        servidor.server_close()
        thread.join(timeout=5)
