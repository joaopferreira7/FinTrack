---
name: FinTrack
description: Controle financeiro pessoal num visual quente e arredondado (design system "Organic").
colors:
  bg: "#f5ead8"
  bg2: "#fbf7ef"
  bg3: "#ebddc5"
  border: "#e3d6be"
  border-strong: "#c0b6a5"
  field: "#fffdf9"
  field-border: "#8a7f6a"
  text: "#201e1d"
  text-secondary: "#474238"
  muted: "#5c5449"
  terracota: "#c67139"
  acao: "#8c491a"
  acao-hi: "#643312"
  acao-dim: "#ffe1d0"
  green: "#4b5a33"
  green-dim: "#e1eecc"
  green-wash: "#f0fae1"
  green-vivo: "#728157"
  yellow: "#855300"
  yellow-vivo: "#d4922b"
  red: "#a1281a"
  blue: "#2d5a82"
typography:
  display:
    fontFamily: "Caprasimo, Georgia, 'Times New Roman', serif"
    fontWeight: 400
  body:
    fontFamily: "Figtree, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
rounded:
  sm: "12px"
  md: "18px"
  lg: "28px"
  xl: "32px"
  full: "999px"
---

# Design System: FinTrack

## Overview

Quente, arredondado e um pouco brincalhão: fundo creme e areia, terracota nas ações, sálvia no que sobrou, Caprasimo nos títulos sobre Figtree. O desenho veio do Claude Design (dezembro de 2026): landing e tela "Visão geral".

A fonte normativa dos valores do app é `app/static/css/tokens.css`. A landing (`/inicio`) não carrega o CSS do app e repete a paleta em `app/static/landing/landing.css`, com nomes em português.

## Colors

- **Creme** (`bg`): fundo. **Quase branco** (`bg2`): cartões. **Areia** (`bg3`): barra lateral, trilho das barras e blocos da landing.
- **Terracota escuro** (`acao`): botão principal, links e limite estourado. `acao-hi` é o hover e o foco.
- **Terracota** (`terracota`): só preenchimento (gráfico, enfeites, bloco final da landing com letra escura) e o nome gigante da landing, que é decorativo. Não usar como fundo de letra creme: o contraste fica abaixo de 4,5:1.
- **Sálvia** (`green`, `green-dim`, `green-wash`): o que sobrou ou entrou, a leitura do mês e a IA.
- **Âmbar** (`yellow`): categoria a partir de 80% do limite. **Vermelho** (`red`): saldo negativo, erro e exclusão. **Azul** (`blue`): só o alerta informativo.

As cores das categorias são escolhidas pela pessoa e não fazem parte do sistema.

## Typography

- **Caprasimo** nos títulos, nos valores grandes e nos botões. Só existe no peso 400: o app liga `font-synthesis-weight: none` para o navegador não engrossar a letra.
- **Figtree** no texto, nos rótulos e nos campos (400, 500, 600 e 700).
- Escala do app: 12, 13, 15, 16, 18, 24, 32.

## Layout

Barra lateral de 240px em areia e área principal fluida. A Visão geral tem no máximo 1040px e vai de cima para baixo: três cartões (receitas, gastos, sobrou), leitura do mês, limites por categoria, gastos por dia com os últimos lançamentos.

- **Até 980px:** a barra lateral vira um trilho de ícones de 68px.
- **Até 760px:** os cartões do resumo passam a duas colunas, com "Sobrou" na largura toda.
- **Até 620px:** sai a barra lateral e entra a barra inferior, com "Novo gasto" no centro.

## Elevation & Depth

Cartão em repouso não tem sombra nem borda: separa-se pelo tom. Sombra só no que está por cima da página (modais, login, onboarding) e, na landing, na tela do app e nas peças que se soltam dela.

## Shapes

Tudo muito redondo: pílula em botões, campos, itens de menu e barras; 18px em itens de lista; 28px em cartões; 32px em modais. A landing usa folhas de canto muito redondo que cobrem a seção anterior.

## Components

- **Botão principal:** `acao` com letra creme em Caprasimo. **Fantasma:** transparente com borda `border-strong`.
- **Campo:** fundo `field`, borda `field-border` (3:1 sobre o cartão), pílula.
- **Menu:** item ativo é uma pílula escura (`text`) com letra creme. "Novo gasto" fica na barra lateral em todas as telas, menos na Visão geral, que já tem "Registrar gasto" no topo.
- **Limite por categoria:** nome, "**gasto** de limite" e barra de 10px. Dentro do limite, sálvia e sem legenda; a partir de 80%, âmbar com o percentual escrito; acima, terracota escuro com "Acima do limite".
- **Ícones:** um só conjunto de linha (`app/templates/partials/_icones.html`), traço 2,25 no app e 2,75 na landing.

## Motion

Uma curva só, `cubic-bezier(0.22, 1, 0.36, 1)`, com 0,15s, 0,22s e 0,4s. Quem pede menos movimento não recebe animação.

**Exceção, só na landing:** o movimento acompanha a rolagem e sempre diz algo sobre o produto.

- **Cena principal:** a tela real do app sai da frente do nome gigante, endireita, e três peças dela pousam na resposta do FinBot. É o único momento em que algo atravessa a página.
- **Moedas:** a pilha do mês se divide em torres. Barro fosco, terracota para o que saiu e sálvia para o que sobrou, sem brilho.
- **Passagens:** a folha escura cobre a cena das moedas, a clara cobre a escura, e a chamada final cresce até a largura da tela.
- **Texto:** as dores acendem linha a linha e os benefícios clareiam ao entrar. O texto nunca depende da animação para existir.

Tudo em CSS, sem JavaScript. Com menos movimento, ou sem suporte do navegador, a página fica parada e completa.

## Do's and Don'ts

- **Do** usar os tokens de `tokens.css`; não declarar cor, espaçamento ou raio à mão.
- **Do** escrever o estado em texto, além de pintar.
- **Do** respeitar o WCAG AA: 4,5:1 em texto, 3:1 em bordas de controle, foco visível.
- **Don't** usar degradê decorativo ou emoji como ícone da interface. O emoji de uma categoria é dado da pessoa.
- **Don't** usar cantos retos nem apertar os elementos: as formas redondas precisam de respiro.
- **Don't** publicar plano, preço, depoimento ou número que ainda não existe.

## Pendências de acessibilidade

O alerta já lido usa 45% de opacidade e a recorrência pausada, 50%: o texto fica abaixo de 4,5:1.
