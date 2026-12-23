# PLAN.md — FinTrack até o "100%"

Levantamento feito em 29/11/2026 sobre o estado atual (refactor de agosto, ainda sem commit).

**Ponto de partida:** 283 testes passando, cobertura de 98%, `ruff` limpo, models e migrations em sincronia (`flask db check` não detecta diferenças).

**Definição de "100%":**
1. Sobe em produção com `docker-compose up` sem ajuste manual.
2. Todo fluxo de usuário funciona nesse ambiente, inclusive a recuperação de senha.
3. O CI testa contra o mesmo banco usado em produção.
4. A documentação corresponde ao código.
5. Não há bug de produto conhecido.

Cada item abaixo tem um critério de pronto verificável. A ordem das fases é a ordem sugerida.

---

## Fase 0 — Checkpoint (antes de tudo)

- [x] **0.1 Commitar o refactor de agosto.** São cerca de 36 arquivos modificados e 70 novos, sem commit desde 03/06. Criar uma branch e fazer commits por área: backend (camadas e deps), segurança (sessão/reset), frontend (core/features/partials/CSS), infra (Docker/nginx/CI/migrations) e testes. Inclui o `CLAUDE.md` e este `PLAN.md`.
  *Pronto quando:* `git status` estiver limpo e a CI estiver verde no push.

## Fase 1 — Bloqueadores de produção

- [x] **1.1 Driver do PostgreSQL ausente.** O `docker-compose.yml` usa `DATABASE_URL=postgresql://...`, mas o `psycopg2-binary` está comentado no `requirements.txt`. Em produção, a app quebra na inicialização com `ModuleNotFoundError: psycopg2`. Correção: habilitar o driver, de preferência `psycopg[binary]` 3 com URL `postgresql+psycopg://`.
  *Pronto quando:* `docker-compose up -d` subir, `/api/v1/health/` responder 200 e o `flask db upgrade` rodar contra o Postgres.
- [x] **1.2 E-mail de reset não funciona em produção.** As variáveis `MAIL_*` e `FRONTEND_URL` não estão no `docker-compose.yml` nem no `.env.example`. Sem elas, o link de reset só vai para o log e aponta para `http://localhost:5000`. Correção: repassar as variáveis no compose, documentá-las no `.env.example` e registrar um aviso no log ao subir em produção sem `MAIL_USERNAME`.
  *Pronto quando:* um reset em produção enviar um e-mail com link para o domínio real.
- [x] **1.3 Separar dependências de dev.** `pytest`, `pytest-flask`, `pytest-cov`, `factory-boy` e `faker` vão hoje para a imagem de produção. `factory-boy` e `faker` não são usados em nenhum teste. Correção: criar `requirements-dev.txt` com os pacotes de teste e o `ruff`, remover os que não são usados e ajustar a CI e o README.
  *Pronto quando:* a imagem final não tiver `pytest` instalado e a CI continuar verde.

## Fase 2 — Bugs de produto

- [x] **2.0 JSON inválido virava `{}`.** Encontrado no smoke test da Fase 1: um corpo malformado respondia "campo obrigatório ausente". Agora responde 400 `INVALID_JSON`.

- [x] **2.1 Alertas duplicados.** `GastoService._verificar_limite` cria um alerta novo a cada gasto lançado enquanto a categoria estiver acima de 80%. Dez lançamentos no mês geram dez alertas iguais. Correção: emitir no máximo um alerta por (categoria, mês, nível), ou seja, um `aviso` ao cruzar 80% e um `critico` ao cruzar 100%. Isso pode exigir colunas `categoria_id`/`periodo` em `Alerta` e uma migration.
  *Pronto quando:* existir um teste que lança 5 gastos acima de 80% e espera exatamente 1 alerta.
- [x] **2.2 Editar ou excluir um gasto não reavalia os alertas.** `atualizar` não chama `_verificar_limite`. Aumentar o valor de um gasto pode estourar o limite sem gerar alerta. Decidir a regra e cobrir com teste.
- [x] **2.3 Fluxos no navegador.** Passar manualmente por registro, onboarding com IA, lançamento, edição e exclusão de gasto, alertas, troca de mês, chat, reset de senha e expiração do token com refresh. Anotar o que quebrar e virar item aqui. Não existe teste automatizado do frontend.
  *Feito em 29/11/2026* num Chromium headless, com banco temporário e a IA real. Os fluxos passaram; o que quebrou virou os itens 2.4 a 2.9, já corrigidos e repetidos no navegador.
- [x] **2.4 Dados de quem saiu ficavam na aba.** Depois de "Sair", o login continuava preenchido com e-mail e senha (um clique em "Entrar" voltava à conta), e a próxima pessoa via o chat, a análise da IA e o passo do onboarding da anterior. O seletor de ano também duplicava. Correção: todo fim de sessão recarrega a página.
- [x] **2.5 Token com assinatura inválida prendia o usuário no app.** A API responde 422 `INVALID_TOKEN` (ex.: troca da `JWT_SECRET_KEY`), e o frontend só encerrava a sessão no 401.
- [x] **2.6 Falha passageira no refresh deslogava.** Queda de rede ou 429 no `/auth/refresh` apagava um refresh token válido. Agora só 401 e 422 encerram a sessão.
- [x] **2.7 Erros silenciosos ou enganosos.** Login sem rede não mostrava nada; IA indisponível no onboarding avançava como se não houvesse sugestões; "Limpar lidos" com erro dizia que não havia alertas lidos.
- [x] **2.8 Mensagens de validação em inglês** ("Length must be between 8 and 128."). Traduzidas em `app/schemas/mensagens.py`.
- [x] **2.9 Alertas com valor fora do padrão brasileiro** (`R$400.00`, agora `R$ 400,00`). Alertas já gravados mantêm o texto antigo.

Itens 2.10 a 2.15 encontrados ao percorrer o app no Chrome em 29/11/2026.

- [x] **2.10 Fuso horário.** A API devolvia instantes em UTC sem o offset, e o navegador mostrava 3h a mais. Pior: o "hoje" do servidor era o dia em UTC, então depois das 21h um lançamento sem data caía no dia seguinte, recorrências saíam um dia antes e, na última noite do mês, o mês padrão já era o próximo. Os instantes continuam guardados em UTC e saem com offset; as datas de calendário usam `America/Sao_Paulo` (`app.utils.hoje_local`).
- [x] **2.11 O mês escolhido ficava escondido.** O seletor só existia no dashboard, mas gastos, receitas e IA dependiam dele. Agora cada uma dessas telas tem o seu, sincronizados.
- [x] **2.12 Alertas sem mês.** O alerta de outubro parecia ser de novembro. A tela mostra "referente a outubro de 2026" (alertas antigos, sem o dado gravado, ficam como estavam).
- [x] **2.13 IA com base errada e conselho fora de lugar.** O percentual comprometido usava o salário do perfil enquanto o saldo usava as receitas do mês. Agora a base é a das receitas (o salário só entra sem receitas), também no chat. O prompt avisa que o usuário já usa o FinTrack, para a IA não sugerir outro app.
- [x] **2.14 Cartão sozinho na segunda linha** do dashboard em telas de 1920px (5+1). No máximo três por linha.
- [x] **2.15 Saudação do FinBot com recuo**, por causa da indentação do template num elemento com `pre-wrap`.

## Fase 3 — CI e qualidade

- [x] **3.1 CI contra PostgreSQL.** Hoje os testes só rodam em SQLite, e diferenças como `Decimal`, `extract(month)`, case de `LIKE` e constraints só apareceriam em produção. Correção: adicionar um job com `services: postgres:16` e `DATABASE_URL` apontando para ele. Pode ser preciso deixar o `conftest` aceitar a URL por variável de ambiente.
- [x] **3.2 Verificar migrations na CI.** Adicionar um passo `flask db upgrade && flask db check`, que falha se alguém alterar um model sem gerar a migration. Os testes usam `create_all()` e não pegam esse caso.
- [x] **3.3 Cobertura de 100%.** Faltam 24 linhas, principalmente em `models.py` (`__repr__`/`to_dict`), `health.py:23-24` (banco fora do ar), `repositories/gasto.py:66-71` (filtros da listagem) e `gasto_service.py:68-69,95`. Depois, adicionar `--cov-fail-under=100` na CI.
- [x] **3.4 Lint do frontend.** Não há checagem nenhuma do JS. Adicionar um ESLint mínimo, com a regra `no-restricted-properties` contra `innerHTML` para garantir pelo lint a regra de segurança do projeto.
- [x] **3.5 Smoke test do Docker na CI (opcional).** Fazer `docker compose build` e `up`, chamar `curl /api/v1/health/` e depois `down`. Isso teria pegado o item 1.1.

## Fase 4 — Deploy e operação

- [x] **4.1 HTTPS.** O próprio compose já avisa que o nginx só escuta na porta 80. Definir onde a aplicação vai rodar (VPS com certbot ou uma plataforma que já termine o TLS) e configurar a porta 443 com redirect. Só com HTTPS o `SESSION_COOKIE_SECURE` e o HSTS passam a fazer efeito.
- [x] **4.2 Backup do Postgres.** Fazer um `pg_dump` agendado do volume `postgres_data` e testar a restauração uma vez.
- [x] **4.3 Logs e erros.** Os logs hoje vão só para o stdout. Avaliar Sentry (o plano gratuito basta) ou pelo menos rotação de logs, e fazer o health check aparecer nos logs do nginx.
- [x] **4.4 Workers do Gunicorn.** O `--workers 4` está fixo e o `--timeout 120` existe por causa das chamadas à IA. Parametrizar por variável de ambiente e avaliar `gthread`, já que a chamada ao Groq bloqueia o worker por até 30s.

## Fase 5 — Documentação

- [x] **5.1 Tabela da API no README.** Hoje só aparecem auth, health e gastos. Faltam categorias (CRUD), dashboard (`/`, `/alertas`, `/alertas/<id>/lido`, `/alertas/limpar`), IA (`/analisar`, `/dica`, `/chat`, `/sugerir-limites`, `/aplicar-limites`) e perfil (GET e PUT). Incluir os códigos de erro (`codigo`) que o frontend trata.
- [x] **5.2 README de produção.** Documentar as variáveis obrigatórias, o `.env` de produção, o HTTPS e o backup, usando o que for decidido na Fase 4.
- [x] **5.3 Screenshots ou GIF** do app no README. É um projeto acadêmico de portfólio, então isso pesa.

## Fase 6 — Produto completo

Decisão de 29/11/2026: o "100%" inclui todas as funcionalidades abaixo. Cada uma tem backend com testes, tela no frontend e entrada no README.

- [x] **6.1 Lista de gastos completa.** Hoje só a página 1 (50 itens) é carregada, e o resto do mês fica invisível. Adicionar um botão "Carregar mais" e busca por texto na descrição (`?q=`, sem diferenciar maiúsculas e minúsculas).
- [x] **6.2 Receitas e saldo.** Novo model `Receita` com CRUD em `/api/v1/receitas`. O dashboard passa a mostrar receitas do mês e saldo (receitas − gastos), e a análise da IA leva o saldo em conta.
- [x] **6.3 Comparação com o mês anterior.** O dashboard devolve os totais do mês anterior e a variação percentual, e os cartões mostram "▲/▼ x% vs mês anterior".
- [x] **6.4 Lançamentos recorrentes.** Novo model `Recorrencia` (gasto ou receita, dia do mês, ativo). Os lançamentos do mês são criados sob demanda ao abrir o app, sem depender de um agendador, e cada um é gerado uma única vez. O dia 31 vira o último dia do mês quando necessário. Gastos e receitas gerados guardam `recorrencia_id`.
- [x] **6.5 Exportar CSV.** `GET /gastos/exportar` e `GET /receitas/exportar` no formato do Excel brasileiro (`;`, vírgula decimal, BOM UTF-8). Células que começam com `= + - @` são neutralizadas contra CSV injection.
- [x] **6.6 Página "Minha conta".** Editar o nome, trocar a senha (exige a senha atual, derruba as outras sessões e devolve tokens novos), exportar todos os dados em JSON (portabilidade, LGPD art. 18) e excluir a conta com confirmação de senha (apaga tudo em cascata).

Verificado em 29/11/2026 num Chromium headless (desktop 1440px e celular 390px): busca, "Carregar mais" (63 itens), exportação CSV, receitas (criar/editar), saldo e variação no dashboard, recorrências (criar receita no dia 31, pausar), conta (nome, senha errada sem deslogar, exclusão com senha) e menu "Mais" no celular.

## Fase 7 — Lacunas encontradas depois do merge

Levantadas em 29/11/2026 lendo o código das telas, depois que a `main` recebeu o PR #1.

- [x] **7.1 Não dava para editar categoria.** A API aceitava, mas a tela só criava e excluía: passado o onboarding, o limite mensal não mudava mais (apagar a categoria apaga os gastos). Agora há edição de nome, emoji, cor e limite, e baixar o limite gera na hora o alerta do mês atual. O alerta passou a guardar o limite em vigor (migration `7ccec461f23f`): sem isso, depois de aumentar o limite a categoria não avisava mais no mês.
- [x] **7.2 Não dava para editar recorrência.** Reajuste de aluguel exigia apagar e recriar. Agora edita descrição, valor, dia e categoria, valendo para os próximos lançamentos.
- [x] **7.3 Textos inválidos aceitos pela API.** Nome só de espaços (categoria e cadastro) era gravado vazio; ícone com mais de 10 caracteres daria erro 500 no PostgreSQL; cor vazia passava na edição.
- [x] **7.4 Campo de emoji cortava** emojis compostos (`maxlength="2"` conta unidades UTF-16).
- [x] **7.5 Lançamentos inalcançáveis.** O seletor de ano ia só do atual a três atrás, mas a API aceita de 2000 ao ano que vem.
- [x] **7.6 Pequenos:** erro sem corpo JSON não mostrava aviso ao salvar gasto ou categoria; a curva do gráfico diário descia abaixo dos valores reais; o aviso de exclusão de categoria não citava as recorrências.
- [x] **7.7 Teste da interface repetível.** O roteiro usado para verificar a fase virou `scripts/teste_navegador.py` (52 verificações; sai com erro se alguma falhar). Roda localmente; ainda não está na CI.

Verificado em 29/11/2026 num Chromium headless (desktop 1440px e celular 390px), do cadastro à exclusão da conta, passando por recuperação de senha, com a IA sem chave.

## Fase 8 — Frontend em Next.js

Decisão de 09/12/2026: trocar o frontend em Vanilla JS por Next.js + React + TypeScript, mantendo a API Flask. Plano detalhado, com tasks, testes e critérios de pronto: [`docs/superpowers/plans/2026-12-09-migracao-nextjs.md`](docs/superpowers/plans/2026-12-09-migracao-nextjs.md).

- [ ] **8.0 Preparação e provas** (congelar o legado, esqueleto `frontend/` atrás do nginx, prova da CSP).
- [ ] **8.1 Landing `/inicio` em Next**, com animações em GSAP depois da cena aprovada.
- [ ] **8.2 Fundação do app** (cliente HTTP, sessão, casca, TanStack Query, Playwright).
- [ ] **8.3 Telas do app**, com as 66 verificações do `teste_navegador.py` portadas.
- [ ] **8.4 Virada do nginx e remoção do legado** (Flask só API, CI, documentação).
- [ ] **8.5 Movimento no app com Motion** (opcional).

Pendentes de aprovação: D4 (landing com JavaScript) e D5 (animação de rolagem volta). Gate G1 (CSP estrita no Next) decide se os tokens saem do `localStorage`.

## Design novo (Claude Design)

- [x] **9.1 Landing e app no design "Organic"** (creme, terracota e sálvia; Caprasimo e Figtree). Landing refeita como página de vendas; a tela inicial virou "Visão geral" (três cartões, leitura do mês, limites, gastos por dia, últimos lançamentos), sem o gráfico por categoria; as demais telas receberam o tema. O plano Premium aparece como "Em breve". Os rascunhos do design (depoimentos, números, preço) não foram publicados.
  *Verificado em 09/12/2026* com `pytest` (cobertura de 100%), `scripts/teste_navegador.py` e capturas em 1280px, 800px, 390px e 360px.
- [x] **9.1b Cena 3D na abertura da landing** (23/12/2026): moedas em Blender que se dividem entre as categorias, com os números do `demo.json`. A prévia do painel desceu para a seção seguinte.
- [ ] **9.2 Refazer `docs/img/ia.png`**, que precisa de uma resposta real da IA.
- [ ] **9.3 Preencher o que falta na landing** quando existir de verdade: depoimentos, política de privacidade, termos de uso e preço do Premium.

## Riscos aceitos (não mexer sem motivo)

- **Tokens no `localStorage`.** Um XSS conseguiria lê-los, mas a CSP `script-src 'self'` e a ausência de `innerHTML` reduzem bastante esse risco. Migrar para cookie httpOnly exigiria CSRF e mudaria toda a autenticação. Só vale a pena se o app for para usuários reais.
- **`style-src 'unsafe-inline'`.** Continua necessário por causa de alguns `style=` nos templates. Remover depois que esses estilos forem para o CSS.
