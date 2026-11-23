import sqlite3

import httpx


def test_usuarios_isolados(cluster, logins):
    with httpx.Client(base_url=cluster['urls']['usuarios'], trust_env=False) as c:
        assert c.get('/usuarios').status_code == 401
        assert c.get('/usuarios', headers={'Authorization': 'Bearer falso'}).status_code == 401
        lista = c.get('/usuarios', **{'headers': logins['ana']['headers']})
        assert lista.status_code == 200
        assert len(lista.json()) == 5
        assert all('email' not in u and 'senha_hash' not in u for u in lista.json())
        assert c.get('/auth/eu', headers=logins['carla']['headers']).json()['perfil'] == 'tecnico'
        dados = {'nome': 'Teste', 'email': 'teste@empresa.com', 'perfil': 'admin', 'senha': 'Forte1234'}
        assert c.post('/usuarios', headers=logins['ana']['headers'], json=dados).status_code == 403
        assert c.post('/usuarios', headers=logins['admin']['headers'], json=dados).status_code == 201
        assert c.get('/ativos', headers=logins['admin']['headers']).status_code == 404
    with sqlite3.connect(cluster['pasta']/'usuarios.db') as db:
        assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [('usuarios',)]
        assert db.execute('SELECT senha_hash FROM usuarios LIMIT 1').fetchone()[0].startswith('scrypt$')
