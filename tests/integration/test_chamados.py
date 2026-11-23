import sqlite3
from datetime import datetime

import httpx


def test_fluxo_e_permissoes(cluster, logins):
    with httpx.Client(base_url=cluster['urls']['chamados'], trust_env=False) as c:
        ana, carla, bruno = [logins[n]['headers'] for n in ('ana', 'carla', 'bruno')]
        assert c.get('/chamados').status_code == 401
        dados = {'titulo': 'PC não liga', 'descricao': 'Teste', 'prioridade': 'critica', 'ativo_id': 1}
        r = c.post('/chamados', headers=ana, json=dados)
        assert r.status_code == 201, r.text
        chamado = r.json()
        assert (datetime.fromisoformat(chamado['prazo_sla']) - datetime.fromisoformat(chamado['criado_em'])).total_seconds() == 4 * 3600
        rota = f'/chamados/{chamado["id"]}'
        assert c.get(rota, headers=bruno).status_code == 404
        assert c.get('/chamados', headers=bruno).json() == []
        assert c.patch(rota+'/atribuir', headers=ana, json={'tecnico_id': logins['carla']['id']}).status_code == 403
        assert c.patch(rota+'/atribuir', headers=carla, json={'tecnico_id': logins['ana']['id']}).status_code == 422
        assert c.patch(rota+'/atribuir', headers=carla, json={'tecnico_id': 99999}).status_code == 404
        assert c.patch(rota+'/status', headers=carla, json={'status': 'fechado'}).status_code == 422
        assert c.patch(rota+'/atribuir', headers=carla, json={'tecnico_id': logins['carla']['id']}).json()['status'] == 'em_atendimento'
        assert c.post(rota+'/comentarios', headers=carla, json={'texto': 'Verificando'}).status_code == 201
        assert c.post(rota+'/comentarios', headers=bruno, json={'texto': 'Intruso'}).status_code == 404
        assert len(c.get(rota, headers=ana).json()['comentarios']) == 1
        for status in ('resolvido', 'em_atendimento', 'resolvido', 'fechado'):
            h = carla if status == 'resolvido' else ana
            assert c.patch(rota+'/status', headers=h, json={'status': status}).json()['status'] == status
        assert c.post(rota+'/comentarios', headers=carla, json={'texto': 'Fechado'}).status_code == 422
        assert c.get('/chamados/painel', headers=ana).json()['por_status'] == {'fechado': 1}
        assert c.get('/notificacoes', headers=bruno).json() == []
        tipos = {n['tipo'] for n in c.get('/notificacoes', headers=ana).json()}
        assert tipos == {'ChamadoAberto', 'ChamadoResolvido'}
        assert c.get('/notificacoes', headers=carla).json()[0]['tipo'] == 'ChamadoAtribuido'
    with sqlite3.connect(cluster['pasta']/'chamados.db') as db:
        tabelas = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tabelas == {'chamados', 'comentarios', 'notificacoes'}
        assert db.execute('PRAGMA foreign_key_list(chamados)').fetchall() == []
        assert {r[2] for r in db.execute('PRAGMA foreign_key_list(comentarios)')} == {'chamados'}


def test_falhas_sem_gravacao_parcial(cluster, logins):
    h = logins['carla']['headers']
    with httpx.Client(base_url=cluster['urls']['chamados'], trust_env=False, timeout=5) as c:
        antes = c.get('/chamados', headers=h).json()
        cluster['parar']('inventario')
        try:
            assert c.get('/chamados', headers=h).status_code == 200
            assert httpx.get(cluster['urls']['usuarios']+'/usuarios', headers=h, trust_env=False).status_code == 200
            r = c.post('/chamados', headers=h, json={'titulo': 'Falha', 'descricao': 'Teste', 'prioridade': 'alta', 'ativo_id': 1})
            assert r.status_code == 503 and 'inventario' in r.json()['detail']
            assert c.get('/chamados', headers=h).json() == antes
            r = c.post('/chamados', headers=h, json={'titulo': 'Sem ativo', 'descricao': 'Funciona', 'prioridade': 'baixa'})
            assert r.status_code == 201
        finally:
            cluster['iniciar']('inventario')
        cluster['parar']('usuarios')
        try:
            assert c.patch(f'/chamados/{r.json()["id"]}/atribuir', headers=h,
                           json={'tecnico_id': logins['carla']['id']}).status_code == 503
        finally:
            cluster['iniciar']('usuarios')
