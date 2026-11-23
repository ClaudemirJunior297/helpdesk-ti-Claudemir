"""Cria dados de exemplo quando o banco está vazio.

Uso apenas em aula: todos os usuários de exemplo têm a mesma senha
(variável SENHA_EXEMPLO). Em produção, rode com DADOS_EXEMPLO=0.
"""
import os

from sqlalchemy.orm import Session

from app.usuarios import servico as usuarios
from app.usuarios.esquemas import UsuarioCriar

SENHA = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")


def carregar(db: Session) -> None:
    if usuarios.listar(db):
        return
    novo = lambda nome, email, perfil: usuarios.criar(db, UsuarioCriar(nome=nome, email=email, perfil=perfil, senha=SENHA))
    novo("Admin TI", "admin@empresa.com", "admin")
    ana = novo("Ana Souza", "ana@empresa.com", "solicitante")
    bruno = novo("Bruno Lima", "bruno@empresa.com", "solicitante")
    carla = novo("Carla Dias", "carla@empresa.com", "tecnico")
    novo("Diego Rocha", "diego@empresa.com", "tecnico")

