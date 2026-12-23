# Catálogo de efeitos de interface — FinTrack

Pesquisa feita em 07/12/2026, na branch `redesign/landing-rolagem`. O inventário e os problemas abaixo descrevem o código **antes** da implementação de 07/12/2026 (ver seção 5).

## Como ler

**Direção** (compatibilidade com o que o projeto já decidiu):

- **Sim** — cabe na direção atual.
- **Ressalva** — cabe com uma condição, escrita na própria linha.
- **Conflito** — bate de frente com uma regra registrada. Está listado para você saber que existe; só entra se a regra mudar.

Onde a regra é de tom ("calmo", "sóbrio"), a classificação é um julgamento meu, não um fato.

**Esforço:** P (até umas 2 h), M (meio dia a um dia), G (mais de um dia). **Desempenho:** nulo, baixo, médio ou alto. Os dois são estimativas; nada foi medido.

### Regras registradas (citadas pelo código)

| Código | Regra | Onde está |
|---|---|---|
| R1 | Vibe "calmo, claro, confiável" | `redesign/BRIEF.md`, resposta 2 |
| R2 | Um acento só (verde `#0b7a55`). Âmbar e vermelho são cores de estado (alerta e barras de limite) | `BRIEF.md`, "Visual" |
| R3 | `tokens.css` é a única fonte de cor, espaço e raio no app; "uma curva só para tudo, durações curtas" | cabeçalho e bloco "Movimento" de `tokens.css` |
| R4 | A landing **não usa JavaScript** | `README.md`, "Página de apresentação"; teste `test_landing_nao_precisa_de_javascript` |
| R5 | A landing de rolagem foi trocada por uma página em seções porque passava "a impressão de informação solta"; o motor de rolagem foi removido | `BRIEF.md`, nota de 06/12; commit `c1d9540` |
| R6 | Sem rótulos decorativos nem caixa alta decorativa; textos e alertas sóbrios; ícones de linha num conjunto só | commits `676159b`, `d6c37cc`, `c1d9540` |
| R7 | CSP `script-src 'self'`, `img-src 'self' data:`, `connect-src 'self'`; fontes só do Google Fonts | `app/__init__.py:216` |
| R8 | Nada de `innerHTML` | `CLAUDE.md`, `eslint.config.js` |
| R9 | "Novo gasto" sempre à mão; editar e excluir sempre visíveis; menos vermelho | commit `c1d9540` |
| R10 | Só dados reais; sem depoimentos, logotipos de terceiros ou estatística de mercado | `BRIEF.md`, "Regras de conteúdo" |

### Condições obrigatórias para qualquer efeito escolhido

1. **Menos movimento.** No app, o bloco no fim de `tokens.css` zera animações e transições de CSS, mas **não alcança** animação feita em JavaScript, o canvas do Chart.js nem os pseudo-elementos `::view-transition-*`. A landing não carrega `tokens.css`: cada efeito novo precisa do próprio `@media (prefers-reduced-motion: no-preference)`.
2. **Mouse só com ponteiro fino:** `@media (hover: hover) and (pointer: fine)`, ou `matchMedia` com a mesma consulta.
3. **Loop só com botão de pausa.** Nenhuma recomendação deste relatório usa loop.
4. **Sem dependência nova e sem CDN.**
5. **Desempenho:** animar `transform` e `opacity`; usar `IntersectionObserver` em vez de ouvir `scroll`.

Receita para efeito de rolagem só com CSS (o conteúdo fica visível por padrão em quem não suporta):

```css
@media (prefers-reduced-motion: no-preference) {
  @supports (animation-timeline: view()) {
    .alvo {
      animation: surgir linear both;
      animation-timeline: view();      /* depois do atalho `animation`, que o zera */
      animation-range: entry 0% entry 100%;
    }
  }
}
@keyframes surgir { from { opacity: 0; transform: translateY(16px); } }
```

Duas armadilhas: um ancestral com `overflow: hidden` vira o "rolador" do `view()` e a animação não anda (use `overflow: clip` ou um `view-timeline-name` no cartão); e um intervalo longo (`cover`) pode deixar o elemento parado pela metade em tela alta.

### Testes que alguns efeitos quebrariam

| Teste | O que exige | Efeitos afetados |
|---|---|---|
| `test_landing_nao_precisa_de_javascript` | nenhum `<script>` na landing | tudo que precisa de JS lá |
| `test_convite_para_criar_conta...` | exatamente 3 links `href="/#criar-conta"` | botão flutuante ou fixo de cadastro |
| `test_landing_e_uma_pagina_propria...` | a frase "Veja o mês antes que ele acabe." literal no HTML | título dividido em palavras ou letras |
| `test_numeros_do_mes_vem_do_demo_json` | valores finais como texto (`R$ 5.750,00`...) | contadores e dígitos rolantes |
| `teste_navegador.py` (local) | foco em `#f-desc` após "Novo gasto"; toast contém "Gasto registrado" | transição entre telas; novo texto de toast |

---

## 1. O que já existe

| Efeito | Onde | Observação |
|---|---|---|
| Topo fixo (sticky) | `landing.css` `.topo` | fundo sólido, linha embaixo |
| Rolagem suave até as âncoras | `landing.css`, `base.css` | desligada com menos movimento |
| Transição de cor nos botões | `landing.css` `.botao` | desligada com menos movimento |
| Hover no menu e nos botões | `landing.css`, app | sem `(hover: hover)`: no toque o realce pode "grudar" |
| Captura própria para o celular | `landing.html` `<picture>` | não é efeito, mas evita imagem ilegível |
| Entrada da tela (sobe 6px) | `layout.css` `.page.active` (`fadeIn`) | repete a cada troca de tela |
| Entrada de modal e do cartão de login | `components.css`, `views.css` (`slideUp`) | só entrada; o fechamento é seco e o fundo escuro não faz fade |
| Toast que sobe e some | `components.css` `#toast`, `core/ui.js` | 3,2 s |
| Botão afunda ao clicar | `components.css` `.btn:active` | |
| Bordas e fundos com transição | itens de lista, nav, campos, opções do onboarding | |
| Anel de foco nos campos de login | `views.css` `.auth-field input:focus` | |
| Requisitos da senha marcados ao digitar | `features/auth.js` | só no cadastro |
| Erro por campo e validação ao sair do e-mail | `features/auth.js` | só no login e cadastro |
| Botão ocupado ("Salvando…") | `core/dom.js` `comBotaoOcupado` | desabilita e evita envio duplo |
| Esqueleto com brilho | `.skeleton`; listas, categorias, alertas, recorrências | **loop** sem pausa |
| Spinner | `.spinner`; IA e chat | **loop** sem pausa |
| Estados vazios com ícone | `core/dom.js` `emptyState`; painel vazio com botão | só o painel oferece uma ação |
| Chat rola até a última mensagem | `features/ia.js` | instantâneo |
| Busca com espera de 300 ms | `core/lista.js` | |
| Gráficos animados e fatia que salta no hover | `features/dashboard.js` (Chart.js) | animação padrão da biblioteca |
| Menos movimento global (app) | fim de `tokens.css` | |

### Problemas encontrados nos efeitos atuais

1. **Gráficos ignoram "menos movimento".** `dashboard.js` não define `animation`, e o padrão do Chart.js é animar por 1000 ms ([documentação](https://www.chartjs.org/docs/latest/configuration/animations.html)). O CSS não alcança o canvas. Não abri o arquivo da biblioteca (leitura bloqueada nesta sessão), então vale confirmar com a opção do sistema ligada.
2. **Os gráficos são destruídos e recriados a cada carga**, então a animação recomeça do zero a cada troca de mês.
3. **Duas transições nunca disparam.** `.progress-fill` (barras de limite) nasce já com a largura final; as barras do onboarding são um elemento por passo, cada um com largura fixa.
4. **Listas e alertas piscam.** `recarregar()` e `carregarAlertas()` trocam o conteúdo por esqueleto mesmo quando já há dados (depois de salvar, excluir ou marcar como lido).
5. **O painel mostra "R$ 0,00" antes de os dados chegarem** (`_dashboard.html`), um número que parece real.
6. **Com menos movimento, o spinner congela.** No chat ele é o único sinal de "carregando".
7. **Spinner e esqueleto são loops sem pausa.** Duram pouco, mas, pela regra "loop só com pausa", são uma exceção que você precisa aceitar ou trocar por versão parada.

### Já tentados e removidos (R5)

Cena presa com o mês passando, régua-calendário na lateral, números que sobem, título que se monta, texto digitado, fundo que muda de cor, paralaxe, revelações (`subir`/`surgir`) e botão fixo de cadastro. Saíram com a landing de rolagem.

---

## 2. Landing (`/inicio`)

Arquivos: `app/templates/landing.html` e `app/static/landing/landing.css`.

### 2.1 Rolagem

| # | Efeito (o que é) | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| L1 | **Barra do alerta enche** até o valor real quando o cartão entra na tela | `.amostra--aviso .barra span` | `view-timeline-name` no cartão; `scaleX(0)` → `1` com `transform-origin: left`; intervalo `entry`. A `.barra` tem `overflow: hidden`, por isso a linha do tempo nomeada | P | baixo | igual | **Sim** (R2: barra de limite) |
| L2 | **Sombra no topo** depois que a página rola | `.topo` | `animation-timeline: scroll(); animation-range: 0 40px` | P | baixo | igual | **Sim** [R1] |
| L3 | Revelação suave de cada seção | `.faixa__topo`, `.passo`, `.recursos li`, `.dados li` | receita acima; só sobe 16px | P | baixo | reduzir para 8px | **Ressalva** (R5: voltar com parcimônia; testar impressão e captura de página inteira) |
| L4 | Revelação escalonada (um item depois do outro) | `.passos`, `.recursos` | com `view()`, atraso em segundos não vale: deslocar o `animation-range` por `nth-child` (ou `sibling-index()`) | P | baixo | em coluna única já é escalonado; desligar | **Ressalva** (R5) |
| L5 | Linha que liga os 3 passos e se desenha | `.passos` | pseudo-elemento com `scaleX` guiado por `view()` | M | baixo | vira vertical ou some | **Ressalva** (é enfeite, R6) |
| L6 | Barra de progresso de leitura | topo | `scroll(root)` + `scaleX` | P | baixo | igual | **Ressalva** (página curta; ajuda pouco) [R1] |
| L7 | Link "voltar ao topo" que aparece depois de rolar | rodapé fixo | `<a href="#">` + `scroll()` na opacidade, com `visibility` junto para não focar invisível | P | baixo | cuidado para não cobrir texto | **Ressalva** [R1] |
| L8 | Captura inclinada que se endireita ao rolar ("estilo Apple") | `.tela img` | `rotateX` com `view()` | P | médio | desligar | **Conflito** (R1, R5) |
| L9 | Paralaxe na captura ou no fundo | `.abertura` | `translateY` com `scroll()` | P | médio | desligar | **Conflito** (R5) |
| L10 | Cena presa (a seção fica parada enquanto algo acontece) | seção nova | `position: sticky` num contêiner alto | G | médio | frágil com a barra do navegador | **Conflito** (R5) |
| L11 | Scrollytelling com o mês dia a dia | seção nova | idem, com dados de `demo.json` | G | médio a alto | difícil | **Conflito** (R5) |
| L12 | Trilho horizontal (rolar para baixo desliza de lado) | `.recursos` | sticky + `translateX` | M | médio | confunde o gesto | **Conflito** (R1, R5) |
| L13 | Encaixe de seções (scroll snap) | `html` | `scroll-snap-type: y proximity` | P | baixo | prende a rolagem | **Conflito** (R1) |
| L14 | Fundo muda de cor conforme desce | `body` | `scroll()` em `background-color` | P | médio (repinta) | igual | **Conflito** (R5, R2) |
| L15 | Vídeo avançando quadro a quadro com a rolagem | abertura | precisa de JS e de um vídeo que não existe | G | alto | ruim | **Conflito** (R4, R5) |

### 2.2 Navegação

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| L16 | **Seção atual marcada no menu** | `.topo__menu` | `scroll-target-group: auto` + `a:target-current` em regra separada | P | nulo | menu fica oculto abaixo de 760px | **Sim** como bônus (experimental; sem suporte, o menu fica como hoje) [R1, R4: só CSS] |
| L17 | Sublinhado que desliza de um item para outro | `.topo__menu` | anchor positioning sobre L16 | M | baixo | n/a | **Ressalva** (depende de dois recursos recentes) [R1, R4: só CSS] |
| L18 | Sublinhado que cresce no hover/foco | `.topo__menu a`, rodapé | pseudo-elemento com `scaleX`; incluir `:focus-visible` | P | nulo | sem hover | **Sim** [R1, R2: usa o verde] |
| L19 | Topo encolhe ao rolar | `.topo__linha` | animar a altura recalcula o layout; `--topo` também define o `scroll-padding-top` | P | médio | ganha pouco espaço | **Ressalva** [R1] |
| L20 | Topo some ao descer e volta ao subir | `.topo` | `scroll-state(scrolled:)`, só Chromium; o resto exigiria JS | M | baixo | útil, mas esconde o "Entrar" | **Conflito** (R4 fora do Chromium; R1) |
| L21 | Topo de vidro fosco | `.topo` | `backdrop-filter: blur()` | P | **alto** em celular fraco | pesado | **Ressalva** (hoje é sólido, combina com "papelaria") [R1] |
| L22 | Menu recolhível no celular sem JS | `.topo` | atributo `popover` + `popovertarget`; manter o `<nav class="topo__menu">` que o teste lê | M | nulo | é o ganho | **Sim** (usabilidade) [R4: sem JS] |
| L23 | Botão fixo de cadastro que acompanha a rolagem | rodapé fixo | link a mais | P | baixo | cobre conteúdo | **Conflito** (já removido; quebra o teste dos 3 links) [R5] |

### 2.3 Ponteiro

Todos os que seguem o mouse precisam de JavaScript (R4).

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| L24 | Botão magnético (puxado pelo cursor) | `.botao--grande` | `pointermove` → `translate` | P | baixo | desligado | **Conflito** (R4, R1) |
| L25 | Spotlight que segue o cursor nos cartões | `.recursos li`, `.amostra` | `--x`/`--y` + `radial-gradient` | P | médio (repinta) | desligado | **Conflito** (R4) |
| L26 | Tilt 3D | `.tela img`, `.amostra` | `rotateX/Y` pelo ponteiro | P | médio | desligado | **Conflito** (R4, R1) |
| L27 | Borda com brilho que segue o cursor | `.amostra` | `conic`/`radial-gradient` com máscara | M | médio | desligado | **Conflito** (R4, R2) |
| L28 | Cursor personalizado ou bolinha que segue | página | elemento fixo + `rAF` | M | médio | desligado | **Conflito** (R4, R1; atrapalha acessibilidade) |
| L29 | Elementos que se mexem com o mouse (paralaxe de ponteiro) | `.abertura` | variáveis pela posição | M | médio | desligado | **Conflito** (R4, R1) |
| L30 | Botão sobe 1px com sombra no hover | `.botao` | só CSS, `(hover: hover)` | P | nulo | não aplica | **Sim** [R1] |
| L31 | Seta que avança no hover do CTA | `.botao--grande` | ícone do conjunto + `translateX` (acrescentar o símbolo) | P | nulo | seta parada | **Ressalva** (R6) |
| L32 | Realce na linha do recurso no hover | `.recursos li` | borda superior vira verde | P | nulo | não aplica | **Ressalva** (sugere clique onde não há) [R1] |

### 2.4 Texto e números

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| L33 | Entrada da abertura ao carregar | `.abertura__grade > *` | `@keyframes` só com `transform` (opacidade 0 atrasaria a maior pintura) | P | baixo | igual | **Sim**, se for curta [R1] |
| L34 | Título que se monta palavra por palavra | `h1` | `<span>` por palavra, com `aria-label` no `h1` e `aria-hidden` nas partes | M | baixo | igual | **Conflito** (R5; cuidado com o teste da frase) |
| L35 | Marca-texto ou sublinhado que se desenha numa palavra | `h1`, `h2` | `background-size` animado | P | baixo | quebra de linha muda o desenho | **Ressalva** (R6) |
| L36 | Texto digitado | abertura ou alerta | `steps()` ou JS | P | baixo | igual | **Conflito** (R5) |
| L37 | Palavras que se alternam no título | `h1` | **loop**: exige botão de pausa | M | baixo | salto de linha | **Conflito** (R1; sem JS não há pausa decente) |
| L38 | Texto com degradê ou brilho passando | títulos | `background-clip: text`; o brilho é **loop** | P | médio | igual | **Conflito** (R2, R1) |
| L39 | Letras embaralhadas até formar a palavra | títulos | JS | M | baixo | igual | **Conflito** (R4, R1) |
| L40 | Peso da fonte variável muda com a rolagem | `h2` | `font-variation-settings`; hoje só o peso 600 é baixado | M | médio | igual | **Conflito** (R5; fonte maior) |
| L41 | Números que sobem | passo 2 e aviso | `@property` + `counter()` não formata "R$ 5.750,00"; com JS, viola R4 | M | baixo | igual | **Conflito** (R4, R5) |
| L42 | Dígitos rolantes (odômetro) | passo 2 | uma coluna 0–9 por dígito | M | médio | igual | **Conflito** (R5; esconde o valor do leitor de tela e do teste) |

### 2.5 Botões, imagem, fundo e transição

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| L43 | Botão afunda ao tocar | `.botao:active` | `scale(.97)`, como no app | P | nulo | **ótimo** | **Sim** (R3) |
| L44 | Onda (ripple) no clique | `.botao` | sem JS só nasce do centro | P | baixo | igual | **Ressalva** (R1) |
| L45 | Brilho que atravessa o CTA | `.botao--grande` | pseudo-elemento no hover | P | baixo | não aplica | **Conflito** (R1) |
| L46 | CTA pulsando ou com borda girando | `.botao--grande` | **loop**: exige pausa | P | médio | gasta bateria | **Conflito** (R1) |
| L47 | **Ampliar a captura** do painel | `figure.tela` | `<button popovertarget>` + imagem em `popover`; entrada com `@starting-style` | M | baixo | útil, a imagem é pequena | **Sim** (usabilidade; manter `width`/`height`) [R4: sem JS; R10] |
| L48 | Transição suave entre `/inicio` e o app | `landing.css` e `css/base.css` | `@view-transition { navigation: auto; }` dentro de `no-preference` | P | baixo | igual | **Ressalva** (ver abaixo) [R1, R4: só CSS] |
| L49 | Textura de papel (grão parado) | `body` | SVG em `data:` (R7 permite) com opacidade baixa | P | baixo sem `mix-blend-mode` | igual | **Ressalva** ("papelaria fina" ainda é só sugestão no BRIEF) [R1, R7] |
| L50 | Fundo aurora ou degradê em movimento | abertura | **loop**: exige pausa | M | alto | gasta bateria | **Conflito** (R2, R1) |
| L51 | Faixa correndo (marquee) | recursos | **loop**: exige pausa | P | médio | igual | **Conflito** (R1; sem logotipos, R10) |
| L52 | Partículas, confete, cena 3D | fundo | canvas/WebGL | G | alto | ruim | **Conflito** (R4, R1) |
| L53 | Comparador antes/depois com alça | seção nova | precisa de duas imagens reais | M | baixo | toque na alça | **Conflito** (R4; não há "antes", R10) |

Sobre L48: a passagem também ocorre no logout (`voltarAoLogin` usa `location.replace`), então a tela com dados some em fade. Além disso, o login só aparece depois que o JS roda, e a transição pode capturar uma tela vazia. Precisa de teste antes de decidir.

---

## 3. App / painel

Critério daqui: quem usa todo dia. Nada que se repita a cada troca de mês, nada que atrase a leitura ou a digitação.

### 3.1 Carregamento, números e gráficos

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| A1 | **Gráficos respeitam "menos movimento" e não recomeçam a cada mês** | `features/dashboard.js` | `animation: false` quando `matchMedia` pedir; guardar a instância e usar `chart.update()` em vez de `destroy()` | P | reduz | igual | **Sim** (corrige os problemas 1 e 2) [R1, R3] |
| A2 | **Atualizar sem piscar:** o conteúdo antigo fica esmaecido até o novo chegar | `core/lista.js`, `features/alertas.js` | esqueleto só se a lista estiver vazia; senão `aria-busy`, `inert` e `opacity: .6`; na falha, limpar o estado | M | reduz | evita pulo de tela | **Sim** (R1) |
| A3 | **Espaço reservado no painel** em vez de "R$ 0,00" | `_dashboard.html`, `dashboard.js` | bloco parado (sem brilho, sem loop) até a primeira resposta; remover também no erro | P | nulo | igual | **Sim** [R1, R10] |
| A4 | **Barras de limite se movem quando o valor muda** | `dashboard.js` `itemLimite`, `.progress-fill` | lembrar o % anterior por categoria; nascer nele e ir ao novo com `scaleX`. Não animar na troca de mês | M | baixo | igual | **Sim** (R2) |
| A5 | Barra do onboarding avança de verdade | `_onboarding.html`, `onboarding.js` | uma barra só, atualizada pelo passo | P | nulo | igual | **Sim** [R3] |
| A6 | Marca dos 80% na barra de limite (parada) | `.limite-item__uso` | risco fino em 80% | P | nulo | igual | **Sim** (reforça o aviso) [R2] |
| A7 | Passar o mouse num limite destaca a fatia do gráfico | `dashboard.js` | `setActiveElements` do Chart.js, ponteiro fino | M | baixo | desligado | **Ressalva** (pouco ganho) [R1] |
| A8 | Números do painel que sobem | `.resumo__valor` | `rAF` | P | baixo | igual | **Conflito** (atrasa a leitura e se repete a cada mês; R1) |
| A9 | Minigráfico nos cartões | `.resumo` | SVG montado com `createElementNS` | M | baixo | apertado | **Ressalva** (receitas por dia não vêm na resposta atual; não é movimento) [R10] |
| A10 | Spinner parado vira texto com menos movimento | `.spinner`, `ia.js` | incluir texto "Respondendo…" (visível ou `u-sr-only`) | P | nulo | igual | **Sim** (corrige o problema 6) [R1] |

### 3.2 Retorno de ações (microinterações)

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| A11 | **Aviso do limite na hora de salvar:** "Gasto registrado. Alimentação passou de 80%..." | `features/gastos.js`, `alertas.js`, `core/ui.js` | comparar os ids de alertas antes e depois de `_aposMudanca()`; usar a mensagem que a API já gera; toast mais longo. Manter o começo "Gasto registrado" | M | nulo | toast já fica acima da barra | **Sim** (é o "ver antes de estourar") ; cor âmbar no toast é **Ressalva** (R2) |
| A12 | **Linha recém-salva destacada** por um instante | `lista.js`, `gastos.js`, `receitas.js` | pegar o `id` da resposta, marcar a linha, fundo `--green-soft` que some uma vez. Gasto de outro mês não aparece | M | baixo | ajuda a achar | **Sim** [R1, R3] |
| A13 | Contador de alertas dá um "pulo" quando aumenta | `.alert-badge` | uma animação de `scale`, uma vez | P | nulo | igual | **Sim** [R3] |
| A14 | Botão mostra "Salvo" com visto antes de voltar | `core/dom.js` `comBotaoOcupado` | sem desabilitar nem tirar o foco do próximo lançamento | P | nulo | igual | **Ressalva** (o toast já confirma) [R1] |
| A15 | Erro no próprio campo, como no cadastro | formulários de gasto, receita, recorrência, categoria | reaproveitar o padrão de `marcarCampo` no lugar de "Preencha todos os campos" | M | nulo | teclado não cobre a mensagem | **Sim** (usabilidade) [R1, R8] |
| A16 | Campo treme no erro | campos inválidos | `translateX` curto | P | nulo | igual | **Ressalva** (R1) |
| A17 | "Desfazer" no lugar da confirmação ao excluir gasto | `exclusao.js`, toast | adiar o `DELETE` por alguns segundos; fechar a aba cancela a exclusão; toast precisaria de botão e foco | G | nulo | alvo de toque no toast | **Ressalva** (nunca para categoria ou conta, que apagam em cascata) [R9] |
| A18 | Atualização otimista (a tela muda antes do servidor) | listas | inserir e desfazer na falha | G | nulo | igual | **Conflito** (alertas e totais são calculados no servidor; risco de mostrar dado falso, R1) |
| A19 | Item excluído encolhe e some | `lista.js` | `startViewTransition` ou `element.animate` antes de recarregar; depende de A2 | M | baixo | igual | **Ressalva** (checar `matchMedia`) [R3] |
| A20 | Toque afunda nos itens de navegação e opções | `.nav-item`, `.bottombar__novo`, `.ob-option` | `:active` | P | nulo | **ótimo** | **Sim** [R3] |
| A21 | Confete quando o mês fecha no azul | painel | canvas | M | alto | ruim | **Conflito** (R1, R6) |
| A22 | Onda (ripple) nos botões | `.btn` | JS no ponto do toque | P | baixo | comum em Android | **Ressalva** (já há o afundar) [R1] |

### 3.3 Navegação e transições de tela

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| A23 | Fade cruzado entre telas | `core/ui.js` `mostrarPagina` | `document.startViewTransition`, pulando com menos movimento. Chamar o carregador da página **depois** da troca, senão o foco em `#f-desc` falha | M | baixo | igual | **Ressalva** (o `fadeIn` atual já resolve) [R3] |
| A24 | Modal e fundo escuro saem com fade | `.modal-overlay` | `@starting-style` + `transition-behavior: allow-discrete`; `pointer-events: none` ao fechar | P | baixo | igual | **Sim** [R3] |
| A25 | Menu "Mais" sobe de baixo, como gaveta | `#modal-mais` | alinhar ao rodapé abaixo de 620px | P | baixo | é para o celular | **Sim** [R3] |
| A26 | Passos do onboarding deslizam | `.ob-step` | entrada curta ao trocar | P | baixo | igual | **Sim** (acontece uma vez) [R3] |
| A27 | Indicador que desliza até o item ativo | `.sidebar`, `.bottombar` | `transform` por JS ou anchor positioning | M | baixo | bom na barra inferior | **Ressalva** (o fundo verde já marca) [R3] |
| A28 | Barra do título e do mês fixa ao rolar (desktop) | `.topbar` | `position: sticky`; só acima de 980px | P | nulo | desligada: ocuparia muita altura | **Sim** [R1] |
| A29 | Datas fixas separando os gastos por dia | `gastos-list` | agrupar no `lista.js`, inclusive no "Carregar mais" | G | baixo | útil | **Ressalva** (muda a lista, não só o visual) [R8] |
| A30 | Barra inferior some ao rolar | `.bottombar` | ouvir direção da rolagem | M | baixo | ganha altura | **Conflito** (R9) |
| A31 | Troca de mês com deslize lateral | painel, listas | view transition com direção | M | médio | confunde com gesto de voltar | **Conflito** (repete a cada mês) [R1] |
| A32 | Deslizar o item para editar ou excluir | listas | eventos de toque; botões continuam | G | baixo | só toque | **Ressalva** (R9: botões ficam visíveis) |

### 3.4 Formulários, busca, estados vazios e IA

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| A33 | Termo buscado destacado nos resultados | `gastos.js`, `receitas.js` | dividir o texto e criar `<mark>` com `el()` (R8) | M | baixo | igual | **Sim** [R8] |
| A34 | Requisitos da senha também na troca e na redefinição | `_conta.html`, `redefinir_senha.html` | reaproveitar `auth-regras` | M | nulo | igual | **Sim** (consistência) [R1] |
| A35 | Rótulo flutuante dentro do campo | formulários | só CSS com `:placeholder-shown` | M | nulo | rótulo pequeno | **Conflito** (o cadastro refeito usa rótulo sempre visível; R1) |
| A36 | Estados vazios com botão de ação | `core/dom.js` `emptyState` | "Novo gasto", "Nova categoria", "Limpar busca" | P | nulo | igual | **Sim** [R1, R9] |
| A37 | Ícone do estado vazio se desenha uma vez | `.empty-icon` | `stroke-dasharray` | P | baixo | igual | **Ressalva** (enfeite, R6) |
| A38 | Dica ao tocar no ícone de recorrente | `.tag-recorrente` | `popover` (hoje é `title`, que não aparece no toque) | M | nulo | é o ganho | **Sim** [R1, R6] |
| A39 | Mensagem nova do chat entra suave | `ia.js`, `.chat-msg` | pôr uma classe só na mensagem nova (sem isso, a animação repete ao voltar à tela) | P | baixo | igual | **Sim** [R3] |
| A40 | Resposta da IA digitada letra por letra | `ia.js` | temporizador | M | médio | igual | **Conflito** (atrasa a leitura e inunda o `aria-live`) [R1] |
| A41 | Três pontinhos "digitando" | chat | **loop**: exige pausa | P | baixo | igual | **Conflito** (o spinner já cumpre) [R1] |
| A42 | Esqueleto na análise da IA | `#ia-response` | linhas paradas no lugar do texto | P | nulo | igual | **Ressalva** (sem brilho) [R1] |

### 3.5 Ponteiro

| # | Efeito | Onde | Como fazer | Esf. | Desemp. | Celular | Direção |
|---|---|---|---|---|---|---|---|
| A43 | Botão magnético | "Novo gasto" | `pointermove` | P | baixo | desligado | **Conflito** (alvo que se mexe atrapalha o uso diário; R1) |
| A44 | Spotlight nos cartões | `.chart-card`, `.resumo` | variáveis CSS | P | médio | desligado | **Conflito** (R1) |
| A45 | Tilt 3D nos cartões | `.resumo__item` | `rotateX/Y` | P | médio | desligado | **Conflito** (dificulta ler número; R1) |
| A46 | Borda com brilho | `.chart-card` | gradiente com máscara | M | médio | desligado | **Conflito** (R1, R2) |
| A47 | Cartão levanta no hover | `.chart-card`, `.gasto-item` | `translateY` | P | nulo | não aplica | **Conflito** para cartões do painel (não são clicáveis) [R1] |
| A48 | Cursor personalizado | app | elemento fixo | M | médio | desligado | **Conflito** (R1) |

Os efeitos de ponteiro da landing (L24–L29) também ficam fora daqui pelo mesmo motivo: custam atenção sem entregar informação.

---

## 4. Suporte dos navegadores

Conferido em 07/12/2026.

| Recurso | Situação | Usado em | Fonte |
|---|---|---|---|
| `animation-timeline` (`view()`, `scroll()`) | Baseline desde outubro de 2026: navegadores desatualizados não têm | L1–L9, L14 | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/animation-timeline) |
| `@starting-style` | Baseline desde agosto de 2024 | A24, L47 | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@starting-style) |
| `startViewTransition` (mesma página) | Baseline desde outubro de 2025 | A19, A23 | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Document/startViewTransition) |
| `@view-transition` (entre páginas) | disponibilidade limitada. Fontes secundárias indicam Chrome e Safari, com Firefox previsto para a versão 162 (não confirmado) | L48 | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@view-transition), [kirupa](https://www.kirupa.com/animations/view_transitions_api.htm) |
| `scroll-target-group` | limitada, experimental | L16 | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/scroll-target-group) |
| `scroll-state()` | Chrome e Edge 133+ (direção da rolagem, 144+ segundo fonte secundária); Firefox e Safari não | L20 | [caniuse](https://caniuse.com/mdn-css_at-rules_container_scroll-state_queries) |
| Anchor positioning | suporte parcial em Chrome 125+, Firefox 147+, Safari 26; completo no Safari 27 | L17, A27 | [caniuse](https://caniuse.com/css-anchor-positioning) |
| `interpolate-size` | limitada, experimental | nenhum item depende | [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/interpolate-size) |
| `sibling-index()` | fontes secundárias dizem Baseline em 2026, com divergência sobre o Firefox | L4 (opcional) | [LogRocket](https://blog.logrocket.com/native-css-stagger-sibling-index/) |
| `popover` | Baseline amplamente disponível (desde abril de 2024); algumas partes variam | L22, L47, A38 | [MDN](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover) |

---

## 5. O que eu implementaria primeiro

Todos sem dependência, sem loop e sem mudança em `app/api`, `services` ou `repositories`.

1. **Painel que não pisca nem engana** (A1 + A2 + A3). Corrige problemas que já existem, inclusive o de "menos movimento". Rodar `teste_navegador.py` depois.
2. **Aviso do limite na hora de salvar** (A11). É a promessa do produto aparecendo no momento em que ela vale.
3. **Retorno do que mudou** (A12 + A4). A linha salva se destaca e a barra da categoria anda.
4. **Pacote CSS da landing** (L1 + L2 + L43, com L16 de bônus). Sem JavaScript e sem mudar o HTML. L1 e L2 usam rolagem: são pontuais, mas confira se não soam como a volta do que você tirou (R5).

**Implementado em 07/12/2026** (sem commit): A1, A2, A3, A4, A11, A12, L1, L2 e L43. Resolve os problemas 1, 2, 4, 5 e a metade das barras de limite do 3; os problemas 6, 7 e a barra do onboarding continuam.

- **L16 foi testado e retirado:** no Chrome, `scroll-target-group` marcava "Como funciona" já no topo da página.
- A2 também vale para categorias e recorrentes. A4 anima a largura, não `scaleX`.
- A11 manteve a cor atual do toast (a opção âmbar segue em aberto, R2).
- A11 também avisa ao **editar** um gasto. Para não atribuir ao gasto um alerta nascido antes, abrir "Novo gasto" ou a edição agora busca os alertas de novo.
- Com menos movimento, o realce de A12 fica parado até a lista recarregar.
- Conferido: `ruff`, ESLint, `pytest` (565), `teste_navegador.py` (66, com 2 verificações novas), menos movimento e, para o aviso e o espaço reservado, largura de 390px.

Se sobrar tempo: A15 (erro no campo), A36 (estado vazio com ação), A24 (saída do modal) e L47 (ampliar a captura).

**Eu deixaria de fora:** botão magnético, spotlight, tilt, cursor, contadores e cenas presas. São o que mais aparece nas coleções de efeitos e o que mais contraria R1, R4 e R5.

Se o painel mudar visualmente, refazer as capturas de `docs/img` e as duas da landing (`README.md`, "Página de apresentação").

---

## Fontes

Buscas genéricas, sem dados do projeto. As de blog são secundárias: serviram para levantar ideias e técnicas, não como prova.

**Primárias:** MDN e caniuse (tabela da seção 4); [Chart.js: animações](https://www.chartjs.org/docs/latest/configuration/animations.html); [WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide); [WCAG 2.3.3](https://w3.org/WAI/WCAG21/Understanding/animation-from-interactions); [MDN: `pointer`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/%40media/pointer).

**Técnicas e padrões:** [WebKit: animações por rolagem](https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/) · [Chrome: scrollspy](https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/scrollspy) · [web.dev: entradas animadas](https://web.dev/blog/baseline-entry-animations) · [web.dev: texto dividido](https://web.dev/articles/building/split-text-animations) · [NN/g: esqueletos](https://nngroup.com/articles/skeleton-screens/) · [Smashing: ações perigosas](https://smashingmagazine.com/2024/09/how-manage-dangerous-actions-user-interfaces) · [Frontend Masters: odômetro](https://frontendmasters.com/blog/?p=8762) · [css-tip: borda com brilho](https://css-tip.com/glowing-border/) · [vanilla-tilt](https://npmjs.com/package/vanilla-tilt) · [botão magnético](https://cdn.jsdelivr.net/gh/phucbm/magnetic-button@1.1.0/README.md) · [Grão em CSS](https://empire-ui.com/blog/grain-texture-css)
