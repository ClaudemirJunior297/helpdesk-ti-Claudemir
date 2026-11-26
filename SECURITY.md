# Segurança

## Versão em microsserviços

As proteções abaixo se aplicam aos projetos em `services/`. O diretório `app/`
é a referência monolítica e não é implantado pelo Compose atual.

- Todos os serviços conferem o JWT localmente; Inventário e Chamados também
  consultam a conta ativa e o perfil atual em Usuários por HTTP, com o token original.
- `JWT_SEGREDO` é obrigatório e deve ser idêntico em todos os serviços. Segredo
  ausente ou menor que 32 caracteres impede a inicialização; não existe fallback
  aleatório independente nas novas aplicações.
- Apenas o gateway publica `127.0.0.1:8000`; a rede Docker é interna e cada banco
  SQLite possui um volume exclusivo. O gateway não monta bancos e é o único
  participante da rede adicional `entrada`, que permite publicar sua porta local.
- Requisições são limitadas a 64 KiB inclusive sem `Content-Length`. A proteção
  e os cabeçalhos são aplicados em cada serviço e também no gateway.
- Os destinos HTTP são configurados pelo operador, nunca pelo cliente. Há timeout,
  não são seguidos redirecionamentos e não são confiados cabeçalhos de proxy recebidos.
- O bloqueio de login fica em memória em Usuários. Como o cliente imediato é o
  gateway, o limite por e-mail/endereço agrega os acessos desse e-mail pelo gateway.
  Réplicas e implantação pública exigem planejamento de um limitador compartilhado.
- O segredo HS256 compartilhado permite a qualquer serviço comprometido forjar
  tokens: rede interna e privilégio mínimo reduzem exposição, mas não eliminam
  esse risco. Uma evolução seria assinatura assimétrica com a chave privada
  somente em Usuários.

As exceções públicas continuam sendo login, saúde, arquivos da tela e documentação
quando `DOCS=1`. Os testes verificam segurança diretamente nas APIs, além do gateway.
Os testes de desenvolvimento que usam portas locais extras não representam a
exposição de rede do Compose.

O ambiente de aula usa bancos novos. Não foi feita migração nem exclusão do banco
do monólito. Com `DADOS_EXEMPLO=0` em uma base nova, é necessário provisionar um
administrador por um procedimento operacional confiável; não há cadastro público
nem senha de administrador embutida para produção.

Este projeto é didático, mas segue práticas de segurança reais. Esta página
explica o que já está protegido e o que fica como responsabilidade de quem
for colocar o sistema em produção.

## O que está protegido

| Risco | Proteção |
|---|---|
| Acesso sem login | Todas as rotas, exceto `/auth/login`, `/saude` e a tela, exigem token JWT (`Authorization: Bearer ...`). |
| Senhas vazadas do banco | Senhas guardadas só como hash **scrypt** com sal aleatório. A senha nunca é salva nem devolvida pela API. |
| Adivinhar senhas | Bloqueio temporário após 5 tentativas erradas (por e-mail e endereço). Mensagem igual para e-mail inexistente e senha errada. |
| Token falsificado | Token assinado (HS256) com segredo do servidor, com validade, emissor e algoritmo fixos (tokens `alg: none` são recusados). |
| Ver ou mexer no que não é seu | Permissões por perfil: o solicitante só vê os próprios chamados e notificações; só técnicos e administradores atribuem e resolvem; só administradores criam usuários. |
| Agir em nome de outra pessoa | O solicitante e o autor do comentário vêm do token, não do corpo da requisição. Campos extras são recusados. |
| Descobrir o que existe | Chamado de outra pessoa responde "não encontrado" (404), sem revelar que existe. A lista de usuários não mostra e-mails. |
| XSS na tela | Todo texto vindo da API é escapado antes de entrar no HTML; não há scripts embutidos na página; política CSP só permite scripts do próprio servidor. |
| Clickjacking e outros | Cabeçalhos `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`. |
| Dados enormes | Limites de tamanho em todos os campos e corpo da requisição limitado a 64 KB. |
| SQL injection | Acesso ao banco só pelo SQLAlchemy, com parâmetros (sem SQL montado com texto). |
| Erros que vazam detalhes | Erros de banco respondem com mensagem genérica. |
| Dependências vulneráveis | Versões fixas, `pip-audit` no GitHub Actions a cada envio e Dependabot semanal. |
| Contêiner | Roda como usuário sem privilégios, sistema de arquivos somente leitura, sem capacidades extras, porta exposta só em `127.0.0.1`. |
| Segredos no código | Segredos só por variável de ambiente (`.env`, fora do Git). |

## Antes de usar em produção

- Defina `JWT_SEGREDO` com pelo menos 32 caracteres aleatórios.
- Rode com `DADOS_EXEMPLO=0` (os usuários de exemplo têm senha conhecida) e `DOCS=0`.
- Coloque o sistema atrás de HTTPS (por exemplo, um proxy reverso com certificado).
- Troque o SQLite por um banco gerenciado (PostgreSQL) com backup.
- O limite de tentativas de login fica em memória: com várias instâncias, use um armazenamento compartilhado (Redis).

## Como relatar um problema

Encontrou uma falha? Não abra uma issue pública: envie os detalhes diretamente ao professor.
