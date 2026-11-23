"""Proteções aplicadas a todas as respostas HTTP."""
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders

from app.config import TAMANHO_MAXIMO_REQUISICAO

# A tela só carrega arquivos do próprio servidor (bloqueia scripts injetados)
CSP_TELA = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)
# A documentação (Swagger) carrega arquivos de um CDN
CSP_DOCS = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'; base-uri 'none'"
)


class CabecalhosDeSeguranca:
    """Limita também corpos chunked, antes de ler mais de 64 KiB."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)

        async def enviar(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                docs = scope["path"] in ("/docs", "/openapi.json")
                h["Content-Security-Policy"] = CSP_DOCS if docs else CSP_TELA
                h["X-Content-Type-Options"] = "nosniff"
                h["X-Frame-Options"] = "DENY"
                h["Referrer-Policy"] = "no-referrer"
                h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                h["Cross-Origin-Opener-Policy"] = "same-origin"
                if headers.get("authorization"):
                    h["Cache-Control"] = "no-store"
            await send(message)

        async def recusar():
            resposta = JSONResponse(status_code=413, content={"detail": "Requisição grande demais."})
            await resposta(scope, receive, enviar)

        tamanho = headers.get("content-length")
        if tamanho and (not tamanho.isdigit() or int(tamanho) > TAMANHO_MAXIMO_REQUISICAO):
            return await recusar()
        partes, total = [], 0
        while True:
            mensagem = await receive()
            if mensagem["type"] == "http.disconnect":
                return
            parte = mensagem.get("body", b"")
            total += len(parte)
            if total > TAMANHO_MAXIMO_REQUISICAO:
                return await recusar()
            partes.append(parte)
            if not mensagem.get("more_body", False):
                break
        corpo = b"".join(partes)
        entregue = False

        async def receber():
            nonlocal entregue
            if not entregue:
                entregue = True
                return {"type": "http.request", "body": corpo, "more_body": False}
            return await receive()

        await self.app(scope, receber, enviar)
