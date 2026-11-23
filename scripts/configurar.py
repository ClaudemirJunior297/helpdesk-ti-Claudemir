"""Gera .env local com segredo aleatório, sem mostrar ou sobrescrever segredos."""
from pathlib import Path
import secrets

raiz = Path(__file__).resolve().parents[1]
arquivo = raiz / '.env'
if arquivo.exists():
    print('.env já existe; preservado.')
else:
    modelo = (raiz / '.env.example').read_text(encoding='utf-8')
    arquivo.write_text(modelo.replace('JWT_SEGREDO=\n', 'JWT_SEGREDO='+secrets.token_urlsafe(48)+'\n'), encoding='utf-8')
    print('.env criado com segredo aleatório. Não publique esse arquivo.')
