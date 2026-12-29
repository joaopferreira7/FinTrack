# FinTrack v2

> Controle financeiro pessoal com análise por IA — construído com Flask, SQLAlchemy e JWT.

[![CI](https://github.com/joaopferreira7/FinTrack/actions/workflows/ci.yml/badge.svg)](https://github.com/joaopferreira7/FinTrack/actions)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Sobre o projeto

O FinTrack é uma aplicação web de controle financeiro pessoal que permite registrar gastos por categoria, acompanhar limites mensais, receber alertas automáticos e obter análises e recomendações geradas por Inteligência Artificial (Groq).

### Funcionalidades

- **Autenticação segura** com JWT (access token + refresh token)
- **Multi-usuário** — cada usuário acessa apenas seus próprios dados
- **Visão geral** com receitas, gastos e saldo do mês, uma leitura em texto dos números, uso dos limites por categoria, gráfico de gastos por dia e últimos lançamentos. A variação (▲/▼ %) compara períodos de mesmo tamanho: no mês em andamento, vai só até o dia de hoje do mês anterior
- **Receitas** (salário, freela, vendas) para saber quanto sobrou ou faltou no mês
- **Lançamentos recorrentes** — aluguel, assinaturas e salário são lançados sozinhos todo mês (o dia 31 vira o último dia de meses mais curtos); dá para editar, pausar e remover
- **Categorias personalizáveis** — criar, editar (nome, emoji, cor e limite mensal) e excluir
- **Busca e paginação** nas listas de gastos e receitas
- **Exportação em CSV** no formato do Excel brasileiro (`;`, vírgula decimal), protegida contra CSV injection
- **Minha conta** — editar nome, trocar senha (derruba as outras sessões), exportar todos os dados em JSON e excluir a conta (LGPD, art. 18)
- **Alertas automáticos** quando 80% ou 100% do limite mensal é atingido, ao lançar um gasto ou ao baixar o limite
- **Onboarding inteligente** — IA sugere limites personalizados com base no salário e objetivo financeiro
- **Chat com IA** (FinBot) para tirar dúvidas e receber dicas financeiras
- **Análise mensal por IA** com avaliação, pontos críticos e sugestões de economia
- **Rate limiting** nos endpoints de IA para controle de custos
- **API versionada** (`/api/v1/`) com respostas padronizadas

### Telas

<sub>Dados fictícios de uma conta de demonstração.</sub>

**Visão geral** — receitas, gastos e o que sobrou, uma leitura do mês em texto, limites por categoria, gastos por dia e os últimos lançamentos. O botão para registrar um gasto fica sempre à mão.

![Visão geral do FinTrack](docs/img/dashboard.png)

**FinBot (IA)** — avaliação do mês considerando renda, receitas, saldo e limites estourados.

![Análise do mês gerada pela IA](docs/img/ia.png)

| Gastos | Recorrentes |
|:---:|:---:|
| ![Lista de gastos com busca e exportação CSV](docs/img/gastos.png) | ![Cadastro e lista de recorrências](docs/img/recorrentes.png) |

| Celular | Menu "Mais" |
|:---:|:---:|
| <img src="docs/img/mobile-dashboard.png" alt="Visão geral no celular" width="300"> | <img src="docs/img/mobile-menu.png" alt="Menu Mais no celular" width="300"> |

### Página de apresentação (`/inicio`)

Página de vendas antes do login. Na cena principal, o nome aparece gigante com a tela real do app na frente; ao rolar, a tela desce e três peças dela (Roupas, Alimentação e Sobrou) se soltam e pousam na resposta do FinBot, cada uma ao lado da frase que a explica. Depois vêm o problema (as moedas do mês se dividem conforme a rolagem), benefícios, quem fez e um exemplo da API, planos (o Premium aparece como "Em breve", sem venda), objeções, perguntas frequentes e o convite para criar a conta. O menu do topo leva a "Como funciona", "Planos" e "Dúvidas". O app continua em `/`.

- Os números vêm de um mês de demonstração: `scripts/seed_demo.py` é a fonte única e grava `app/static/landing/demo.json` (`python scripts/seed_demo.py`; com `--db sqlite:///demo.db` também popula um banco novo, login `demo@fintrack.dev`). Um teste garante que o JSON versionado acompanha o script. As capturas de `docs/img` saem desse mesmo banco (que também traz as recorrências), com o relógio do servidor e do navegador fixado em 28/11/2026 para o painel abrir em novembro, o mês com dados.
- O texto do alerta exibido na página é o que o `GastoService` gera.
- O texto do FinBot é uma resposta real da IA (Groq) para esse mesmo mês, guardada em `app/landing.py`. A página não chama a IA.
- A tela do app e as peças são capturas da conta de demonstração, feitas por `python scripts/telas_landing.py`. Os recortes têm as mesmas medidas no script e no `landing.css`: se o painel mudar, ajuste os dois.
- As moedas são uma cena 3D feita no Blender: a pilha do mês se divide entre as categorias (cada moeda vale cerca de R$ 100, contada do `demo.json`). Os quadros ficam numa folha AVIF que o CSS percorre com a rolagem; quem pede menos movimento recebe a imagem parada. Se o seed mudar, refaça a cena (precisa do Blender 5.3 e do Pillow, que não são dependências do app):

  ```bash
  blender -b --factory-startup --python scripts/cena_moedas.py -- quadros/
  python scripts/montar_moedas.py quadros/
  ```

- A imagem de compartilhamento (`app/static/landing/og.png`, 1200×630) é uma captura do topo da página; refaça quando ele mudar.
- O movimento usa animações do CSS ligadas à rolagem (`animation-timeline`). No celular as peças se encaixam sem atravessar a página. Navegador sem esse recurso, ou quem pede menos movimento, vê a mesma página parada e completa.
- A página não usa JavaScript: é HTML e CSS, dentro da CSP do app.

---

## Arquitetura

```
fintrack/
├── app/
│   ├── __init__.py          # Application Factory
│   ├── extensions.py        # Instâncias Flask (db, jwt, limiter...)
│   ├── models.py            # ORM: Usuario, Categoria, Gasto, Receita, Recorrencia, Alerta, Perfil
│   ├── constants.py         # Magic numbers centralizados
│   ├── exceptions.py        # Hierarquia de exceções de domínio
│   ├── schemas/             # Validação de entrada + serialização (Marshmallow)
│   ├── repositories/        # Abstração de acesso ao banco (Repository Pattern)
│   ├── services/            # Lógica de negócio isolada (Service Layer)
│   ├── api/v1/              # Rotas HTTP finas — deserializar → service → serializar
│   ├── utils.py              # Utilitários pequenos e compartilhados
│   ├── prompts/             # Prompts de IA em arquivos .txt separados do código
│   └── static/js/vendor/    # Chart.js servido local — nenhum script de CDN
├── migrations/               # Flask-Migrate / Alembic — schema versionado
├── nginx/nginx.conf          # Proxy reverso usado no docker-compose.yml
├── tests/
│   ├── conftest.py          # Fixtures compartilhadas
│   ├── unit/                # Testes de serviços sem HTTP
│   └── integration/         # Testes de endpoints completos
├── .github/workflows/ci.yml # Lint + testes em todo push/PR
├── config.py                # Dev / Testing / Production configs
├── run.py                   # Entry point
├── pyproject.toml           # Configuração do ruff (lint)
├── Dockerfile               # Multi-stage build com Gunicorn
├── docker-compose.yml       # Produção: PostgreSQL + Redis + Nginx
└── docker-compose.dev.yml   # Desenvolvimento: SQLite + hot-reload
```

### Padrões aplicados

| Padrão | Onde |
|--------|------|
| Application Factory | `app/__init__.py` |
| Service Layer | `app/services/` |
| Repository Pattern | `app/repositories/` |
| DTO / Schema | `app/schemas/` |
| Domain Exceptions | `app/exceptions.py` |
| Multi-environment Config | `config.py` |

---

## Rodando localmente

### Pré-requisitos
- Python 3.12+
- pip

### 1. Clone e configure

```bash
git clone https://github.com/joaopferreira7/FinTrack.git
cd FinTrack

# Copie e preencha as variáveis de ambiente
cp .env.example .env
# Edite .env com sua GROQ_API_KEY (opcional para funcionalidades de IA)
```

### 2. Instale as dependências

```bash
python -m venv .venv
source .venv/bin/activate   # Linux/Mac
# ou
.venv\Scripts\activate       # Windows

pip install -r requirements-dev.txt   # app + testes + lint
```

### 3. Aplique as migrations

O schema do banco é criado exclusivamente via Flask-Migrate — não existe
`create_all()` automático.

```bash
flask db upgrade
```

> Já tinha o banco de uma versão anterior? Rode `flask db upgrade` de novo: a
> migration `e02acec04f16` acrescenta `usuarios.token_version`. Os tokens em
> circulação não têm o claim correspondente e serão recusados — todo mundo
> logado precisa entrar uma vez a mais, e só.

### 4. Inicie o servidor

```bash
python run.py
```

Acesse `http://localhost:5000` — crie uma conta e comece a usar.

### Com Docker

```bash
# Desenvolvimento com hot-reload (SQLite)
docker compose -f docker-compose.dev.yml up
```

Para produção (PostgreSQL + Redis + Nginx + HTTPS), veja [Deploy em produção](#-deploy-em-produção).

---

## Deploy em produção

A stack do `docker-compose.yml` sobe cinco serviços: **PostgreSQL 16**, **Redis**
(rate limit), a **app** (Gunicorn), o **nginx** (proxy reverso) e um serviço de
**backup** diário. O overlay `docker-compose.https.yml` acrescenta o **certbot**
(Let's Encrypt) e liga a porta 443.

### Requisitos

- Um servidor Linux com Docker e Docker Compose v2 (`docker compose version`)
- Para HTTPS: um domínio com registro DNS `A` apontando para o servidor, e as
  portas 80 e 443 liberadas no firewall

### 1. `.env` de produção

```bash
git clone https://github.com/joaopferreira7/FinTrack.git && cd FinTrack
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"   # rode duas vezes: SECRET_KEY e JWT_SECRET_KEY
```

| Variável | | Para quê |
|----------|---|----------|
| `DB_PASSWORD` | **obrigatória** | Senha do PostgreSQL (o compose monta a `DATABASE_URL` com ela) |
| `SECRET_KEY`, `JWT_SECRET_KEY` | **obrigatórias** | Chaves aleatórias e diferentes entre si. A app não sobe sem elas |
| `DOMAIN`, `LETSENCRYPT_EMAIL` | obrigatórias com HTTPS | Domínio público e e-mail de avisos do Let's Encrypt |
| `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER` | recomendadas | SMTP da recuperação de senha. Sem elas, nenhum e-mail sai (a app avisa no log ao subir) |
| `FRONTEND_URL`, `CORS_ORIGINS` | só sem HTTPS | URL pública usada nos links do e-mail. Com o overlay HTTPS viram `https://$DOMAIN` sozinhas |
| `GROQ_API_KEY` | opcional | Liga a análise, o chat e as sugestões da IA |
| `GROQ_MODEL` | opcional | Modelo do Groq. Se a IA passar a responder "modelo indisponível", o Groq descontinuou o modelo: troque aqui |
| `SENTRY_DSN` | opcional | Envia exceções para o Sentry (sem dados pessoais) |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | opcional | Capacidade: requisições simultâneas = workers × threads |
| `BACKUP_KEEP_DAYS`, `BACKUP_INTERVAL_SECONDS` | opcional | Quantos dias de backup manter e o intervalo entre eles |

O compose força `FLASK_ENV=production`, `REDIS_URL` e `TRUSTED_PROXY_COUNT=1`
(o nginx), então os valores desses campos no `.env` são ignorados em produção.

### 2. Primeiro deploy (HTTP)

```bash
docker compose up -d --build
docker compose ps                          # todos "healthy"/"running"
curl http://localhost/api/v1/health/       # {"banco": "ok", "status": "ok"}
```

As migrations rodam sozinhas a cada início do container da app
(`flask db upgrade` no `CMD` do Dockerfile), então não há passo manual de schema.

### 3. HTTPS com Let's Encrypt

Com `DOMAIN` e `LETSENCRYPT_EMAIL` no `.env` e o DNS já apontando para o servidor:

```bash
./scripts/https-init.sh            # emite o certificado e sobe a stack com HTTPS
```

- `--staging` usa a CA de teste do Let's Encrypt (sem limite de emissões): bom para o primeiro ensaio.
- `--self-signed` para no certificado provisório: serve para testar o HTTPS localmente.

Depois disso, suba sempre com os dois arquivos:

```bash
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d
```

A porta 80 passa a redirecionar para 443, o HSTS e o `SESSION_COOKIE_SECURE`
entram em vigor, e o certbot tenta renovar o certificado a cada 12h (o nginx
recarrega a cada 6h para pegar o novo).

### 4. Atualizar para uma versão nova

```bash
git pull
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --build
```

Antes de uma atualização que traga migration nova, faça um backup manual (próximo passo).

### 5. Backup e restauração

O serviço `backup` grava um `pg_dump` por dia em `./backups/` e apaga os mais
antigos que `BACKUP_KEEP_DAYS`. A pasta fica fora do volume do banco de propósito,
mas **continua no mesmo disco**: copie-a para fora do servidor (outro host,
bucket, `rsync` agendado).

```bash
ls backups/                                       # fintrack_20261129T030000Z.dump ...

# Backup manual agora (prefixo manual_: a limpeza automática não apaga)
docker compose exec backup sh -c 'pg_dump --format=custom --no-owner --file=/backups/manual_$(date -u +%Y%m%dT%H%M%SZ).dump'

./scripts/restore.sh backups/<arquivo>.dump       # pede confirmação (digite SIM), para a app e restaura
```

O primeiro dump de uma instalação nova sai vazio: o serviço de backup começa
assim que o banco fica pronto, antes de a app rodar as migrations. Os seguintes
já têm o schema e os dados.

### 6. Logs e monitoramento

```bash
docker compose logs -f app        # Gunicorn + app (inclui avisos de configuração ao subir)
docker compose logs -f nginx      # acessos (cada requisição que passou pelo proxy)
docker compose logs backup        # resultado de cada backup
```

`GET /api/v1/health/` responde 200 com o banco no ar e 503 se não, e é o que o
`HEALTHCHECK` do container consulta. Com `SENTRY_DSN`, as exceções não tratadas
vão para o Sentry.

---

## Testes

```bash
# Rodar todos os testes
pytest

# Com relatório de cobertura
pytest --cov=app --cov-report=html

# Apenas testes unitários
pytest tests/unit/ -v

# Apenas testes de integração
pytest tests/integration/ -v
```

**Cobertura atual:** 100% (565 testes passando) — a CI exige 100%.

### Fluxos no navegador

```bash
pip install -r requirements-dev.txt
python scripts/teste_navegador.py                 # resultado no terminal
python scripts/teste_navegador.py --fotos saida/  # também grava capturas
```

Percorre a interface num Chrome sem janela, do cadastro à exclusão da conta (incluindo recuperação de senha e o layout de celular). Sobe o próprio servidor com um banco descartável e sem chave de IA, SMTP ou Sentry. Precisa de um Chrome ou Chromium (`npx playwright install chromium`, o do sistema ou a variável `CHROME_PATH`). Roda só localmente: a CI não o executa.

As chamadas à API do Groq são sempre mockadas — a suíte nunca faz requisição
de rede nem envia e-mail de verdade, e `GROQ_API_KEY` é forçada a vazio na
config de teste para que a chave do `.env` local não vaze para os testes.

---

## Qualidade de código

```bash
ruff check .               # lint Python (ruff vem no requirements-dev.txt)
npm ci && npm run lint     # ESLint do frontend (proíbe innerHTML/insertAdjacentHTML)
```

A CI (`.github/workflows/ci.yml`) roda em todo push/PR:

- `ruff check` e ESLint;
- a suíte no SQLite com `--cov-fail-under=100`;
- a suíte no **PostgreSQL 16**, mais `flask db upgrade`, `flask db check` (falha se
  um model mudou sem migration) e `flask db downgrade base`;
- um smoke test que sobe o `docker compose` de produção e testa a API pelo nginx.

---

## API

Base URL: `http://localhost:5000/api/v1`

### Autenticação

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `POST` | `/auth/registro` | Criar conta |
| `POST` | `/auth/login` | Login |
| `POST` | `/auth/refresh` | Renovar token |
| `GET`  | `/auth/me` | Dados do usuário |
| `POST` | `/auth/esqueci-senha` | Solicitar link de recuperação |
| `POST` | `/auth/redefinir-senha` | Redefinir senha com o token do e-mail |

### Operação

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/health/` | Estado da app e do banco — pública e isenta de rate limit |

Todas as rotas abaixo exigem header: `Authorization: Bearer <token>`

Listagens paginadas devolvem `{ "data": [...], "meta": { "page", "per_page", "total", "pages" } }`.
Filtros de período: `mes` e `ano` (padrão: mês atual onde indicado).

### Gastos

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/gastos/?mes=&ano=&categoria_id=&q=&page=&per_page=` | Listar (paginado; `q` busca na descrição, sem diferenciar maiúsculas) |
| `GET`  | `/gastos/exportar?mes=&ano=&categoria_id=&q=` | CSV com os mesmos filtros |
| `GET`  | `/gastos/{id}` | Obter |
| `POST` | `/gastos/` | Criar (`descricao`, `valor`, `data?`, `categoria_id`) |
| `PUT`  | `/gastos/{id}` | Atualizar (parcial) |
| `DELETE` | `/gastos/{id}` | Remover |

### Receitas

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/receitas/?mes=&ano=&q=&page=&per_page=` | Listar (paginado) |
| `GET`  | `/receitas/exportar?mes=&ano=&q=` | CSV com os mesmos filtros |
| `GET`  | `/receitas/{id}` | Obter |
| `POST` | `/receitas/` | Criar (`descricao`, `valor`, `data?`) |
| `PUT`  | `/receitas/{id}` | Atualizar (parcial) |
| `DELETE` | `/receitas/{id}` | Remover |

### Recorrências

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/recorrencias/` | Listar |
| `POST` | `/recorrencias/` | Criar (`tipo`: `gasto`\|`receita`, `descricao`, `valor`, `dia` 1–31, `categoria_id` se gasto, `inicio?`, `ativo?`) |
| `PUT`  | `/recorrencias/{id}` | Atualizar (`ativo: false` pausa) |
| `DELETE` | `/recorrencias/{id}` | Remover (os lançamentos já feitos continuam) |

Não há agendador: os lançamentos pendentes são criados ao abrir o painel ou listar gastos/receitas, uma única vez por mês.

### Categorias

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/categorias/` | Listar |
| `GET`  | `/categorias/{id}` | Obter |
| `POST` | `/categorias/` | Criar (`nome`, `icone?`, `cor?`, `limite_mensal?`) |
| `PUT`  | `/categorias/{id}` | Atualizar (mudar o limite reavalia o alerta do mês atual) |
| `DELETE` | `/categorias/{id}` | Remover (apaga os gastos e as recorrências dela) |

### Dashboard e alertas

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/dashboard/?mes=&ano=` | Totais, receitas, saldo, mês anterior, `variacao_pct`, `comparacao_ate_dia`, por categoria e por dia |
| `GET`  | `/dashboard/alertas` | Alertas recentes |
| `PATCH` | `/dashboard/alertas/{id}/lido` | Marcar como lido |
| `DELETE` | `/dashboard/alertas/limpar` | Remover os lidos |

### IA (rate limit próprio)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `POST` | `/ia/analisar` | Análise do mês (`mes`, `ano`), considerando receitas e saldo |
| `GET`  | `/ia/dica` | Dica do dia |
| `POST` | `/ia/chat` | Chat com o FinBot (`mensagem`, `historico`, `mes`, `ano`) |
| `POST` | `/ia/sugerir-limites` | Sugere limites por categoria (onboarding) |
| `POST` | `/ia/aplicar-limites` | Aplica os limites e salva o perfil |

### Perfil e conta

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/perfil/` | Perfil financeiro (salário, objetivo, situação, onboarding) |
| `PUT`  | `/perfil/` | Atualizar perfil |
| `PUT`  | `/conta/` | Alterar o nome |
| `POST` | `/conta/senha` | Trocar senha (`senha_atual`, `nova_senha`); devolve tokens novos e derruba as outras sessões |
| `GET`  | `/conta/exportar` | Todos os dados do usuário em JSON (portabilidade) |
| `DELETE` | `/conta/` | Excluir a conta e tudo dela (`senha`) |

### Erros

Toda resposta de erro tem o formato `{ "erro": ..., "codigo": "CODIGO" }`. `erro` é texto, ou `{ campo: [mensagens] }` em falhas de validação.

| Código | HTTP | Quando |
|--------|------|--------|
| `VALIDATION_ERROR` | 400 | Corpo ou query inválidos |
| `INVALID_JSON` | 400 | Corpo não é JSON válido |
| `SENHA_INCORRETA` / `SENHA_IGUAL` | 400 | Troca de senha ou exclusão de conta |
| `AUTH_REQUIRED` | 401 | Sem token |
| `INVALID_TOKEN` | 422 | Token malformado ou com assinatura inválida |
| `TOKEN_EXPIRED` | 401 | Access token vencido — o frontend chama `/auth/refresh` e repete |
| `SESSION_REVOKED` | 401 | Senha trocada ou conta desativada: todas as sessões caíram |
| `AUTH_ERROR` | 401 | Login com credenciais erradas |
| `NOT_FOUND` | 404 | Recurso inexistente ou de outro usuário |
| `CONFLICT` | 409 | E-mail ou nome de categoria já usado |
| `PAYLOAD_TOO_LARGE` | 413 | Corpo grande demais |
| `RATE_LIMIT` | 429 | Muitas requisições |
| `EXTERNAL_SERVICE_ERROR` | 502 | Falha na API do Groq |

### Exemplo de requisição

```bash
# Login
curl -X POST http://localhost:5000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "joao@email.com", "senha": "Senha123"}'

# Criar gasto (com token)
curl -X POST http://localhost:5000/api/v1/gastos/ \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"descricao": "Almoço", "valor": 25.90, "data": "2026-06-10", "categoria_id": 1}'
```

---

## Segurança

- Senhas armazenadas com `bcrypt` (salt individual por senha)
- JWT com access token (30 min) + refresh token (30 dias)
- **Revogação de sessão** — cada token carrega a "geração" das credenciais do
  usuário (`usuarios.token_version`), conferida no banco a cada requisição.
  Desativar a conta, redefinir ou trocar a senha derruba **na hora** todos os tokens
  já emitidos, inclusive o refresh de 30 dias
- **Login em tempo constante** — o `bcrypt` roda mesmo para e-mail
  inexistente, contra um hash descartável. Sem isso, a diferença de tempo de
  resposta revelava quais contas existem, apesar da mensagem genérica
- Recuperação de senha: token de 256 bits, gravado só como SHA-256, uso
  único, validade de 1h, e resposta idêntica exista o e-mail ou não
- Rate limiting nos endpoints sensíveis (IA: 5-20 req/min por IP; login: 10/min; reset de senha: 3/h)
- Atrás de proxy, defina `TRUSTED_PROXY_COUNT` — sem isso o rate limiting
  conta o IP do nginx e vira um limite único para todos os usuários
- `MAX_CONTENT_LENGTH` de 1 MB — corpo maior vira 413 antes de ser lido na
  memória, mesmo sem o nginx na frente
- CSP com `script-src 'self'` (sem CDN e sem inline): o Chart.js é servido
  pelo próprio app, em `static/js/vendor/`, e o frontend não tem nenhum
  `onclick` nem `<script>` embutido. HSTS só sobre HTTPS
- Nenhum `innerHTML` no frontend — listas são montadas por nó, com
  `textContent`, então dado do usuário nunca vira markup
- Isolamento multi-tenant — queries sempre filtradas por `usuario_id`
- `debug=False` em produção — controlado via `FLASK_ENV`. A imagem Docker final
  já nasce com `FLASK_ENV=production`, e um valor desconhecido impede a subida
- Em produção a app não sobe sem as variáveis obrigatórias, nem com `SECRET_KEY`
  ou `JWT_SECRET_KEY` curtas ou copiadas do `.env.example`
- O servidor de desenvolvimento ouve só em `127.0.0.1` (defina `FLASK_HOST` para abrir)
- O token de redefinição de senha não vai para os logs do nginx nem do Gunicorn,
  e a página que o recebe não envia `Referer`

Limitações conhecidas: o cadastro informa quando um e-mail já está em uso; os
tokens ficam no `localStorage` (a CSP é a proteção contra roubo por script); sair
da conta apaga os tokens do navegador, mas não os invalida no servidor.

---

## Stack técnica

| Camada | Tecnologia |
|--------|-----------|
| Framework | Flask 3.0 |
| ORM | SQLAlchemy 2.0 + Flask-Migrate |
| Autenticação | Flask-JWT-Extended |
| Validação | Marshmallow 3 |
| Banco (dev) | SQLite |
| Banco (prod) | PostgreSQL 16 |
| Cache / Rate Limit | Redis + Flask-Limiter |
| IA | Groq API (modelo em `GROQ_MODEL`, padrão `openai/gpt-oss-120b`) |
| Servidor | Gunicorn |
| Frontend | Vanilla JS (SPA) + Chart.js (servido local) |
| CI/CD | GitHub Actions |
| Container | Docker + Docker Compose |

---

## Time

Desenvolvido como projeto acadêmico no curso de Ciência da Computação — UNISAGRADO.

---

## Licença

MIT © 2026
