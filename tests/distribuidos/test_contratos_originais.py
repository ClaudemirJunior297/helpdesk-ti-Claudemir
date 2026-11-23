"""Os mesmos 36 testes, agora usando os serviços por HTTP através do gateway."""
from tests.test_chamados import *  # noqa: F403
from tests.test_seguranca import *  # noqa: F403
from tests.test_usuarios_inventario import *  # noqa: F403


def test_tela_escapa_o_html():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[2] / 'services/gateway/app/web/app.js').read_text(encoding='utf-8')
    assert 'const esc =' in js and 'onclick' not in js
