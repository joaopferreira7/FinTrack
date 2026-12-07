# BRIEF — Redesign do FinTrack (landing de rolagem + visual do app)

Entrevista feita em 01/12/2026. Respostas do jeito que foram dadas.

> Em 06/12/2026 a landing de rolagem descrita aqui foi trocada por uma página em seções, a pedido: a original passava a impressão de informação solta. O que vale para a landing agora está no README ("Página de apresentação").

## As 7 respostas

1. **O que é e pra quem.** FinTrack: controle financeiro pessoal (Flask + JS) com análise por IA (Groq). Públicos: **os dois** — quem controla gastos e quem avalia o projeto (recrutadores, professores). A página começa como produto e termina com uma cena de bastidores técnicos.
2. **Vibe.** *Calmo, claro, confiável.* (Referências de fora do mundo dos sites: ainda a definir com o João. Ponto de partida sugerido: banco suíço, papelaria fina.)
3. **Caminho.** Aprovado: (1) o mês de relance → (2) lançar um gasto e ver o limite reagir → (3) o alerta chega antes de estourar → (4) a IA explica o mês → (5) seus dados são seus → (6) bastidores técnicos → (7) fechamento com Entrar / Criar conta.
4. **Convicção final.** *"Você enxerga o mês antes dele acabar."* Tudo que não serve a essa frase sai.
5. **Energia e pico.** Pico = **o alerta antes do estouro** (os dias do mês passam, a barra de uma categoria sobe e o aviso chega ao cruzar 80%). Resto calmo.
6. **Movimento-assinatura.** **"A rolagem é o calendário."** Uma régua de dias (1 a 30) presa na lateral; rolar avança o dia; os gastos pousam nos dias certos; o alerta nasce no dia em que a categoria cruza 80%.
7. **Materiais.** 6 prints do app em `docs/img`; "FinTrack" só em texto (sem arquivo de logotipo); números reais no repo. Base de cor: **claro e quente, verde mantido**; o app inteiro migra para o tema claro.

**Escopo (decidido):** landing narrativa nova **+** novo visual aplicado ao app (dashboard e telas).

## Jornada em 7 cenas

| # | Cena | O visitante VÊ | SENTE | PASSA A ACREDITAR | Energia |
|---|---|---|---|---|---|
| 1 | **Abertura: o mês de relance** | Manchete grande em serifa ("Veja o mês antes que ele acabe"), um cartão do mês com receitas, gastos e saldo que sobem sozinhos, a régua de dias já visível com o dia 1 aceso | Calma, ordem | "Isso resume meu mês em um olhar" | 3/10 |
| 2 | **Lançar um gasto** | Uma linha de gasto sendo escrita; a barra de "Alimentação" reage; a régua anda alguns dias e os gastos pousam nos dias certos | Leveza: é rápido | "Registrar é fácil e o app reage na hora" | 5/10 |
| 3 | **PICO: o alerta antes do estouro** | Cena presa ~5 telas. Dias 1→30 passam sob o dedo, gastos se acumulam, a barra da categoria sobe, cruza 80% e o alerta aparece no dia certo, com tempo de sobra para agir | Tensão boa, depois alívio | "Eu enxergo o problema enquanto ainda dá tempo" | 10/10 |
| 4 | **A IA explica o mês** | Fundo muda para o verde-tinta; o FinBot escreve a análise do mês em linguagem simples | Companhia, clareza | "Não preciso interpretar sozinho" | 3/10 |
| 5 | **Seus dados são seus** | Cena ancorada à esquerda: exportar CSV/JSON, trocar senha, excluir conta com confirmação (LGPD art. 18) | Respeito, segurança | "Posso confiar, e posso sair quando quiser" | 2/10 |
| 6 | **Bastidores** | Ficha técnica com números reais do repo: testes, cobertura, rotas, migrations, CI, Docker/Postgres/nginx | Rigor | "Isto foi construído com cuidado" | 5/10 |
| 7 | **Fechamento** | Uma chamada só: **Criar conta grátis**, e Entrar como link secundário | Resolução | "É isso: eu começo agora" | 4/10 |

**Curva de energia:** 3 → 5 → **10** → 3 → 2 → 5 → 4. Cenas vizinhas nunca têm a mesma energia.

## Plano de efeitos (famílias alternadas)

- Cena 1: texto que se monta (título) + números que sobem (cartão do mês).
- Cena 2: revelações (`subir`/`surgir`) + régua em movimento. Sem cena fixa, para o pico não competir.
- Cena 3 (pico): **cena fixa**, altura 5, `--progresso` dirige régua, gastos, barra e alerta.
- Cena 4: fundo que viaja + `digitar` (uma vez só na página).
- Cena 5: revelações escalonadas + paralaxe leve nos prints.
- Cena 6: `contar` nos números reais.
- Cena 7: fundo volta ao papel; sem efeito além de `surgir`.

## Visual (piso de design)

- **Papel:** `#f5f1e6` (creme quente) · **superfície** `#fbf8f0` · **tinta** `#14231c` (verde-preto) · **tinta suave** `#4d5a52`.
- **Acento único:** verde-floresta `#0b7a55` para texto e botão (o `#10b981` do app não tem contraste em fundo claro; fica só para barras e detalhes grandes).
- **Cores de estado** (âmbar → vermelho) só aparecem na cena do pico e nas barras de limite do app. Não contam como acento.
- **Fontes:** Fraunces (títulos, serifa com personalidade) + Instrument Sans (texto) com `tabular-nums` nos valores.
- **Âncoras variadas:** 1 esquerda grande, 2 centro-esquerda, 3 tela inteira, 4 centralizada, 5 esquerda, 6 grade, 7 centralizada curta.

## Regras de conteúdo (da skill)

- **Só dados reais.** Números da cena 6 saem do repo e são conferidos antes de entrar (hoje: 522 testes coletados; README diz 100% de cobertura; 46 rotas em `app/api`; a conferir cobertura rodando `pytest --cov`).
- Valores do cartão e da cena do pico vêm do **usuário demo** dos prints (`R$ 5.750,00`, `R$ 3.405,60`, saldo `R$ 2.344,40`, Alimentação `R$ 781,70` de `R$ 900,00`). Ficam rotulados como **"dados de demonstração"**. Nada inventado; o dia exato em que a categoria cruza 80% será calculado do seed real.
- Sem depoimentos, sem logotipos de terceiros, sem estatística de mercado.

## Trava anti-repetição (`construcoes.md`)

Único registro anterior: Portfólio João Pedro Ferreira (01/12/2026).

| Item | Portfólio | FinTrack | Diferente? |
|---|---|---|---|
| Abertura | tipografia + ficha técnica | manchete em serifa + cartão do mês vivo + régua | sim |
| Pico | requisição da API em 7 etapas | calendário + alerta de limite | sim |
| Assinatura | engrenagem da requisição | régua-calendário | sim |
| Paleta | papel cinza `#f1f0ec` + laranja, Inter Tight/JetBrains Mono | creme quente + verde-floresta, Fraunces/Instrument Sans | sim |
| Estrutura | topo → destaque → pico técnico → grade → formação → contato | mês → lançar → pico → IA → dados → bastidores → fechar | sim |

5 de 5 diferem (mínimo exigido: 3).

## Decisões técnicas a confirmar antes de construir

1. **Onde mora a landing.** Sugestão: landing em `/` e o app em `/app`. Isso mexe no catch-all do SPA (`views.py`), em `tests/integration/test_paginas.py` e no redirecionamento pós-login/logout (`voltarAoLogin` recarrega a página). Vou ler esses arquivos antes de mexer. A cobertura de 100% e a CI precisam continuar verdes.
2. **Restrições do app:** CSP `script-src 'self'` (landing sem script inline nem CDN; o motor e o script da assinatura vão em arquivos estáticos) e `style-src 'unsafe-inline'` (já aceito). As fontes hoje vêm do Google Fonts; a CSP de `font-src`/`style-src` precisa ser conferida para Fraunces e Instrument Sans.
3. **Ordem de trabalho:** (a) landing + verificação com screenshots, (b) tokens claros e telas do app (`tokens.css` primeiro, depois dashboard, gastos, IA etc.), (c) rodar `ruff`, `pytest` e `npm run lint`, e `scripts/teste_navegador.py`, que verifica a interface em Chrome sem janela.
4. **Gráficos do app** (Chart.js) precisam de paleta nova para o tema claro; hoje as cores são pensadas para fundo escuro.

## Verificações já feitas e regras de construção

- **Motor:** não usa `innerHTML`, `eval` nem `new Function`. O ESLint do app ignora só `static/js/vendor/**`. O motor entra como arquivo estático (copiado, sem edição) e o script da assinatura vai em arquivo próprio: nada inline por causa da CSP.
- **CSP:** `font-src` e `style-src` já liberam o Google Fonts, então Fraunces e Instrument Sans funcionam.
- **Verificação:** o verificador roda contra o **Flask** (só ele manda a CSP), não contra o servidor estático, para pegar violações de CSP no console. `playwright-core` entra com `npm i --no-save`, sem sujar `package.json`.
- **Landing isolada do app:** o fundo viajante (`data-fx-fundo`) repinta a página inteira, então a landing **não** se mistura com o estado "deslogado" do SPA.
- **Tema claro no app:** âmbar, vermelho e azul hoje são usados como **texto** (valores dos cartões, % da tabela de limites). No claro eles precisam de variantes escuras para texto; as vivas ficam só em barras e preenchimentos. `<meta name="color-scheme">` vira `light`, e cores fixas fora de `tokens.css` (Chart.js em `dashboard.js`, `style=` nos templates, e-mail de reset) entram na revisão.
- **Dados do pico:** o dia em que Alimentação cruza 80% (R$ 720 de R$ 900) sai dos gastos reais do usuário demo no `fintrack.db`, nunca de valores distribuídos por mim. Se não houver série por dia, pergunto.
- **Cena 6:** "522 testes" só entra depois de rodar `pytest --cov` (hoje é "522 coletados"); "46" é a contagem de linhas `.route(` em `app/api`, e é assim que será escrito, ou contarei os endpoints direito.
- **Sequência:** landing → verificação → feedback do João → só então o app. Se a cena 2 avança a régua, o pico retoma desse dia. No fim: `ruff`, `pytest` (cobertura 100%, view nova leva teste), `npm run lint`, `teste_navegador.py`, e prints novos em `docs/img` (os atuais ficam velhos).

## Ainda em aberto

- 2 ou 3 referências **fora de sites** para a vibe (filme, loja, revista, restaurante). Não bloqueiam o plano, mas afinam a tipografia e o ritmo.
- Confirmar o ponto 1 das decisões técnicas (`/` e `/app`).
