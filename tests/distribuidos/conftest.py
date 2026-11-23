"""Reexecuta contratos originais pelo gateway; só os testes preparam os bancos."""
import sqlite3

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import config
from tests.integration.conftest import cluster  # noqa: F401


@pytest.fixture
def sessao(cluster, monkeypatch):
    # Cada teste recebe bancos vazios, mantendo processos e conexões HTTP reais.
    for nome in ('chamados', 'inventario', 'usuarios'):
        with sqlite3.connect(cluster['pasta']/f'{nome}.db') as db:
            tabelas = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            for tabela in tabelas:
                assert tabela in ('usuarios', 'ativos', 'chamados', 'comentarios', 'notificacoes')
                db.execute(f'DELETE FROM {tabela}')
    monkeypatch.setattr(config, 'JWT_SEGREDO', cluster['segredo'])
    # O limitador de login pertence ao processo remoto, não ao pytest.
    cluster['parar']('usuarios')
    cluster['iniciar']('usuarios')
    engine = create_engine(f'sqlite:///{(cluster["pasta"]/"usuarios.db").as_posix()}')
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def cliente(cluster, sessao):
    with httpx.Client(base_url=cluster['urls']['gateway'], timeout=20, trust_env=False) as c:
        yield c
