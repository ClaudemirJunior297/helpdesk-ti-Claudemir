# HelpDesk TI · Microsserviços

**Vídeo de demonstração:** pendente de gravação — substitua esta linha pelo link do YouTube não listado ou do Google Drive antes da entrega.

**Autor:** Claudemir Eustáquio Lemos · Atividade de Arquitetura de Software, Prof. Filipe Cavalcante.

O HelpDesk foi dividido em três projetos independentes, com um gateway na porta **8000**. A tela, o login, as permissões, o SLA, os comentários, o painel e as notificações foram preservados. A interface também mostra a disponibilidade dos serviços e permite atualizar o painel.

[Desafio original](DESAFIO.md) · [Roteiro do vídeo](docs/ROTEIRO_VIDEO.md) · [Registro de validação](docs/VALIDACAO.md) · [Segurança](SECURITY.md)

## Arquitetura

```mermaid
flowchart TB
    Navegador["Tela do HelpDesk · localhost:8000"] --> Gateway["API Gateway · única porta publicada"]
    subgraph Rede["Rede Docker interna"]
        Gateway -->|"/auth e /usuarios"| Usuarios[Serviço de Usuários]
        Gateway -->|"/ativos"| Inventario[Serviço de Inventário]
        Gateway -->|"/chamados e /notificacoes"| Chamados[Serviço de Chamados]
        Inventario -->|"HTTP: conta ativa + token original"| Usuarios
        Chamados -->|"HTTP: conta ativa e técnico + token original"| Usuarios
        Chamados -->|"HTTP: equipamento + token original"| Inventario
        Usuarios --> BU[(usuarios.db · volume exclusivo)]
        Inventario --> BI[(inventario.db · volume exclusivo)]
        Chamados --> BC[(chamados.db · volume exclusivo)]
    end
```

| Projeto | Responsabilidade | Tabelas próprias |
|---|---|---|
| `services/usuarios` | Login, senhas scrypt, usuários e perfis | `usuarios` |
| `services/inventario` | Cadastro, consulta e filtro de equipamentos | `ativos` |
| `services/chamados` | SLA, atribuição, status, comentários, painel e notificações | `chamados`, `comentarios`, `notificacoes` |
| `services/gateway` | Tela, encaminhamento HTTP, documentação e saúde agregada | Nenhuma |

Cada projeto tem seu próprio `Dockerfile`, dependências e pacote `app`. O contexto de construção é a pasta do próprio serviço: nenhuma imagem precisa do código dos outros serviços.

Os bancos são **SQLite**, embarcados nos respectivos contêineres, com **três volumes persistentes distintos**. Não é necessário um contêiner de banco adicional para SQLite. Nenhum serviço monta o volume de outro. Somente o gateway participa também da rede `entrada`, necessária para publicar `127.0.0.1:8000`; os três serviços permanecem exclusivamente na rede `interna`.

## Como executar

### Com Docker Compose

Pré-requisito: Docker Engine/Desktop em execução, com Docker Compose v2 e contêineres Linux.

Na raiz deste repositório, prepare o segredo **uma única vez**:

```bash
python scripts/configurar.py
```

O script cria `.env` com um segredo aleatório forte e preserva um arquivo existente. No ambiente Windows preparado neste trabalho, pode usar `.venv\Scripts\python.exe` no lugar de `python`. O `.env` local já foi preparado e está ignorado pelo Git.

Alternativa sem Python instalado no computador:

```bash
docker run --rm python:3.12-slim python -c "import secrets; print('JWT_SEGREDO='+secrets.token_urlsafe(48))" > .env
```

Use essa alternativa somente se ainda não houver `.env`, pois o redirecionamento sobrescreve o arquivo.

Depois, todos os serviços e bancos sobem com:

```bash
docker compose up --build
```

Em outro terminal:

```bash
docker compose ps
```

- Tela: [http://localhost:8000](http://localhost:8000)
- Swagger unificado: [http://localhost:8000/docs](http://localhost:8000/docs)
- Disponibilidade: [http://localhost:8000/saude](http://localhost:8000/saude)

Para parar: `docker compose down`. Os volumes são preservados. Não use `down -v` se quiser manter os dados.

Um serviço pode iniciar sozinho, por exemplo `docker compose up --build usuarios` ou `docker compose up --build chamados`. Chamados inicia e responde à saúde sem os demais; operações que precisam deles retornam 503. Para o fluxo completo, execute o conjunto.

### Sem Docker, para desenvolvimento

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe scripts/configurar.py
.venv\Scripts\python.exe scripts/iniciar_local.py
```

No Linux/macOS, use `.venv/bin/python`. O inicializador abre quatro processos: Usuários em 8001, Inventário em 8002, Chamados em 8003 e Gateway em 8000. Todos ficam em `127.0.0.1`; os bancos locais ficam em `.local-data/`, fora do Git. `Ctrl+C` encerra o conjunto.

Essa alternativa valida a aplicação por HTTP, mas **não substitui a validação dos contêineres**. No Compose, somente a porta 8000 é publicada; as portas internas usadas no desenvolvimento não são publicadas.

## Contas de acesso

Com `DADOS_EXEMPLO=1`, bancos novos recebem as contas abaixo e três equipamentos. A senha padrão de aula é **`Helpdesk2026`**, configurável por `SENHA_EXEMPLO` antes da primeira inicialização.

| E-mail | Perfil |
|---|---|
| `admin@empresa.com` | Administrador |
| `carla@empresa.com` | Técnica |
| `diego@empresa.com` | Técnico |
| `ana@empresa.com` | Solicitante |
| `bruno@empresa.com` | Solicitante |

Chamados começa vazio para a demonstração; os três chamados fictícios do monólito não são inseridos na nova base. Mudar `SENHA_EXEMPLO` depois que as contas existem não altera as senhas já gravadas.

## Funcionalidades e permissões

| Ação | Solicitante | Técnico / administrador |
|---|---|---|
| Abrir chamado | Em seu nome | Em seu nome |
| Ver, comentar e consultar painel | Apenas próprios chamados | Todos |
| Atribuir e resolver | Não | Sim |
| Fechar ou reabrir resolvido | Apenas próprio chamado | Sim |
| Cadastrar equipamento | Não | Sim |
| Cadastrar usuário | Não | Somente administrador |
| Consultar notificações | Apenas próprias | Apenas próprias |

SLA preservado: **crítica 4 h, alta 8 h, média 24 h, baixa 72 h**. O fluxo é `aberto → em_atendimento → resolvido → fechado`; um resolvido pode voltar a atendimento. Atribuir um técnico inicia o atendimento. Chamados fechados não recebem comentários. Comentários e cadastros também estão disponíveis na API/Swagger, como no monólito.

## Decisões de implementação

1. **Extração incremental.** Primeiro foi executado e testado o monólito; depois Usuários, Inventário e Chamados foram extraídos, com validação HTTP e commits separados. O gateway foi integrado depois. `app/` permanece como referência histórica testável e não entra nas imagens dos serviços.
2. **Referências externas por ID.** `solicitante_id`, `tecnico_id`, `ativo_id` e `autor_id` não têm FK para outro banco. A FK de comentário para chamado continua no mesmo banco. Chamados verifica equipamento e técnico por HTTP antes de gravar a operação.
3. **Timeout e falhas.** As chamadas entre serviços têm timeout de 2 segundos por operação de rede; o gateway usa 15 segundos para comportar chamadas encadeadas. Conexão recusada, timeout ou erro de servidor viram 503 com uma mensagem clara. 401, 403, 404 e 422 são preservados. Não há repetição automática de escritas.
4. **Conta ativa, além do JWT.** Todos os serviços validam assinatura, emissor, expiração e algoritmo localmente. Inventário e Chamados consultam `/auth/eu` em Usuários com o token original para manter a checagem de conta ativa e perfil atual. Isso evita aceitar indefinidamente um perfil antigo, mas torna as operações autenticadas dependentes da disponibilidade de Usuários.
5. **Gateway restrito.** Encaminha apenas prefixos conhecidos, preserva o token e os parâmetros da consulta e não aceita destinos arbitrários. A interface continua usando URLs relativas. O Swagger reúne os contratos dos três serviços.
6. **Notificações preservadas, sem fila.** Permanecem no serviço de Chamados. A fila e o quarto serviço são bônus e não foram implementados. Não se afirma que há entrega assíncrona ou isolamento de falhas das notificações.
7. **Código comum pequeno e independente.** Autenticação e proteção HTTP têm cópias locais para que cada projeto seja construído sozinho. A contrapartida é atualizar todas as cópias ao corrigir segurança; testes diretos cobrem cada serviço. Uma biblioteca versionada seria uma evolução possível.
8. **Saúde visível.** Cada serviço oferece `/saude`. O gateway agrega os estados e a tela mostra disponibilidade. HTTP 200 na saúde do gateway significa que ele está vivo; o corpo pode indicar `degradado`. Saúde é uma verificação simples, não um diagnóstico completo de banco ou capacidade.

## Segurança

- `JWT_SEGREDO` obrigatório, de pelo menos 32 caracteres, vem do ambiente; `.env` nunca é versionado.
- Somente `127.0.0.1:8000` é publicado no Compose; rede interna e volumes separados.
- Contêineres executam sem root, com sistema de arquivos somente leitura, sem capacidades extras e com `no-new-privileges`.
- Senhas scrypt, bloqueio de tentativas de login e mensagens genéricas preservados.
- Campos extras recusados, autor e solicitante derivados da autenticação, dados públicos sem e-mail.
- CSP, escape HTML, cabeçalhos de segurança e limite de 64 KiB, inclusive para envio em partes sem `Content-Length`.
- Como o login passa pelo gateway, o limitador em memória usa o endereço do gateway junto ao e-mail; tentativas desse e-mail por vários clientes compartilham o bloqueio. Uma implantação com réplicas exigiria um limitador compartilhado.

Veja [SECURITY.md](SECURITY.md) para as limitações e preparação de produção.

## Testes e evidências

Resultado local final: **86 testes passaram**, com um aviso de depreciação do TestClient.
A auditoria das dependências de runtime não encontrou vulnerabilidades conhecidas.
O fluxo completo foi validado também no navegador. Em **26/11/2026**, a execução real
do Docker Compose foi concluída: quatro contêineres saudáveis, fluxo completo,
permissões, falha do Inventário com 503 e recuperação confirmados.

```bash
python -m pytest -q
# Somente os contratos originais contra o gateway:
python -m pytest tests/distribuidos -q
# Integração, segurança por serviço e falhas reais de processos:
python -m pytest tests/integration -q
```

Os testes distribuídos iniciam processos Uvicorn reais, fazem chamadas HTTP e usam bancos temporários separados. A preparação dos testes pode inspecionar esses bancos para verificar isolamento; o código dos serviços não acessa bancos alheios.

Com Compose já iniciado, há um roteiro automatizado adicional (cria um chamado de demonstração):

```bash
python scripts/verificar_compose.py --falha
```

Ele verifica login, permissões, fluxo, comentários e notificações, para o Inventário, verifica 503 e continuidade das listas e inicia o Inventário novamente. Use as contas de exemplo; se mudou a senha, exporte `SENHA_EXEMPLO` no terminal.

O GitHub Actions foi preparado para rodar os testes, auditar dependências e construir/testar o Compose. **Nenhum push foi feito; o workflow ainda não foi executado no GitHub.** Consulte [o registro](docs/VALIDACAO.md) para distinguir resultados efetivamente obtidos de validações pendentes.

![Fluxo concluído pela interface do gateway](docs/microsservicos-validado.jpg)

## Para apresentar ao professor

Explique: “Antes, os módulos conversavam por funções e compartilhavam um banco. Agora cada serviço tem seu processo e seu banco. Chamados precisa pedir dados por HTTP, enviando o token de quem está usando. Ganhei implantação independente e isolamento da falha do Inventário, mas precisei tratar timeout, autenticação entre serviços e referências sem FK.”

Siga o [roteiro de 4 a 6 minutos](docs/ROTEIRO_VIDEO.md). O Docker já foi validado neste computador. Antes de entregar, grave o vídeo, coloque o link no início deste README e revise os commits. O nome sugerido pelo desafio é `helpdesk-microsservicos-<seu-nome>`; este fork manteve seu nome e remoto atuais. Não houve renomeação nem publicação automática.
