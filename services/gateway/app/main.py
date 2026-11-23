"""Entrada única: tela, documentação e proxy com destinos fixos."""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse, Response
import httpx

from app.auth import tokens
from app.config import DOCS_ATIVA
from app.seguranca_http import CabecalhosDeSeguranca

WEB = Path(__file__).parent / 'web'
DESTINOS = {nome: os.getenv(f'{nome.upper()}_URL', f'http://{nome}:8000').rstrip('/')
            for nome in ('usuarios', 'inventario', 'chamados')}
ROTAS = {'auth': 'usuarios', 'usuarios': 'usuarios', 'ativos': 'inventario',
         'chamados': 'chamados', 'notificacoes': 'chamados'}


@asynccontextmanager
async def ciclo_de_vida(app):
    # Comporta as consultas encadeadas entre os serviços (timeout de 2s cada).
    async with httpx.AsyncClient(timeout=15, trust_env=False, follow_redirects=False) as cliente:
        app.state.cliente = cliente
        yield


app = FastAPI(title='HelpDesk TI - Gateway', docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=ciclo_de_vida)
app.add_middleware(CabecalhosDeSeguranca)


@app.get('/', include_in_schema=False)
async def tela():
    return FileResponse(WEB / 'index.html')


@app.get('/app.js', include_in_schema=False)
async def script():
    return FileResponse(WEB / 'app.js', media_type='text/javascript')


@app.get('/estilo.css', include_in_schema=False)
async def estilo():
    return FileResponse(WEB / 'estilo.css', media_type='text/css')


@app.get('/saude')
async def saude(request: Request):
    async def verificar(nome, url):
        try:
            r = await request.app.state.cliente.get(url+'/saude', timeout=1)
            return nome, 'ok' if r.status_code == 200 else 'indisponivel'
        except httpx.HTTPError:
            return nome, 'indisponivel'
    estados = dict(await asyncio.gather(*(verificar(n, u) for n, u in DESTINOS.items())))
    # 200 indica gateway vivo; status distingue dependências degradadas.
    return {'status': 'ok' if all(v == 'ok' for v in estados.values()) else 'degradado', 'servicos': estados}


if DOCS_ATIVA:
    @app.get('/docs', include_in_schema=False)
    async def docs():
        return get_swagger_ui_html(openapi_url='/openapi.json', title='HelpDesk TI')

    @app.get('/openapi.json', include_in_schema=False)
    async def openapi(request: Request):
        documento = {'openapi': '3.1.0', 'info': {'title': 'HelpDesk TI', 'version': '3.0.0'},
                     'paths': {}, 'components': {}}
        try:
            respostas = await asyncio.gather(*(request.app.state.cliente.get(u+'/openapi.json') for u in DESTINOS.values()))
            for resposta in respostas:
                resposta.raise_for_status()
                spec = resposta.json()
                documento['paths'].update({p: v for p, v in spec['paths'].items() if p != '/saude'})
                for categoria, itens in spec.get('components', {}).items():
                    documento['components'].setdefault(categoria, {}).update(itens)
            return documento
        except (httpx.HTTPError, ValueError, KeyError) as erro:
            raise HTTPException(503, 'Documentação indisponível enquanto um serviço estiver fora do ar.') from erro


@app.api_route('/{caminho:path}', methods=['GET', 'POST', 'PATCH', 'PUT', 'DELETE', 'HEAD', 'OPTIONS'])
async def encaminhar(caminho: str, request: Request):
    servico = ROTAS.get(caminho.split('/', 1)[0])
    if servico is None:
        raise HTTPException(404, 'Rota não encontrada.')
    autorizacao = request.headers.get('authorization', '')
    if not (caminho == 'auth/login' and request.method == 'POST'):
        partes = autorizacao.split()
        try:
            if len(partes) != 2 or partes[0].lower() != 'bearer':
                raise tokens.TokenInvalido()
            tokens.ler(partes[1])
        except tokens.TokenInvalido:
            raise HTTPException(401, 'Faça login para continuar.', headers={'WWW-Authenticate': 'Bearer'})
    cabecalhos = {k: request.headers[k] for k in ('authorization', 'content-type', 'accept') if k in request.headers}
    try:
        resposta = await request.app.state.cliente.request(
            request.method, DESTINOS[servico]+'/'+caminho,
            params=request.query_params.multi_items(), headers=cabecalhos, content=await request.body())
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={'detail': f'Serviço de {servico} indisponível. Tente novamente.'})
    # Lista permitida: não repassar Host, cookies, Connection ou cabeçalhos de proxy.
    retorno = {k: resposta.headers[k] for k in ('content-type', 'www-authenticate', 'retry-after') if k in resposta.headers}
    return Response(content=resposta.content, status_code=resposta.status_code, headers=retorno)
