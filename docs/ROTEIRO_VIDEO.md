# Roteiro do vídeo — aproximadamente 5 minutos e 30 segundos

Grave a tela com sua voz e use suas palavras. Antes, leia as decisões do README e ensaie uma vez. O vídeo deve mostrar a execução com **Docker Compose**; a execução local em Python é uma alternativa de desenvolvimento, não a evidência de contêineres exigida pelo professor.

## Preparação (fora da gravação)

- Docker instalado e iniciado, `.env` configurado, porta 8000 livre.
- Se o inicializador local estiver aberto, encerre-o com `Ctrl+C` antes do Compose.
- Terminal na raiz do repositório, README com Mermaid aberto, navegador em `http://localhost:8000`.
- Use Carla (`carla@empresa.com`) e Ana (`ana@empresa.com`), senha de aula `Helpdesk2026`.
- Não mostre o conteúdo do `.env` nem imprima tokens no terminal.
- Deixe um segundo terminal disponível para `docker compose ps`, `stop` e `start`.

## Sequência obrigatória

| Tempo | O que mostrar | Ideia para explicar com suas palavras |
|---|---|---|
| 0:00–0:40 | Diagrama do README | “Separei Usuários, Inventário e Chamados. A tela entra pelo gateway na porta 8000. Cada serviço tem um banco. As setas HTTP levam o token do usuário.” |
| 0:40–1:10 | `docker compose up --build`; depois `docker compose ps` | “Cada imagem é construída com seu próprio projeto. Apenas o gateway publica uma porta; os outros contêineres ficam na rede interna.” |
| 1:10–2:15 | Login como Carla; abrir com equipamento; atribuir; resolver; fechar | “As regras continuam: atribuir inicia o atendimento; resolver permite confirmar ou reabrir. A prioridade alta dá oito horas de SLA. As notificações acompanham o fluxo.” |
| 2:15–2:55 | 401 sem token; Ana não acessa o chamado de Carla | “O gateway não é a única barreira: cada serviço confere o JWT. O perfil também é validado. O 404 evita revelar chamados de outra pessoa.” |
| 2:55–3:25 | Arquivos/volumes distintos | “SQLite é embarcado: não precisa de contêiner próprio. Há três bancos em três volumes, e cada contêiner monta somente o seu.” |
| 3:25–4:35 | Parar Inventário, mostrar continuidade e erro 503, iniciar de novo | “A falha não derruba Usuários nem a listagem de Chamados. Ao precisar conferir um equipamento, o serviço responde 503. O timeout também protege contra um servidor lento.” |
| 4:35–5:10 | Código curto e histórico dos commits | “Troquei chamadas de função por HTTP e retirei FKs externas. Cada serviço pode ser publicado sozinho. Em troca, preciso lidar com rede, falhas e autenticação entre serviços.” |
| 5:10–5:30 | Testes e indicadores de saúde | “Mantive os contratos antigos e acrescentei testes diretos por serviço, timeout e falhas. As notificações continuam locais; não implementei o bônus da fila.” |

Se a construção demorar, prepare as imagens antes e execute `docker compose up --build` novamente durante a gravação; explique que o Docker está reutilizando o cache. Não apresente uma execução em Python como se fosse Docker.

## Comandos prontos para demonstração

### 1. Subir e mostrar contêineres

```bash
docker compose up --build
# Em outro terminal:
docker compose ps
```

### 2. Segurança

Sem token (funciona em PowerShell):

```powershell
curl.exe -i http://localhost:8000/chamados
```

Resultado esperado: **401**. Em seguida, faça login como Ana na interface e mostre que o chamado de Carla não aparece. Para demonstrar o 404 explicitamente, use PowerShell 7; substitua `1` pelo número do chamado criado como Carla:

```powershell
$base = 'http://localhost:8000'
$login = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType 'application/json' -Body '{"email":"ana@empresa.com","senha":"Helpdesk2026"}'
$cab = @{ Authorization = "Bearer $($login.access_token)" }
(Invoke-WebRequest "$base/chamados/1" -Headers $cab -SkipHttpErrorCheck).StatusCode
```

Resultado esperado: **404**. Não digite `$login` sozinho: isso exibiria o token. Volte a Carla para o teste de falha.

### 3. Bancos separados

```bash
docker compose exec -T usuarios ls -l /dados
docker compose exec -T inventario ls -l /dados
docker compose exec -T chamados ls -l /dados
```

Mostre `usuarios.db`, `inventario.db` e `chamados.db` em contêineres diferentes. Abra também o trecho `volumes` do Compose: cada serviço monta um volume com nome distinto. A única FK restante entre entidades de chamados está dentro de seu próprio banco (comentário → chamado).

### 4. Falha do Inventário

Na tela, entre como Carla, preencha um novo chamado e selecione um equipamento **antes de parar o Inventário**. Mantenha essa tela aberta, sem atualizar ainda.

```bash
docker compose stop inventario
```

Clique em **Abrir chamado**: deve aparecer a mensagem de indisponibilidade. O equipamento estava selecionado, então a operação realmente precisou consultar o Inventário. Depois clique em **Atualizar painel**: o indicador deve mostrar Inventário indisponível e a lista de chamados continuar visível. Após atualizar, a lista de equipamentos fica vazia porque seu serviço está parado.

Para mostrar também a lista de usuários e os códigos de resposta, no PowerShell 7:

```powershell
$base = 'http://localhost:8000'
$login = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType 'application/json' -Body '{"email":"carla@empresa.com","senha":"Helpdesk2026"}'
$cab = @{ Authorization = "Bearer $($login.access_token)" }
(Invoke-WebRequest "$base/usuarios" -Headers $cab).StatusCode
(Invoke-WebRequest "$base/chamados" -Headers $cab).StatusCode
(Invoke-WebRequest "$base/chamados" -Method Post -Headers $cab -ContentType 'application/json' -Body '{"titulo":"Teste de falha","descricao":"Inventario parado","prioridade":"alta","ativo_id":1}' -SkipHttpErrorCheck).StatusCode
```

Resultados esperados: **200, 200, 503**. Use o ID de um equipamento existente, se os dados não forem os iniciais.

```bash
docker compose start inventario
```

Espere o serviço iniciar e clique em **Atualizar painel**; os três indicadores devem ficar disponíveis. Tente abrir novamente para mostrar a recuperação.

### 5. Histórico e testes

```bash
git log --oneline -6
python -m pytest tests/integration -q
```

Não precisa esperar toda a suíte durante o vídeo: pode mostrar uma execução concluída previamente, explicando que o resultado foi obtido antes. O registro `docs/VALIDACAO.md` separa as evidências de cada etapa.

## Respostas para perguntas do professor

- **Por que não manter as FKs?** Cada banco pertence a um serviço. Uma FK externa exigiria acesso ou acoplamento ao banco alheio; agora a existência do técnico/equipamento é consultada por HTTP.
- **Qual é a falha que ficou isolada?** Inventário pode parar sem impedir a lista de usuários e de chamados. Abrir com equipamento falha de forma controlada; sem equipamento não precisa do Inventário.
- **E se Usuários parar?** O login e as verificações de conta ativa ficam indisponíveis. Inventário e Chamados retornam 503 nas operações autenticadas. Essa dependência foi mantida para preservar a checagem de conta ativa e perfil atual.
- **Por que não usar só o perfil no token?** Ele poderia estar desatualizado depois de uma alteração de perfil ou desativação. A consulta a Usuários mantém a regra original.
- **O que acontece com os dados antigos?** O monólito e seu banco não são apagados. A versão distribuída cria bancos novos; uma migração de dados reais não foi implementada nem executada.
- **Por que SQLite?** Mantém a tecnologia original e simplifica a atividade. Cada instância tem arquivo e volume exclusivos. Para escala e réplicas, é necessário planejar outro banco e migrações.
- **O que falta no bônus?** Não há Redis/RabbitMQ nem consumidor de eventos. Há rotas de saúde e testes por domínio/segurança.
- **Qual a principal dificuldade nova?** A rede pode falhar ou demorar; também há mais implantações, segredos compartilhados e observabilidade para administrar.

## Antes de entregar

1. A execução real do Compose foi validada em 26/11/2026. Antes de gravar, confira novamente `docker compose ps` com todos os contêineres saudáveis.
2. Revisar os commits e a autoria com `git log --format="%h %an <%ae> %s"`.
3. Gravar entre 4 e 6 minutos e publicar no YouTube como não listado ou no Drive com acesso pelo link.
4. Inserir o link real na primeira seção do README. Não usar um link fictício.
5. Revisar o repositório antes de autorizar o push; esta implementação não fez push.
