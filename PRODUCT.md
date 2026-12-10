# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Qualquer pessoa que queira controlar o próprio dinheiro, sem um perfil específico. O uso principal é no **fim do mês**, para fazer o balanço.

Público secundário: quem avalia o projeto (recrutadores e professores).

## Product Purpose

O FinTrack é um controle financeiro pessoal que serve para **fechar o mês**: ver o que entrou, o que saiu, o que sobrou e decidir o que mudar no mês seguinte.

Sucesso é a pessoa conseguir esse balanço sem esforço.

## Positioning

O FinTrack quer ser lembrado por ser **simples de usar**.

Os limites por categoria, o aviso aos 80% e 100% e a análise por IA apoiam o balanço; não são o centro.

## Operating Context

- Os gastos e as receitas são digitados à mão. O que se repete todo mês é lançado sozinho (recorrências).
- O balanço é feito por mês de calendário, no fuso `America/Sao_Paulo`.
- Existe uma versão para o navegador do computador e do celular (web responsiva).
- A página de apresentação fica em `/inicio`; o app, em `/`.

## Capabilities and Constraints

Funciona hoje:

- Conta com login, recuperação de senha e onboarding com sugestão de limites.
- Gastos, receitas, recorrências e categorias com limite mensal.
- Painel do mês, com comparação com o mês anterior.
- Alertas de limite, análise mensal e chat por IA (Groq; sem chave configurada, a IA só avisa que não está disponível).
- Exportação em CSV e JSON e exclusão da conta (LGPD, art. 18).

Direção planejada, **que ainda não existe**:

- Importar o extrato do banco por arquivo (CSV/OFX), sem conectar a conta bancária.

Restrições técnicas:

- Cada usuário só acessa os próprios dados.
- CSP `script-src 'self'`: sem script inline nem de CDN, e sem `innerHTML` com dados.
- Frontend em JavaScript puro, sem build.
- A CI exige 100% de cobertura de testes.

Decisão tomada em 09/12/2026, com o design novo:

- A página de apresentação abre com "Pra onde foi seu dinheiro este mês?", alinhada ao balanço do mês.
- O plano Premium é anunciado como "Em breve". Não há cobrança nem recurso pago.

## Brand Commitments

- Nome: FinTrack, escrito em texto (não há arquivo de logotipo).
- Idioma: português do Brasil.
- Voz: calma, clara e confiável. Mensagens sóbrias, sem alarde.

## Evidence on Hand

- Mês de demonstração: `scripts/seed_demo.py` gera `app/static/landing/demo.json`. Há dados só de novembro de 2026.
- Capturas de tela em `docs/img` e `app/static/landing`. `docs/img/ia.png` está desatualizada.
- **Não existem** depoimentos, número de usuários, logotipo, parceiros nem comparativos. Não inventar.

## Product Principles

1. **O balanço do mês vem primeiro.** Entradas, saídas e saldo precisam ser entendidos de imediato.
2. **Simples antes de completo.** Um recurso que complica o fechamento do mês precisa se justificar.
3. **Apoiar a decisão, não alarmar.** Limites, alertas e IA ajudam a escolher o que mudar.
4. **Os dados são da pessoa.** Dá para levar tudo embora e excluir a conta.
5. **Só o que é verdade.** Números de demonstração aparecem como demonstração.

## Accessibility & Inclusion

WCAG nível AA: contraste, uso por teclado e leitor de tela.
