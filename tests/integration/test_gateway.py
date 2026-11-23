import httpx


def test_gateway_rotas_e_queda(cluster, logins):
    with httpx.Client(base_url=cluster['urls']['gateway'], trust_env=False, timeout=10) as c:
        assert c.get('/').status_code == 200
        assert 'script-src' in c.get('/').headers['content-security-policy']
        assert c.get('/app.js').status_code == 200
        assert c.get('/estilo.css').status_code == 200
        assert c.get('/docs').status_code == 200
        spec = c.get('/openapi.json').json()
        assert {'/auth/login', '/usuarios', '/ativos', '/chamados', '/notificacoes'} <= spec['paths'].keys()
        assert c.get('/saude').json()['status'] == 'ok'
        assert c.get('/chamados').status_code == 401
        assert c.get('/desconhecido').status_code == 404
        login = c.post('/auth/login', json={'email': 'carla@empresa.com', 'senha': 'Helpdesk2026'})
        assert login.status_code == 200
        h = {'Authorization': 'Bearer '+login.json()['access_token']}
        assert c.get('/usuarios?perfil=tecnico', headers=h).json()
        cluster['parar']('inventario')
        try:
            assert c.get('/usuarios', headers=h).status_code == 200
            assert c.get('/chamados', headers=h).status_code == 200
            assert c.get('/saude').json()['servicos']['inventario'] == 'indisponivel'
            assert c.get('/ativos', headers=h).status_code == 503
            r = c.post('/chamados', headers=h, json={'titulo': 'Teste', 'descricao': 'Falha', 'prioridade': 'alta', 'ativo_id': 1})
            assert r.status_code == 503 and 'inventario' in r.json()['detail']
        finally:
            cluster['iniciar']('inventario')
        assert c.get('/ativos', headers=h).status_code == 200
