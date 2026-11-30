# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

FinTrack: controle financeiro pessoal (Flask + SQLAlchemy + JWT) com análise por IA via Groq. Backend é uma API JSON em `/api/v1/`; o frontend é uma SPA em Vanilla JS servida pelo próprio Flask. Código, nomes e mensagens são em pt-BR — mantenha isso.

## Comandos

```bash
pip install -r requirements-dev.txt   # app + pytest + ruff (prod usa só requirements.txt)
flask db upgrade                  # cria/atualiza o schema (não existe create_all() na app)
python run.py                     # dev em http://localhost:5000

pytest                            # suíte inteira (~90s); cobertura precisa ficar em 100%
pytest tests/unit/test_categoria_service.py::TestListar::test_lista_categorias_padrao_do_usuario   # um teste
pytest -k "reset and not email"   # por nome
pytest --cov=app --cov-report=term-missing
TEST_DATABASE_URL=postgresql://user:senha@localhost:5432/fintrack_test pytest   # mesma suíte no Postgres

ruff check .                      # lint Python (config em pyproject.toml)
python scripts/teste_navegador.py # fluxos da interface num Chrome sem janela (local; fora da CI)
npm ci && npm run lint            # ESLint do frontend (eslint.config.js proíbe innerHTML/insertAdjacentHTML)

flask db migrate -m "descricao"   # depois de alterar app/models.py
docker compose -f docker-compose.dev.yml up   # dev com hot-reload
docker compose up -d              # prod: Postgres + Redis + nginx + Gunicorn (ver README, "Deploy em produção")
```

A CI (`.github/workflows/ci.yml`) roda: ruff; pytest no SQLite com `--cov-fail-under=100`; pytest no PostgreSQL 16 mais `flask db upgrade/check/downgrade base` (falha se um model mudou sem migration); ESLint; e um smoke test que sobe o `docker compose` de produção e testa a API pelo nginx.

## Arquitetura

Fluxo de uma requisição: **rota (`app/api/v1/`) → service (`app/services/`) → repository (`app/repositories/`) → model (`app/models.py`)**.

- **Rotas são finas.** Usam `@jwt_required()`, depois os decoradores de `app/api/deps.py`: `@validate_body(Schema())` e `@validate_query(Schema())` validam com Marshmallow e injetam o resultado como kwarg (`dados` ou `filtros`). `current_user_id()` dá o id do usuário autenticado. Não coloque `try/except ValidationError` nas rotas: o handler global em `app/__init__.py` converte o erro em 400.
- **Erros:** services levantam exceções de `app/exceptions.py` (`NotFoundError`, `ConflictError`, `ExternalServiceError`...), nunca respostas HTTP. Toda resposta de erro tem o formato `{"erro": ..., "codigo": "CODIGO"}`, inclusive as HTTPException do Werkzeug e as falhas de JWT (`_ERROS_HTTP` e callbacks em `create_app`).
- **Multi-tenant:** todo método de repository recebe `usuario_id` e filtra por ele (`BaseRepository.get_by_id_or_404(id, usuario_id)`). Qualquer query nova precisa manter esse isolamento, e há testes com `outro_usuario` / `auth_headers_outro` que verificam isso.
- **Schemas** herdam de `app/schemas/base.BaseSchema` (`unknown = EXCLUDE`). Isso impede mass assignment e tolera query params extras. Para mês/ano use `PeriodoSchema` (`app/schemas/common.py`), que preenche o período atual por padrão.
- **Magic numbers** (percentuais de alerta, limites de tokens da IA, anos mínimos) ficam em `app/constants.py`.
- **Revogação de sessão:** os tokens JWT carregam o claim `tv` = `usuarios.token_version`. O `user_lookup_loader` em `create_app` compara esse claim com o banco a cada requisição. Incrementar `token_version` (reset de senha, desativação) derruba na hora todos os tokens, inclusive o refresh.
- **Datas e horas:** instantes (`criado_em`, expirações) são guardados em UTC naive (`utcnow`) e saem da API com offset (`iso_utc`). Datas de calendário ("hoje", mês atual, recorrências) usam `hoje_local()`, no fuso `FUSO_DO_NEGOCIO`. Nunca use `date.today()` nem `utcnow().date()`, inclusive nos testes; para fixar o relógio, faça monkeypatch de `app.utils._relogio`.
- **Alertas** são gerados em `GastoService.verificar_limite_da_categoria` (80% → `aviso`, 100% → `critico`), depois do commit de um gasto ou de uma mudança de limite. No máximo um por (categoria, mês, nível, limite).
- **IA:** `IAService` chama a API do Groq direto com `requests.post` (não há SDK). Os prompts ficam em `app/prompts/*.txt`, carregados por `_load_prompt`. Sem `GROQ_API_KEY`, `_chamar_groq` não chama a API e devolve um texto de aviso (status 200), em vez de dar erro. Os endpoints de IA têm `@limiter.limit` próprio, mais apertado.
- **E-mail de reset:** com `MAIL_USERNAME` vazio, o link de reset é impresso no console em vez de ser enviado.
- **Config** (`config.py`) é escolhida por `FLASK_ENV`. Em produção, `SECRET_KEY`, `JWT_SECRET_KEY` e `DATABASE_URL` são obrigatórias, e a app não sobe sem elas. `TRUSTED_PROXY_COUNT` liga o `ProxyFix`: deixe 0 sem proxy real, senão o cliente consegue forjar o IP do rate limit.

### Frontend (`app/static/`, `app/templates/`)

- Módulos ES nativos, sem build nem bundler. `static/js/app.js` só faz a ligação: registra ações e conecta os módulos. `core/` tem infraestrutura (`api.js` = cliente HTTP + tokens no localStorage + refresh, com `ApiError`/`RedeError`; `ui.js`, `dom.js`, `periodo.js`). `features/` tem uma tela por arquivo.
- **Mês/ano:** tela que depende do período inclui `seletor_de_periodo("<pagina>")` (`partials/_periodo.html`); `core/periodo.js` mantém todos os seletores iguais e avisa quem se inscreveu em `aoMudarPeriodo`.
- **CSP `script-src 'self'`:** proibido `onclick`, `<script>` inline e scripts de CDN. Botões usam `data-action="nome"` (e `data-action-enter`), e o nome precisa ser registrado em `registrarAcoes({...})` no `app.js` (roteador por delegação em `core/actions.js`). Bibliotecas de terceiros vão para `static/js/vendor/`.
- **Fim de sessão recarrega a página** (`voltarAoLogin` em `core/ui.js`): é o que zera chat, modais, filtros e campos de senha. Não troque por só esconder a tela.
- **Nunca use `innerHTML`** com dados. Monte os nós com `textContent` (helpers em `core/dom.js`).
- `index.html` é composto por `templates/partials/` (as páginas ficam em `partials/pages/`). O CSS é dividido em `static/css/` a partir de `tokens.css`.
- O catch-all do SPA (`views.py`, `SPAPathConverter`) exclui `/api/`, então endpoint inexistente devolve 404/405 em JSON, não HTML.

## Testes

- `tests/conftest.py`: `app` com escopo de sessão (SQLite em memória, rate limit desligado, `GROQ_API_KEY=""`). `db` recria o schema a cada teste via `create_all()`. Fixtures prontas: `usuario` (já com 3 categorias e limites 800/400/300), `outro_usuario`, `auth_headers`, `auth_headers_outro`, `categoria_alimentacao`, `gasto_fixture`, `gastos_do_mes`.
- `tests/unit/` testa services sem HTTP; `tests/integration/` testa os endpoints pelo `client`.
- O Groq é sempre mockado com `patch("app.services.ia_service.requests.post")`. Testes nunca fazem rede nem enviam e-mail.
- Como os testes usam `create_all()` e a app usa migrations, mudar um model passa nos testes mesmo sem migration. Gere a migration (`flask db migrate`) e revise o arquivo em `migrations/versions/`.
