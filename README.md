# 💰 FinTrack v2

> Controle financeiro pessoal com análise por IA — construído com Flask, SQLAlchemy e JWT.

[![CI](https://github.com/seu-usuario/fintrack/actions/workflows/ci.yml/badge.svg)](https://github.com/seu-usuario/fintrack/actions)
[![Coverage](https://codecov.io/gh/seu-usuario/fintrack/branch/main/graph/badge.svg)](https://codecov.io/gh/seu-usuario/fintrack)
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
│   └── prompts/             # Prompts de IA em arquivos .txt separados do código
├── tests/
│   ├── conftest.py          # Fixtures compartilhadas
│   ├── unit/                # Testes de serviços sem HTTP
│   └── integration/         # Testes de endpoints completos
├── config.py                # Dev / Testing / Production configs
├── run.py                   # Entry point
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
git clone https://github.com/seu-usuario/fintrack.git
cd fintrack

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

pip install -r requirements.txt
```

### 3. Inicie o servidor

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

**Cobertura atual:** ~75% das linhas críticas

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
- Rate limiting nos endpoints sensíveis (IA: 5-20 req/min por IP)
- Headers de segurança em todas as respostas (`X-Frame-Options`, `CSP`, etc.)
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
| Frontend | Vanilla JS (SPA) + Chart.js |
| CI/CD | GitHub Actions |
| Container | Docker + Docker Compose |

---

## 👥 Time

Desenvolvido como projeto acadêmico no curso de Ciência da Computação — UNISAGRADO.

---

## 📄 Licença

MIT © 2026
