"""Verifica JWT localmente e consulta o cadastro ativo sem acessar outro banco."""
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth import tokens
from app.remoto import obter

esquema = HTTPBearer(auto_error=False)
NAO_AUTENTICADO = HTTPException(401, 'Faça login para continuar.', headers={'WWW-Authenticate': 'Bearer'})


@dataclass
class Usuario:
    id: int
    perfil: str
    token: str


def usuario_atual(credenciais: HTTPAuthorizationCredentials | None = Depends(esquema)) -> Usuario:
    if credenciais is None or credenciais.scheme.lower() != 'bearer':
        raise NAO_AUTENTICADO
    try:
        usuario_id = tokens.ler(credenciais.credentials)
    except tokens.TokenInvalido:
        raise NAO_AUTENTICADO
    dados = obter('usuarios', '/auth/eu', credenciais.credentials)
    if dados.get('id') != usuario_id or dados.get('perfil') not in ('admin', 'tecnico', 'solicitante'):
        raise NAO_AUTENTICADO
    return Usuario(usuario_id, dados['perfil'], credenciais.credentials)


def exigir_perfil(*perfis: str):
    def verificar(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(403, 'Você não tem permissão para esta ação.')
        return usuario
    return verificar
