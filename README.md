# 💰 FinTrack v2

> Controle financeiro pessoal com análise por IA — construído com Flask, SQLAlchemy e JWT.

[![CI](https://github.com/joaopferreira7/FinTrack/actions/workflows/ci.yml/badge.svg)](https://github.com/joaopferreira7/FinTrack/actions)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📋 Sobre o Projeto

O FinTrack é uma aplicação web de controle financeiro pessoal que permite registrar gastos por categoria, acompanhar limites mensais, receber alertas automáticos e obter análises e recomendações geradas por Inteligência Artificial (Groq / LLaMA 3.3).

### ✨ Funcionalidades

- **Autenticação segura** com JWT (access token + refresh token)
- **Multi-usuário** — cada usuário acessa apenas seus próprios dados
- **Dashboard financeiro** com gráficos de evolução diária e distribuição por categoria
- **Alertas automáticos** quando 80% ou 100% do limite mensal é atingido
- **Onboarding inteligente** — IA sugere limites personalizados com base no salário e objetivo financeiro
- **Chat com IA** (FinBot) para tirar dúvidas e receber dicas financeiras
- **Análise mensal por IA** com avaliação, pontos críticos e sugestões de economia
- **Rate limiting** nos endpoints de IA para controle de custos
- **API versionada** (`/api/v1/`) com respostas padronizadas

---

## 🏗 Arquitetura

```
fintrack/
├── app/
│   ├── __init__.py          # Application Factory
│   ├── extensions.py        # Instâncias Flask (db, jwt, limiter...)
│   ├── models.py            # ORM: Usuario, Categoria, Gasto, Alerta, Perfil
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

## 🚀 Rodando Localmente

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

### Com Docker (recomendado)

```bash
# Desenvolvimento com hot-reload
docker-compose -f docker-compose.dev.yml up

# Produção completa (PostgreSQL + Redis + Nginx)
cp .env.example .env   # preencha DB_PASSWORD, SECRET_KEY, JWT_SECRET_KEY
docker-compose up -d
```

---

## 🧪 Testes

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

**Cobertura atual:** 98% (283 testes passando).

As chamadas à API do Groq são sempre mockadas — a suíte nunca faz requisição
de rede nem envia e-mail de verdade, e `GROQ_API_KEY` é forçada a vazio na
config de teste para que a chave do `.env` local não vaze para os testes.

---

## 🧹 Qualidade de código

```bash
ruff check .          # lint (ruff vem no requirements-dev.txt)
```

Configuração em `pyproject.toml`. O CI (`.github/workflows/ci.yml`) roda `ruff check`
e a suíte de testes em todo push/PR.

---

## 🔌 API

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

### Gastos

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET`  | `/gastos/?mes=6&ano=2026&page=1` | Listar (paginado) |
| `POST` | `/gastos/` | Criar gasto |
| `PUT`  | `/gastos/{id}` | Atualizar |
| `DELETE` | `/gastos/{id}` | Remover |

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

## 🔒 Segurança

- Senhas armazenadas com `bcrypt` (salt individual por senha)
- JWT com access token (30 min) + refresh token (30 dias)
- **Revogação de sessão** — cada token carrega a "geração" das credenciais do
  usuário (`usuarios.token_version`), conferida no banco a cada requisição.
  Desativar a conta ou redefinir a senha derruba **na hora** todos os tokens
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
- `debug=False` em produção — controlado via `FLASK_ENV`
- Sem secrets hardcoded — app não sobe sem variáveis obrigatórias em produção

---

## 🛠 Stack Técnica

| Camada | Tecnologia |
|--------|-----------|
| Framework | Flask 3.0 |
| ORM | SQLAlchemy 2.0 + Flask-Migrate |
| Autenticação | Flask-JWT-Extended |
| Validação | Marshmallow 3 |
| Banco (dev) | SQLite |
| Banco (prod) | PostgreSQL 16 |
| Cache / Rate Limit | Redis + Flask-Limiter |
| IA | Groq API (LLaMA 3.3 70B) |
| Servidor | Gunicorn |
| Frontend | Vanilla JS (SPA) + Chart.js (servido local) |
| CI/CD | GitHub Actions |
| Container | Docker + Docker Compose |

---

## 👥 Time

Desenvolvido como projeto acadêmico no curso de Ciência da Computação — UNISAGRADO.

---

## 📄 Licença

MIT © 2026
