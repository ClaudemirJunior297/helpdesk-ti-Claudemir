import sqlite3

import httpx


def test_inventario_isolado(cluster, logins):
    with httpx.Client(base_url=cluster['urls']['inventario'], trust_env=False) as c:
        assert c.get('/ativos').status_code == 401
        assert c.get('/ativos', headers={'Authorization': 'Bearer falso'}).status_code == 401
        assert len(c.get('/ativos', headers=logins['ana']['headers']).json()) == 3
        ativo = {'patrimonio': 'NOVO', 'tipo': 'computador', 'descricao': 'PC', 'setor': 'TI'}
        assert c.post('/ativos', headers=logins['ana']['headers'], json=ativo).status_code == 403
        assert c.post('/ativos', headers=logins['carla']['headers'], json=ativo).status_code == 201
        assert c.get('/usuarios', headers=logins['carla']['headers']).status_code == 404
    with sqlite3.connect(cluster['pasta']/'inventario.db') as db:
        assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [('ativos',)]


def test_inventario_trata_usuarios_fora_do_ar(cluster, logins):
    cluster['parar']('usuarios')
    try:
        r = httpx.get(cluster['urls']['inventario']+'/ativos', headers=logins['carla']['headers'], timeout=5, trust_env=False)
        assert r.status_code == 503 and 'usuarios' in r.json()['detail']
        assert httpx.get(cluster['urls']['inventario']+'/ativos', trust_env=False).status_code == 401
    finally:
        cluster['iniciar']('usuarios')
