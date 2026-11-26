from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_compose_isola_portas_bancos_e_privilegios():
    compose = yaml.safe_load((ROOT/'docker-compose.yml').read_text(encoding='utf-8'))
    servicos = compose['services']
    assert set(servicos) == {'usuarios', 'inventario', 'chamados', 'gateway'}
    volumes = []
    for nome, config in servicos.items():
        assert config['read_only'] is True
        assert config['cap_drop'] == ['ALL']
        assert 'no-new-privileges:true' in config['security_opt']
        assert config['environment']['JWT_SEGREDO'].startswith('${JWT_SEGREDO:?')
        assert (ROOT/config['build']/'Dockerfile').exists()
        if nome == 'gateway':
            assert set(config['networks']) == {'entrada', 'interna'}
            assert config['ports'] == ['127.0.0.1:8000:8000']
            assert 'volumes' not in config
        else:
            assert config['networks'] == ['interna']
            assert 'ports' not in config
            assert config['environment']['DATABASE_URL'] == f'sqlite:////dados/{nome}.db'
            volumes.extend(config['volumes'])
    assert len(volumes) == len(set(volumes)) == 3
    assert compose['networks']['interna']['internal'] is True


def test_projetos_nao_contêm_modelos_de_outros_servicos():
    esperados = {'usuarios': {'usuarios'}, 'inventario': {'inventario'}, 'chamados': {'chamados', 'notificacoes'}, 'gateway': set()}
    for nome, dominios in esperados.items():
        modelos = {p.parent.name for p in (ROOT/'services'/nome/'app').rglob('modelos.py')}
        assert modelos == dominios
