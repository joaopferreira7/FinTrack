# Migração do frontend para Next.js — Plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o frontend em Vanilla JS servido pelo Flask por um app Next.js + React + TypeScript, mantendo a API Flask intacta, para dar base a animações de qualidade (GSAP na landing, Motion no app).

**Architecture:** Flask vira só API (`/api/`). Um container Next.js (`frontend/`, `output: 'standalone'`) serve landing e app. O nginx roteia por caminho (`/api/` → Flask, o resto → Next), então tudo segue na mesma origem. A migração é por estrangulamento: `/inicio` primeiro, depois as telas do app, e só no fim o código legado é apagado. Cada fase termina com o sistema funcionando.

**Tech Stack:** Next.js 16 (App Router), React 19, TypeScript, CSS existente (`tokens.css` e companhia, sem Tailwind), TanStack Query, Chart.js via `react-chartjs-2`, GSAP + ScrollTrigger + `@gsap/react` (landing), Motion (app, fase 5), Vitest + Testing Library, Playwright. Versões vistas no npm em 09/12/2026: Next 16.5, React 19.3, GSAP 3.15, Motion 15, TanStack Query 5.108, Vitest 5.1, Playwright 1.65. Node 26 na máquina. Confirmar no `npm install`.

**Spec:** não há documento de design à parte. As decisões saíram da conversa de 09/12/2026 e estão na seção "Decisões" abaixo. Contexto: `PLAN.md`, `CLAUDE.md`, `docs/efeitos-catalogo.md`, `redesign/BRIEF.md`.

## Global Constraints

- Código, nomes e mensagens em pt-BR (`CLAUDE.md`).
- Nenhuma task altera `app/services/`, `app/repositories/`, `app/models.py` ou `migrations/`. Se uma task parecer exigir isso, parar e perguntar.
- Python: `pytest --cov-fail-under=100` continua verde ao fim de toda task que mexe em `app/` ou `tests/`.
- Respostas de erro da API continuam `{"erro": ..., "codigo": "CODIGO"}`. O Next nunca recebe HTML de `/api/`.
- Sessão: mesmas chaves do legado, `fintrack_access_token` e `fintrack_refresh_token`, no `localStorage`, até a decisão D3.
- "Fim de sessão recarrega a página": logout e perda de sessão fazem navegação completa, nunca só trocam de tela.
- Proibido `dangerouslySetInnerHTML` e `innerHTML` com dados (ESLint `react/no-danger` e `no-restricted-properties`).
- Datas de calendário no fuso `America/Sao_Paulo` (`FUSO_DO_NEGOCIO`); instantes chegam da API com offset. Nunca `new Date()` ingênuo para "hoje".
- Moeda no formato `R$ 1.234,56` com espaço comum (igual a `app.utils.formatar_moeda`).
- Nenhum CDN nem script de terceiros: fontes por `next/font` (hospedadas por nós), bibliotecas por npm.
- Toda animação em JS respeita "menos movimento": `gsap.matchMedia()`, `MotionConfig reducedMotion="user"`, gráficos com `animation: false`. A landing começa com o conteúdo visível, sem depender de JS para aparecer.
- Commits sem `Co-Authored-By` e sem `Claude-Session` (regra do usuário nos repositórios dele). Mensagens em pt-BR, no estilo `feat(frontend): ...`.

## Review Focus

1. **Link de redefinição de senha** (`FRONTEND_URL/redefinir-senha?token=...`, enviado por e-mail) abre no Next, não vaza o token no cabeçalho `Referer` e mostra erro claro com token ausente. Teste: T3.1.
2. **Sessão compartilhada** entre o legado e o Next enquanto os dois existem: entrar num deixa entrar no outro; sair num derruba o outro. Teste: T2.2.
3. **Landing sem JavaScript ou com hidratação lenta:** todo o texto e os números aparecem. Teste: T1.2.
4. **Várias chamadas ao mesmo tempo com token vencido:** um único `POST /auth/refresh`, também sob `React.StrictMode`, que roda efeitos duas vezes em desenvolvimento. Teste: T2.1 e T2.4.
5. **Datas e fuso:** 31/12 não vira 01/01, e "hoje" às 23h30 no Brasil não vira o dia seguinte. Telas com data são componentes de cliente, para não haver diferença entre servidor e navegador na hidratação. Teste: T2.3.

## Decisões

| # | Decisão | Estado |
|---|---|---|
| D1 | Next.js com App Router + TypeScript; CSS atual reaproveitado, sem Tailwind | Tomada |
| D2 | Estrangulamento por caminho: `/inicio` primeiro, app depois, remoção do legado no fim | Tomada |
| D3 | Tokens continuam no `localStorage` na v1. `localStorage` vale para a origem inteira: relaxar a CSP em qualquer página (landing inclusive) enfraquece o app todo. Se a CSP estrita não for possível (gate G1), migrar para cookie `httpOnly` antes da virada | **Depende do G1** |
| D4 | A landing passa a ter JavaScript (muda R4 e o teste `test_landing_nao_precisa_de_javascript`) | **Precisa do seu OK** |
| D5 | Animação de rolagem na landing volta (R5 a tinha removido). Só entra com a cena desenhada e aprovada antes (T1.4) | **Precisa do seu OK** |
| D6 | Rotas: `/inicio`, `/entrar`, `/cadastro`, `/redefinir-senha`, `/app` (painel), `/app/gastos`, `/app/receitas`, `/app/recorrencias`, `/app/categorias`, `/app/alertas`, `/app/ia`, `/app/conta`, `/app/onboarding`. O legado não tem URL por tela; o Next passa a ter | Tomada |

## Mapa de arquivos

| Legado | Destino |
|---|---|
| `app/static/js/core/api.js` (196 linhas) | `frontend/src/lib/api.ts` |
| `core/format.js`, `core/periodo.js` | `lib/format.ts`, `providers/periodo.tsx` |
| `core/ui.js`, `core/dom.js`, `core/actions.js` | componentes React (`Modal`, `Toast`, `Botao`); `actions.js` deixa de existir |
| `core/lista.js`, `features/exclusao.js`, `core/download.js` | `components/ListaPaginada.tsx`, `components/ConfirmarExclusao.tsx`, `lib/download.ts` |
| `features/*.js` (1.806 linhas, 11 arquivos) | `app/(app)/app/<tela>/page.tsx` + `components/<tela>/` |
| `templates/partials/**`, `index.html` (cerca de 1.030 linhas) | JSX das telas |
| `static/css/*.css` (1.227 linhas) | `src/styles/*.css`, importados em `layout.tsx` |
| `templates/landing.html`, `static/landing/*`, `app/landing.py` | `app/(site)/inicio/page.tsx`, `public/landing/*`, `content/demo.json` |
| `templates/redefinir_senha.html`, `static/js/redefinir-senha.js` | `app/(site)/redefinir-senha/page.tsx` |
| `scripts/teste_navegador.py` (650 linhas, 66 verificações) | `frontend/e2e/*.spec.ts` |
| `templates/email_reset_senha.html` | **fica no Flask** (o e-mail continua saindo de lá) |

---

## Fase 0 — Preparação e provas

### Task 0.1: Congelar o legado

**Files:** nenhum arquivo novo. Git apenas.

- [ ] **Step 1: Registrar a linha de base.** Rodar `ruff check .`, `npm run lint`, `pytest --cov=app --cov-fail-under=100` e `python scripts/teste_navegador.py`. Esperado: tudo verde (565 testes e 66 verificações, segundo o catálogo de 07/12). Anotar os números reais no commit.
- [ ] **Step 2: Commitar o trabalho pendente por área** na branch `redesign/landing-rolagem`: CSS/JS do painel (A1–A4, A11, A12), `landing.css`, `scripts/teste_navegador.py`, e depois `DESIGN.md`, `PRODUCT.md`, `docs/efeitos-catalogo.md`. Deixar `.claude/` e `.impeccable/` fora, a menos que você diga o contrário. É esse código que as telas do Next vão portar, então ele precisa estar versionado antes.
- [ ] **Step 3: Criar a branch `migracao/nextjs`** a partir dela.

### Task 0.2: Esqueleto `frontend/` atrás do nginx

**Files:**
- Create: `frontend/package.json`, `frontend/tsconfig.json`, `frontend/next.config.ts`, `frontend/src/app/layout.tsx`, `frontend/src/app/(site)/inicio/page.tsx` (texto provisório e um botão de contador em componente de cliente, que a T0.3 usa para provar a hidratação), `frontend/Dockerfile`, `frontend/.dockerignore`
- Modify: `docker-compose.yml` (serviço `web`), `docker-compose.dev.yml` (serviço `web` com hot reload e `rewrites` de `/api/*` para o Flask), `nginx/nginx.conf`, `nginx/templates/https.conf.template`

**Interfaces — Produces:** serviço `web` na porta interna 3000. No nginx, estes caminhos apontam para `web`: `= /inicio`, `/_next/`, `/app`, `/entrar`, `/cadastro`. `/api/` e todo o resto (inclusive `/` e `/redefinir-senha`) continuam no `app` até as tasks 3.1 e 4.1. Em dev, `next.config.ts` faz `rewrites` de `/api/:path*` para `http://localhost:5000/api/:path*`, para o navegador ver uma origem só.

**Atenção:** a branch `migracao/nextjs` não pode ir para produção antes da T1.2, porque `/inicio` passa a mostrar o texto provisório.

- [ ] **Step 1:** Criar o app com `npx create-next-app@latest frontend --ts --app --eslint --src-dir --no-tailwind --import-alias "@/*"`.
- [ ] **Step 2:** `next.config.ts` com `output: "standalone"`. `frontend/Dockerfile` em três estágios (deps, build, runtime) e usuário não-root, como o `Dockerfile` do Flask.
- [ ] **Step 3:** Adicionar o serviço `web` no compose e as regras do nginx (os dois blocos `server` do template HTTPS).
- [ ] **Step 4: Verificar.** `docker compose up -d --build --wait`; depois `curl -s http://localhost/inicio` devolve o texto provisório do Next e `curl -s http://localhost/api/v1/health/` devolve 200 do Flask. Esperado: os dois, pelo nginx.
- [ ] **Step 5: Commit** `feat(frontend): esqueleto do Next.js atrás do nginx`.

### Task 0.3: Prova da CSP — gate G1

**Files:**
- Create: `frontend/src/proxy.ts` (no Next 16, `middleware.ts` virou `proxy.ts`, segundo a skill `next-best-practices`; confirmar na documentação oficial), `frontend/e2e/csp.spec.ts`, `frontend/playwright.config.ts`, `docs/decisoes/csp-next.md`
- Modify: `frontend/src/app/layout.tsx` (`next/font` para Fraunces e Instrument Sans)

**Interfaces — Produces:** a política de CSP que o Next envia, escolhida entre A, B e C, mais o registro da escolha em `docs/decisoes/csp-next.md`.

- [ ] **Step 1: Teste que falha primeiro.** `csp.spec.ts` abre `/inicio` e confirma: (a) o cabeçalho `Content-Security-Policy` tem `script-src` sem `'unsafe-inline'` e sem `'unsafe-eval'`; (b) nenhuma mensagem de console cita `Content-Security-Policy`; (c) a página hidratou (um botão de teste responde ao clique); (d) as fontes saem do próprio domínio, sem `fonts.googleapis.com`.
- [ ] **Step 2: Rodar e ver falhar:** `npx playwright test csp.spec.ts`. Esperado: FAIL, porque ainda não há política.
- [ ] **Step 3: Tentar a opção A (nonce).** `proxy.ts` gera um nonce por requisição e monta a CSP com ele; o Next lê o nonce do cabeçalho e o aplica aos scripts dele. Isso força renderização dinâmica; anotar o custo medido no TTFB do `/inicio`.
- [ ] **Step 4: Decidir o gate G1.** Se A passar no teste: seguir. Se não: B (exportação estática com hashes, se o Next permitir) ou C (relaxar `script-src` e **antes da virada** mover os tokens para cookie `httpOnly`, com CSRF; isso reabre D3 e o "Riscos aceitos" do `PLAN.md`). Escrever em `docs/decisoes/csp-next.md` o que foi tentado, o resultado e a escolha.
- [ ] **Step 5: Rodar o teste e ver passar; commit** `feat(frontend): CSP do Next com nonce e fontes próprias`. **Não começar a Fase 1 sem o G1 decidido.**

---

## Fase 1 — Landing (`/inicio`)

> **Atualização de 09/12/2026 (design novo).** Depois deste plano, a landing e o app receberam o design "Organic" feito no Claude Design (ver `DESIGN.md`). Ao executar a fase, portar o que está em `app/templates/landing.html` e `app/static/landing/landing.css` **hoje**. A lista de componentes (`ComoFunciona`, `Recursos`, `Dados`), as capturas `painel.png`/`painel-celular.png` (apagadas) e a lista de testes abaixo descrevem a landing anterior: usar `tests/integration/test_landing.py` como referência dos testes. No app, o gráfico por categoria saiu e a tela inicial se chama "Visão geral".

### Task 1.1: Dados da landing saem do Python como JSON

**Files:**
- Modify: `scripts/seed_demo.py` (define `DEMO_JSON = Path("frontend/content/demo.json")` e passa a gravar também `mensagem_alerta`, gerada por `GastoService._montar_alerta`)
- Create: `frontend/content/demo.json` (movido de `app/static/landing/demo.json`), `tests/unit/test_demo_json.py`
- Modify: `tests/integration/test_landing.py` (remover os dois testes movidos)

- [ ] **Step 1: Teste.** Em `tests/unit/test_demo_json.py`: `test_demo_json_acompanha_o_seed` (o mesmo corpo do teste atual) e `test_mensagem_do_alerta_vem_do_servico` (compara `demo["mensagem_alerta"]` com `GastoService._montar_alerta(...)` e confere `dia_aviso < dias_no_mes`).
- [ ] **Step 2: Rodar e ver falhar:** `pytest tests/unit/test_demo_json.py -v`. Esperado: FAIL (falta o campo e o novo caminho).
- [ ] **Step 3:** Ajustar `seed_demo.py` e mover o JSON. A pasta `frontend/content/` é a fonte que o Next lê.
- [ ] **Step 4: Rodar e ver passar:** `pytest tests/unit/test_demo_json.py -v`, depois `pytest --cov=app --cov-fail-under=100`. `app/landing.py` ainda aponta para o caminho antigo: atualizar a constante enquanto ele existir.
- [ ] **Step 5: Commit** `refactor(landing): números da demonstração viram JSON consumido pelo Next`.

### Task 1.2: Página `/inicio` em Next

**Files:**
- Create: `frontend/src/app/(site)/inicio/page.tsx`, `frontend/src/components/landing/{Topo,Abertura,ComoFunciona,Recursos,Dados,Rodape,IconeSprite}.tsx`, `frontend/src/lib/moeda.ts`, `frontend/src/lib/moeda.test.ts`, `frontend/src/styles/landing.css` (de `app/static/landing/landing.css`), `frontend/public/landing/{painel.png,painel-celular.png,og.png}`, `frontend/e2e/landing.spec.ts`

**Interfaces — Produces:** `formatarMoeda(valor: number): string`. Usa `Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL"})` e troca o espaço U+00A0 por espaço comum, para casar com `app.utils.formatar_moeda`. A página exporta `metadata` com Open Graph e `twitter:card`, e usa `metadataBase` vindo de `NEXT_PUBLIC_SITE_URL`.

- [ ] **Step 1: Testes que falham.** `moeda.test.ts`: `formatarMoeda(5750)` é `"R$ 5.750,00"`, `formatarMoeda(3405.6)` é `"R$ 3.405,60"`, `formatarMoeda(2344.4)` é `"R$ 2.344,40"`. `landing.spec.ts` porta cada teste de `tests/integration/test_landing.py`, com estes nomes:
  - `titulo_e_frase_da_abertura` ("Veja o mês antes que ele acabe.", sem `#auth-container`)
  - `tres_convites_para_criar_conta` (topo, abertura e fim, todos para `/cadastro`)
  - `menu_aponta_para_secoes_que_existem` (`#como-funciona`, `#recursos`, `#dados`)
  - `icones_do_sprite_existem`
  - `metadados_de_compartilhamento` (`og:title`, `og:description`, `og:image`, `twitter:card`)
  - `imagens_com_tamanho_real` (`width` e `height` batem com o PNG)
  - `numeros_vem_do_demo_json` (`R$ 5.750,00`, `R$ 3.405,60`, `R$ 2.344,40`)
  - `alerta_mostra_a_mensagem_do_demo_json`
  - `sem_emoji_como_icone_de_categoria`
  - `sem_handler_inline`
  - **novo:** `conteudo_visivel_sem_javascript` (contexto com `javaScriptEnabled: false`; todo o texto e os números estão no HTML)
- [ ] **Step 2: Rodar e ver falhar:** `npm test` e `npx playwright test landing.spec.ts`. Esperado: FAIL.
- [ ] **Step 3:** Portar o HTML em componentes de servidor (sem `"use client"`), usando `next/image` com `width` e `height` reais e `content/demo.json`. A rota `/inicio` não usa JS próprio ainda; as animações vêm na T1.4.
- [ ] **Step 4: Rodar e ver passar** os dois comandos. Conferir a página lado a lado com a atual em 1440px e 390px (Playwright tira as duas capturas; revisar a olho).
- [ ] **Step 5: Commit** `feat(frontend): landing em Next.js`.

### Task 1.3: Virar o `/inicio` e apagar a landing do Flask

**Files:**
- Modify: `nginx/nginx.conf` e `nginx/templates/https.conf.template` (`/inicio` para o `web`; já feito na T0.2, aqui só conferir), `app/api/v1/views.py` (remove a rota `landing`), `app/__init__.py` (se importar `landing`)
- Delete: `app/landing.py`, `app/templates/landing.html`, `app/static/landing/*`, `tests/integration/test_landing.py`
- Modify: `tests/integration/test_endurecimento.py` e `test_app_errors.py` se citarem `/inicio`

- [ ] **Step 1:** Apagar o que a lista diz. O link `href="/inicio"` da tela de cadastro legado (`_auth.html`) continua válido.
- [ ] **Step 2: Rodar** `pytest --cov=app --cov-report=term-missing --cov-fail-under=100`. Esperado: PASS. Se sobrar linha sem teste (por exemplo `formatar_moeda`), conferir se ainda é usada e remover o que ficou órfão.
- [ ] **Step 3:** `docker compose up -d --build --wait` e abrir `/inicio` pelo nginx; `GET /` ainda é o app legado.
- [ ] **Step 4: Commit** `refactor: /inicio passa a ser servido pelo Next.js`.

### Task 1.4: Animações da landing (GSAP) — gate G2

**Pré-requisito:** D4 e D5 aprovadas por você. A cena é desenhada **antes** do código, para não repetir o problema da R5 ("informação solta"): usar a skill `sites-incriveis` (entrevista e plano da cena) e atualizar `redesign/BRIEF.md` com o resultado. Sem esse documento aprovado, esta task não começa.

**Files:**
- Create: `frontend/src/lib/movimento.ts`, `frontend/src/components/landing/animacoes/*.tsx` (um arquivo por cena), `frontend/e2e/landing-movimento.spec.ts`
- Modify: componentes da landing que ganham `ref` e `data-` para as cenas

**Interfaces — Produces:** `useMovimentoReduzido(): boolean` (`matchMedia` com ouvinte de mudança, começa em `false` e sincroniza em `useEffect`, para não haver diferença na hidratação). Cada cena é um componente de cliente que usa `useGSAP(..., { scope })` e `gsap.matchMedia()` com as três camadas da skill `accessible-animation`: movimento grande some, deslocamento vira fade de até 200 ms, fades e foco ficam.

- [ ] **Step 1: Testes que falham.** `landing-movimento.spec.ts`: com `reducedMotion: "reduce"`, nenhum elemento fica com `transform` diferente de `none` depois de rolar a página inteira; sem a preferência, a cena se move (a posição de um alvo muda entre dois pontos de rolagem); com JS desligado a página continua legível (reaproveitar o teste da T1.2).
- [ ] **Step 2: Ver falhar**, implementar uma cena por vez (começar pela mais simples), **ver passar**, e só então a próxima.
- [ ] **Step 3: Gate G2:** você aprova o resultado no navegador, em 1440px e 390px. Sem aprovação, as animações ficam atrás de uma variável `NEXT_PUBLIC_ANIMACOES=0`.
- [ ] **Step 4: Commit** por cena: `feat(landing): cena <nome> com GSAP`.

---

## Fase 2 — Fundação do app

### Task 2.1: Cliente HTTP

**Files:** Create `frontend/src/lib/api.ts`, `frontend/src/lib/api.test.ts`.

**Interfaces — Produces** (porte de `core/api.js`, mesmos nomes):

```ts
export const API = "/api/v1";
export class ApiError extends Error { status: number; corpo: unknown; sessaoPerdida: boolean }
export class RedeError extends Error {}
export const Auth: {
  getToken(): string | null; getRefresh(): string | null; isLoggedIn(): boolean;
  setTokens(access: string, refresh: string): void; clearTokens(): void;
  refresh(): Promise<boolean>; logout(): void;
};
export function aoPerderSessao(fn: () => void): void;
export function aoFalharRede(fn: () => void): void;
export function apiFetch(url: string, opts?: RequestInit): Promise<Response>;
export function apiJson<T = unknown>(url: string, opts?: RequestInit): Promise<T>;
export function mensagemErro(corpo: unknown, padrao?: string): string;
```

- [ ] **Step 1: Testes que falham** (Vitest, `fetch` simulado): `compartilha_um_unico_refresh_entre_chamadas_concorrentes` (5 chamadas, 1 `POST /auth/refresh`); `429_no_refresh_nao_apaga_o_refresh_token`; `401_ou_422_no_refresh_encerra_a_sessao`; `422_INVALID_TOKEN_encerra_a_sessao`; `TOKEN_EXPIRED_faz_refresh_e_reenvia_uma_vez`; `falha_de_rede_vira_RedeError_e_avisa`; `mensagemErro_junta_mensagens_de_objeto_campo_lista`.
- [ ] **Step 2: Rodar e ver falhar:** `npm test -- api`. Esperado: FAIL.
- [ ] **Step 3:** Portar `core/api.js` sem mudar o comportamento (`localStorage` só no navegador: proteger com `typeof window`).
- [ ] **Step 4: Rodar e ver passar; commit** `feat(frontend): cliente HTTP com refresh de token`.

### Task 2.2: Sessão e proteção das rotas do app

**Files:** Create `frontend/src/providers/sessao.tsx`, `frontend/src/app/(app)/layout.tsx`, `frontend/e2e/sessao.spec.ts`.

**Interfaces — Produces:** `<SessaoProvider>` e `useSessao(): { logado: boolean; sair(): void }`. `sair()` limpa os tokens e faz `window.location.replace("/entrar")` (navegação completa). `aoPerderSessao` chama o mesmo caminho. O layout `(app)` redireciona para `/entrar` quando não há token.

- [ ] **Step 1: Testes que falham** (Playwright, com Flask de teste): `sem_token_vai_para_entrar`; `login_no_legado_abre_o_app_novo` (entra em `/`, depois abre `/app` sem pedir login); `sair_no_app_novo_derruba_o_legado` (depois de sair, `/` mostra o login); `token_revogado_volta_para_entrar` (incrementa `token_version` no banco de teste e recarrega).
- [ ] **Step 2: Ver falhar, implementar, ver passar; commit** `feat(frontend): sessão e proteção de rotas`.

### Task 2.3: Casca do app, estilos e formatação

**Files:**
- Create: `frontend/src/components/app/{Sidebar,Bottombar,Modal,Toast,SeletorPeriodo}.tsx`, `frontend/src/providers/{periodo,toast}.tsx`, `frontend/src/lib/{format.ts,format.test.ts,download.ts}`, `frontend/src/styles/{tokens,base,layout,components,views}.css`
- Modify: `frontend/src/app/(app)/layout.tsx`

**Interfaces — Produces:** `formatarMoeda` (da T1.2: mover `lib/moeda.ts` e `moeda.test.ts` para `lib/format.ts` e `format.test.ts`, ajustando os imports da landing), `dataBR(iso: string): string`, `hojeLocal(): string` (`AAAA-MM-DD` no fuso `America/Sao_Paulo`), `usePeriodo(): { mes: number; ano: number; definir(mes: number, ano: number): void }` (sincroniza com `?mes=&ano=`; padrão é o mês atual no fuso do negócio, como `PeriodoSchema`), `useToast(): (texto: string) => void`, `<Modal aberto onFechar>` (foco preso, `Esc` fecha, devolve o foco).

- [ ] **Step 1: Testes que falham** (`format.test.ts`): `dataBR_nao_desloca_o_dia` (`"2026-12-31"` continua 31/12 com o relógio simulado em UTC e em UTC−3); `hojeLocal_as_23h30_no_brasil_e_o_mesmo_dia` (relógio em `2026-12-10T02:30:00Z` devolve `2026-12-09`); `periodo_padrao_e_o_mes_atual_do_negocio`.
- [ ] **Step 2: Ver falhar.** Portar `core/format.js` e `core/periodo.js`; copiar os cinco CSS sem mudar nada além dos caminhos; escrever `Modal`, `Toast`, `Sidebar` e `Bottombar` a partir dos parciais `_sidebar.html`, `_bottombar.html`, `_modais.html`. Telas com data são componentes de cliente.
- [ ] **Step 3: Ver passar; commit** `feat(frontend): casca do app, estilos e formatação`.

### Task 2.4: Dados do servidor com TanStack Query

**Files:** Create `frontend/src/providers/consulta.tsx`, `frontend/src/lib/chaves.ts`, `frontend/src/lib/consulta.test.tsx`.

**Interfaces — Produces:** `chaves.dashboard(mes, ano)`, `chaves.gastos(filtros)`, `chaves.receitas(...)`, `chaves.recorrencias`, `chaves.categorias`, `chaves.alertas`; `invalidarAposMudanca(qc: QueryClient): Promise<void>` (equivale ao `_aposMudanca` do legado: invalida painel, alertas, listas). `QueryClient` com `retry: false` para erros 4xx e `staleTime` curto.

- [ ] **Step 1: Teste que falha:** `nao_duplica_a_carga_inicial_em_StrictMode` (renderiza duas telas que usam a mesma chave dentro de `<StrictMode>` e conta as chamadas a `fetch`: uma só).
- [ ] **Step 2: Ver falhar, implementar, ver passar; commit** `feat(frontend): camada de dados com TanStack Query`.

### Task 2.5: Harness de ponta a ponta

**Files:** Create `frontend/e2e/fixtures.ts`, `scripts/e2e_servidor.py`. Modify `frontend/playwright.config.ts`.

**Interfaces — Produces:** fixture `usuarioNovo(): Promise<{ email: string; senha: string }>` (cadastra pela API) e `logado` (página já autenticada). `e2e_servidor.py` sobe o Flask com SQLite temporário, `GROQ_API_KEY=""`, `MAIL_USERNAME=""` e `flask db upgrade`, na porta 5000; o Playwright sobe o Next de produção na 3000 com `rewrites` de `/api`.

- [ ] **Step 1:** Escrever um teste de fumaça `smoke.spec.ts` (cadastra, entra, vê o painel vazio) e ver falhar. **Step 2:** Implementar o harness e ver passar. **Step 3:** Commit `test(frontend): harness de ponta a ponta com Playwright`.

---

## Fase 3 — Telas

### Padrão de cada tela (vale para as tasks 3.1 a 3.11)

1. **Teste primeiro.** Para cada verificação da função indicada em `scripts/teste_navegador.py`, escrever o equivalente em `frontend/e2e/<tela>.spec.ts` (usar `getByRole` e `getByLabel`, sem depender dos `id`s antigos) e ver falhar. Lógica pura (cálculos, filtros) ganha teste Vitest ao lado do arquivo.
2. **Portar** `features/<tela>.js` e o parcial HTML em `app/(app)/app/<tela>/page.tsx` e `components/<tela>/`. Dados por `useQuery`/`useMutation` e as chaves da T2.4; depois de cada mutação, `invalidarAposMudanca`. Erros por campo, como `marcarCampo` no cadastro legado.
3. **Ver passar** (`npx playwright test e2e/<tela>.spec.ts` e `npm test`), rodar `npm run lint` e `npx tsc --noEmit`.
4. **Commit** `feat(frontend): tela <nome>`.

| Task | Tela | Legado | Rota | Função de `teste_navegador.py` | Cuidados |
|---|---|---|---|---|---|
| 3.1 | Entrar, cadastro, "esqueci a senha", redefinir senha | `auth.js` (262), `_auth.html`, `redefinir-senha.js`, `redefinir_senha.html` | `/entrar`, `/cadastro`, `/redefinir-senha` | `cadastro`, `recuperacao_de_senha` | `Referrer-Policy: no-referrer` em `/redefinir-senha` (**Review Focus 1**: testes `reset_nao_envia_referer`, `reset_sem_token_mostra_erro`, `reset_troca_a_senha_e_entra`); requisitos da senha ao digitar; `#criar-conta` do legado passa a `/cadastro`; nesta task o nginx também passa `= /redefinir-senha` para o `web` (o link do e-mail já existente continua válido, só muda quem responde) |
| 3.2 | Onboarding | `onboarding.js` (148), `_onboarding.html` | `/app/onboarding` | trecho de `cadastro` | IA sem chave devolve texto de aviso (200), não erro; uma barra de progresso só (A5 do catálogo) |
| 3.3 | Painel e gráficos | `dashboard.js` (326), `_dashboard.html` | `/app` | `dashboard_e_ia` | `react-chartjs-2`, instâncias reaproveitadas e `animation: false` com menos movimento; espaço reservado no lugar de "R$ 0,00" (A1–A4, A10 do catálogo, já feitos no legado, não podem regredir) |
| 3.4 | Gastos (lista, busca, "carregar mais", exportar CSV, exclusão) | `gastos.js`, `lista.js`, `exclusao.js`, `download.js` | `/app/gastos` | `gastos`, `exclusoes_e_alertas` | busca com espera de 300 ms; foco no campo de descrição ao abrir "Novo gasto"; aviso de limite ao salvar (A11) e linha recém-salva (A12); atualização sem piscar (A2) |
| 3.5 | Receitas | `receitas.js` | `/app/receitas` | parte de `gastos` | mesmos componentes de lista |
| 3.6 | Recorrências | `recorrencias.js` (203) | `/app/recorrencias` | `recorrencias` | dia 31; editar, pausar, excluir |
| 3.7 | Categorias | `categorias.js` | `/app/categorias` | `categorias_e_alertas` | emoji composto (sem `maxlength` em unidades UTF-16); baixar o limite gera alerta |
| 3.8 | Alertas | `alertas.js` | `/app/alertas` | `categorias_e_alertas`, `exclusoes_e_alertas` | marcar como lido, limpar lidos; contador no menu |
| 3.9 | IA e chat | `ia.js` | `/app/ia` | `dashboard_e_ia` | texto "Respondendo…" visível ou só para leitor de tela (A10); resposta renderizada como texto, nunca como HTML |
| 3.10 | Minha conta | `conta.js`, `_conta.html` | `/app/conta` | `conta_e_sessao`, `exclusao_da_conta` | trocar senha derruba as outras sessões e devolve tokens novos; exclusão pede a senha |
| 3.11 | Atalhos e celular | `app.js` (teclado), `_bottombar.html`, menu "Mais" | transversal | `atalhos_de_teclado`, `celular` | largura de 390px; menu "Mais" como gaveta |

**Critério de fim da Fase 3:** `npx playwright test` cobre as mesmas 66 verificações de `scripts/teste_navegador.py` (conferir o total ao final e listar qualquer verificação sem equivalente), e `pytest` segue verde sem alteração.

---

## Fase 4 — Virada e remoção do legado

### Task 4.1: Virar o roteamento

**Files:** Modify `nginx/nginx.conf`, `nginx/templates/https.conf.template`, `docker-compose*.yml`.

- [ ] **Step 1:** Fazer `location /` apontar para o `web`; só `/api/` fica no `app`. `/` no Next redireciona para `/app` com sessão ou para `/entrar` sem ela.
- [ ] **Step 2: Verificar a pilha inteira:** `docker compose up -d --build --wait` e, com a variável `PLAYWRIGHT_BASE_URL` apontando para `http://localhost` (o `playwright.config.ts` a lê e, quando definida, não sobe servidores próprios), `npx playwright test` contra o nginx (porta 80). Esperado: tudo verde. Conferir à mão um e-mail de redefinição (link impresso no console do Flask) abrindo no Next.
- [ ] **Step 3: Gate G3:** você usa o app novo por alguns dias. Reverter é voltar o `location /` para o `app` (o legado ainda existe).
- [ ] **Step 4: Commit** `feat: Next.js passa a servir todo o frontend`.

### Task 4.2: Apagar o legado do Flask

**Files:**
- Delete: `app/static/` (JS, CSS, vendor, `favicon.svg` já replicado em `frontend/public`), `app/templates/index.html`, `app/templates/redefinir_senha.html`, `app/templates/partials/`, `tests/integration/test_paginas.py`
- Keep: `app/templates/email_reset_senha.html` (o e-mail continua saindo do Flask)
- Modify: `app/api/v1/views.py` (apagar o arquivo e o `views_bp`), `app/__init__.py` (remover o registro do blueprint, o `SPAPathConverter` e `static_folder`; reduzir `_register_security_headers` ao que serve para JSON: `nosniff`, `X-Frame-Options`, HSTS), `tests/integration/test_app_errors.py` (os testes `test_raiz_serve_o_spa`, `test_rota_do_frontend_serve_o_spa`, `test_rota_aninhada_do_frontend_serve_o_spa` viram `test_raiz_do_flask_e_404_json`), `tests/integration/test_endurecimento.py` (asserções de CSP e do `chart.umd.min.js` saem; a CSP agora é testada em `csp.spec.ts`), `tests/integration/test_recuperacao_senha.py` (apagar os dois testes de `GET /redefinir-senha`)

- [ ] **Step 1: Teste que falha primeiro:** em `test_app_errors.py`, `test_raiz_do_flask_e_404_json` (`GET /` devolve 404 com `{"erro":..., "codigo":...}`). Rodar e ver falhar.
- [ ] **Step 2:** Apagar e editar os arquivos da lista.
- [ ] **Step 3: Rodar** `ruff check .` e `pytest --cov=app --cov-report=term-missing --cov-fail-under=100`. Esperado: PASS. Qualquer linha de `app/` que ficou sem teste (por exemplo, em `utils.py`) é removida se estiver sem uso.
- [ ] **Step 4: Commit** `refactor: Flask vira só API; frontend legado removido`.

### Task 4.3: CI, Docker e ferramentas

**Files:** Modify `.github/workflows/ci.yml`, `Dockerfile` (a linha `COPY . .` passa a ignorar `frontend/` por `.dockerignore`), `.dockerignore`, `README.md` (comandos); Delete `package.json`, `package-lock.json`, `eslint.config.js` da raiz, `scripts/teste_navegador.py`.

- [ ] **Step 1:** Trocar o job `lint-js` por `web-lint` (`npm ci`, `npm run lint`, `npx tsc --noEmit` em `frontend/`), acrescentar `web-test` (Vitest) e `web-e2e` (Playwright com `scripts/e2e_servidor.py`), e atualizar o `docker-smoke` para também chamar `http://localhost/inicio` e `http://localhost/entrar` pelo nginx.
- [ ] **Step 2: Verificar** abrindo um PR de teste ou rodando `act`/`docker compose` localmente. Esperado: todos os jobs verdes. Só então apagar `teste_navegador.py`.
- [ ] **Step 3: Commit** `ci: jobs do frontend Next.js e smoke test pelo nginx`.

### Task 4.4: Documentação

**Files:** Modify `CLAUDE.md` (seção "Frontend": trocar as regras de módulos ES, `data-action` e `innerHTML` pelas equivalentes do Next: sem `dangerouslySetInnerHTML`, CSP por nonce, fim de sessão por navegação completa, estrutura de `frontend/`; comandos novos), `README.md` (stack, comandos, deploy, capturas de tela), `PLAN.md` (marcar a Fase 8), `redesign/BRIEF.md` (R4 e R5 atualizadas).

- [ ] **Step 1:** Editar os quatro arquivos. **Step 2:** conferir que todo comando citado existe (`npm run lint`, `npm test`, `npx playwright test`, `docker compose up -d --build`). **Step 3:** Commit `docs: documenta o frontend em Next.js`.

---

## Fase 5 — Movimento no app (opcional, depois da Fase 4)

### Task 5.1: Motion nos pontos de maior ganho

**Files:** Create `frontend/src/components/app/Animado.tsx`; Modify `Modal.tsx`, `ListaPaginada.tsx`, `layout.tsx` do app (`<MotionConfig reducedMotion="user">`).

**Escopo** (itens do catálogo): saída do modal e do fundo escuro (A24); item excluído que encolhe (A19); entrada suave da mensagem do chat (A39); gaveta do menu "Mais" (A25). Fora de escopo: números que sobem, tilt, spotlight, botão magnético e cursor personalizado (conflitam com a direção "calma" do `BRIEF.md`).

- [ ] **Step 1: Testes que falham** (Playwright, `reducedMotion: "reduce"`): sem movimento, o modal fecha sem `transform`; com movimento, o item excluído sai do DOM só depois da animação e a lista não pula. **Step 2:** Ver falhar, implementar, ver passar. **Step 3:** Commit `feat(frontend): saídas e entradas com Motion`.

---

## Riscos e reversão

- **Cada fase é entregável.** Reversão da Fase 1 e da 4: reapontar o `location` do nginx. As Fases 2 e 3 só adicionam rotas novas e não afetam o legado.
- **Maior risco técnico:** a CSP (G1). Se ela obrigar a mover tokens para cookie, a Fase 2 cresce (CSRF, mudança no `flask-jwt-extended`) e deve ser replanejada antes de começar.
- **Segundo risco:** paridade de comportamento do app. A rede de segurança é o Playwright com as 66 verificações; sem esse número fechado, não virar o `/`.
- **Estimativa (nada medido):** Fase 0, 1 a 2 dias; Fase 1, 3 a 5; Fase 2, 3 a 4; Fase 3, 2 a 3 semanas; Fase 4, 2 a 3 dias; Fase 5 à parte. Algo entre 4 e 6 semanas de trabalho parcial.

## Fora do escopo

Tailwind, troca do backend, SSR de dados do usuário (o app fica atrás de login e busca dados no cliente), PWA, internacionalização, mudanças de design além das animações aprovadas.
