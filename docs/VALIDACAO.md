# Registro de validação

## Referência: monólito — 23/11/2026

- Python 3.12.14 em ambiente virtual local, dependências originais fixadas.
- `python -m pytest -q`: **36 passaram**, 1 aviso de depreciação do TestClient.
- Uvicorn em `127.0.0.1:8000`, banco temporário `baseline.db` (ignorado pelo Git).
- HTTP real: login de Carla e Ana; abrir com equipamento, atribuir a Carla,
  comentar, resolver e fechar; tela 200; sem token 401; chamado de outra pessoa 404.
- Docker não está instalado/disponível neste ambiente. Não confundir os testes
  com processos Python com uma execução efetiva de Docker Compose.

O diretório `app/` preserva a referência monolítica. A implantação final usará
somente os projetos em `services/`.

## Etapa 1: Usuarios

- Projeto independente em services/usuarios, banco contendo somente usuarios.
- Teste HTTP com processo real: login, token, dados publicos, permissoes, cadastro e hash.
- python -m pytest tests/integration -q: 1 passou.


## Etapa 2: Inventario

- Segundo projeto independente; seu banco contem apenas ativos.
- JWT conferido localmente; conta ativa e perfil consultados por HTTP com o token original.
- Usuarios parado: Inventario responde 503; requisicao sem token continua recebendo 401.
- python -m pytest tests/integration -q: 3 passaram.


## Etapa 3: Chamados

- Terceiro projeto e banco exclusivos: chamados, comentarios e notificacoes.
- FKs externas removidas; FK interna de comentario para chamado preservada.
- HTTP real verifica equipamento/tecnico, SLA, transicoes, comentarios, painel e notificacoes.
- Quedas de Inventario e Usuarios retornam 503 sem criar chamado parcial; leitura de chamados funciona sem Inventario.
- python -m pytest tests/integration -q: 5 passaram.


## Etapa 4: Gateway, Compose e seguranca adicional

- 36 contratos originais executados novamente por HTTP via gateway, mais o teste de queda/recuperacao: 37 passaram.
- Tokens falsos/vencidos/sem assinatura, limite de corpo chunked e conta desativada verificados diretamente nos servicos: 6 testes passaram, incluindo timeout real e repasse exato do token.
- Isolamento estatico do Compose e ausencia de modelos de outros dominios: 2 testes passaram.
- Navegador: login, abrir, atribuir, resolver e fechar via localhost:8000. Indicadores de saude e botao de atualizar conferidos. Evidencia em microsservicos-validado.jpg.
- Script verificar_compose.py validado contra os processos locais, sem --falha. A variante com Docker ainda esta pendente.
- pip-audit -r services/chamados/requirements.txt: nenhuma vulnerabilidade conhecida. Esse arquivo contem a uniao das dependencias de runtime usadas nos projetos.
- Corrigido isolamento do limitador remoto entre testes e conflito de nomes na coleta da suite completa.

