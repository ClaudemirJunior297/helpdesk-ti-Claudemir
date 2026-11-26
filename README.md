# HelpDesk TI — Microsserviços

Sistema de atendimento de TI desenvolvido com Python e FastAPI, organizado em serviços independentes de **Usuários**, **Inventário** e **Chamados**, com um **API Gateway** como ponto único de acesso.

**Autor:** Claudemir Eustáquio Lemos

**Disciplina:** Arquitetura de Software

**Professor:** Filipe Cavalcante

Projeto desenvolvido a partir do [HelpDesk TI](https://github.com/prof-filipecavalcante/helpdesk-ti), conforme os requisitos do [DESAFIO.md](DESAFIO.md).

## Funcionalidades

- Autenticação por e-mail e senha, com token JWT.
- Controle de acesso por perfil: solicitante, técnico e administrador.
- Cadastro e consulta de usuários e equipamentos.
- Abertura, atribuição, resolução, fechamento e reabertura de chamados.
- Comentários e notificações relacionados ao atendimento.
- Cálculo de prazo de atendimento por prioridade (SLA).
- Painel com totais por status e chamados atrasados.
- Indicadores de disponibilidade dos serviços na interface.
- Documentação unificada das APIs pelo Swagger.

## Arquitetura

```mermaid
flowchart TB
    Navegador["Navegador · localhost:8000"] --> Gateway["API Gateway · rede de entrada"]

    subgraph Interna["Rede interna Docker"]
        Usuarios[Serviço de Usuários]
        Inventario[Serviço de Inventário]
        Chamados[Serviço de Chamados]
        BU[(usuarios.db)]
        BI[(inventario.db)]
        BC[(chamados.db)]

        Inventario -->|"HTTP · conta ativa"| Usuarios
        Chamados -->|"HTTP · conta ativa e técnico"| Usuarios
        Chamados -->|"HTTP · equipamento"| Inventario
        Usuarios --> BU
        Inventario --> BI
        Chamados --> BC
    end

    Gateway -->|"/auth e /usuarios"| Usuarios
    Gateway -->|"/ativos"| Inventario
    Gateway -->|"/chamados e /notificacoes"| Chamados
```

| Serviço | Responsabilidade | Banco |
|---|---|---|
| Usuários | Login, senhas, usuários e perfis | `usuarios.db` |
| Inventário | Cadastro e consulta de equipamentos | `inventario.db` |
| Chamados | Atendimento, SLA, comentários, painel e notificações | `chamados.db` |
| Gateway | Interface, encaminhamento de requisições e saúde agregada | Sem banco |

Cada serviço possui seu próprio projeto, `Dockerfile` e dependências. Os bancos SQLite ficam em volumes persistentes exclusivos; nenhum serviço acessa o banco de outro.

Somente o gateway publica a porta `127.0.0.1:8000`. Ele participa das redes `entrada` e `interna`, enquanto os demais serviços permanecem exclusivamente na rede interna.

## Tecnologias

Python 3.12, FastAPI, SQLAlchemy, SQLite, Pydantic, PyJWT, HTTPX, Docker Compose e Pytest. A interface utiliza HTML, CSS e JavaScript.

## Execução com Docker

**Pré-requisitos:** Docker Desktop ou Docker Engine com Compose e suporte a contêineres Linux. O script de configuração requer Python 3.11 ou superior.

Na raiz do repositório, criar a configuração local:

```bash
python scripts/configurar.py
```

O script gera um arquivo `.env` com segredo JWT aleatório e preserva um arquivo existente. O modelo de configuração está em [.env.example](.env.example), e o `.env` é ignorado pelo Git.

Iniciar a aplicação:

```bash
docker compose up --build
```

Consultar o estado dos contêineres:

```bash
docker compose ps
```

| Recurso | Endereço |
|---|---|
| Interface | [http://localhost:8000](http://localhost:8000) |
| Swagger | [http://localhost:8000/docs](http://localhost:8000/docs) |
| Saúde dos serviços | [http://localhost:8000/saude](http://localhost:8000/saude) |

Para encerrar a aplicação, preservando os volumes:

```bash
docker compose down
```

Os serviços também podem ser iniciados individualmente, por exemplo, com `docker compose up --build usuarios`. Operações que dependem de serviços indisponíveis retornam erro 503.

## Desenvolvimento sem Docker

No Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe scripts/configurar.py
.venv\Scripts\python.exe scripts/iniciar_local.py
```

No Linux ou macOS, o executável do ambiente virtual é `.venv/bin/python`.

O inicializador executa Usuários na porta 8001, Inventário na 8002, Chamados na 8003 e Gateway na 8000, todos em `127.0.0.1`. Os bancos de desenvolvimento ficam em `.local-data/`. `Ctrl+C` encerra os processos.

## Contas de demonstração

Com `DADOS_EXEMPLO=1`, a primeira inicialização de bancos vazios cria cinco usuários e três equipamentos. A senha padrão é **`Helpdesk2026`**.

| E-mail | Perfil |
|---|---|
| `admin@empresa.com` | Administrador |
| `carla@empresa.com` | Técnico |
| `diego@empresa.com` | Técnico |
| `ana@empresa.com` | Solicitante |
| `bruno@empresa.com` | Solicitante |

A variável `SENHA_EXEMPLO` define a senha durante a criação dessas contas; alterações posteriores não modificam senhas já cadastradas. O banco de chamados é iniciado vazio. As contas de demonstração são destinadas ao ambiente acadêmico.

## Regras de atendimento

| Prioridade | Prazo de SLA |
|---|---|
| Crítica | 4 horas |
| Alta | 8 horas |
| Média | 24 horas |
| Baixa | 72 horas |

O fluxo de atendimento é `aberto → em_atendimento → resolvido → fechado`. A atribuição a um técnico inicia o atendimento. Um chamado resolvido pode ser reaberto, retornando a `em_atendimento`. Chamados fechados não recebem comentários.

Solicitantes consultam e comentam apenas os próprios chamados, podendo fechar ou reabrir os que estiverem resolvidos. Técnicos e administradores acessam todos os chamados e podem atribuir e resolver atendimentos. Apenas administradores cadastram usuários. As notificações são visíveis somente ao destinatário.

## Decisões arquiteturais

- **Separação incremental:** o monólito foi executado e testado antes da extração de cada serviço. O diretório `app/` mantém a referência original e não é utilizado nas imagens da versão distribuída.
- **Referências entre serviços:** IDs de usuários e equipamentos substituem as chaves estrangeiras externas. A relação entre comentário e chamado permanece no mesmo banco.
- **Comunicação HTTP:** Chamados valida técnicos e equipamentos pela rede antes de gravar a operação. O cabeçalho `Authorization` original é repassado nas chamadas.
- **Tratamento de indisponibilidade:** chamadas entre serviços têm timeout de 2 segundos por operação de rede; o gateway utiliza 15 segundos. Falhas de conexão, timeout e erros do servidor remoto resultam em 503, sem repetição automática de escritas.
- **Validação de identidade:** cada serviço verifica o JWT localmente. Inventário e Chamados também consultam Usuários para confirmar conta ativa e perfil atual. Essa escolha preserva as regras de acesso, mas mantém uma dependência da disponibilidade de Usuários.
- **Notificações locais:** as notificações permanecem no serviço de Chamados. Não há fila de mensagens nem serviço independente de notificações.
- **Disponibilidade visível:** cada serviço oferece `/saude`. O gateway agrega os estados, exibidos na interface. Seu HTTP 200 indica que o gateway responde; o corpo pode sinalizar estado `degradado`.

## Segurança

- Segredo JWT obrigatório, com pelo menos 32 caracteres, fornecido pelo ambiente.
- Validação de assinatura, emissor, expiração e algoritmo do token em cada serviço.
- Senhas armazenadas com hash scrypt e bloqueio temporário de tentativas de login.
- Permissões por perfil e identificação do solicitante e autor a partir da autenticação.
- Validação de entrada, rejeição de campos extras e limite de corpo de 64 KiB.
- Escape de HTML, política CSP e cabeçalhos de segurança.
- Contêineres sem root, com raiz somente leitura, capacidades removidas e `no-new-privileges`.
- Rede interna para os serviços e volumes exclusivos para os bancos.

As limitações e considerações para produção estão documentadas em [SECURITY.md](SECURITY.md).

## Testes e validação

Após instalar as dependências de desenvolvimento:

```bash
python -m pytest -q
```

Execução dos contratos originais através do gateway:

```bash
python -m pytest tests/distribuidos -q
```

Testes de integração, autenticação por serviço, timeout e falhas:

```bash
python -m pytest tests/integration -q
```

Com os contêineres em execução, a verificação automatizada cria um chamado de demonstração e testa a parada e recuperação do Inventário:

```bash
python scripts/verificar_compose.py --falha
```

O script utiliza as contas de demonstração. Se a senha inicial foi personalizada, a mesma `SENHA_EXEMPLO` deve estar definida no ambiente do terminal.

**Resultados registrados:** 86 testes aprovados na suíte completa de 23/11/2026. Em 26/11/2026, o fluxo completo foi validado no Docker Compose, com quatro contêineres saudáveis, permissões preservadas, resposta 503 durante a indisponibilidade do Inventário e recuperação após sua inicialização. Os dois testes de arquitetura também passaram após o ajuste da rede de entrada do gateway.

O workflow do GitHub Actions está configurado para executar testes, auditar dependências e validar o Compose. Os detalhes das verificações locais estão no [registro de validação](docs/VALIDACAO.md).

## Interface

![Painel do HelpDesk com disponibilidade dos serviços e chamado concluído](docs/microsservicos-validado.jpg)
