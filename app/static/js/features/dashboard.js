/** Dashboard: indicadores, gráficos e uso dos limites. */

import { API, apiJson } from "../core/api.js";
import { $, el, render } from "../core/dom.js";
import { fmtMoeda, fmtNum } from "../core/format.js";
import { getAno, getMes, queryPeriodo } from "../core/periodo.js";
import { falhaAoCarregar } from "../core/ui.js";

/* As cores do Chart.js vêm dos mesmos tokens do CSS: mudar o tema em
   tokens.css passa a valer para os gráficos, sem hex duplicado aqui. */
const token = (nome) =>
  getComputedStyle(document.documentElement).getPropertyValue(nome).trim();

let chartLinha = null;
let chartPizza = null;

const LIMITE_CRITICO = 100;
const LIMITE_AVISO   = 80;

export async function carregarDashboard() {
  let dados;
  try {
    dados = await apiJson(`${API}/dashboard/?${queryPeriodo()}`);
  } catch (e) {
    falhaAoCarregar(e, "o dashboard");
    return;
  }

  renderIndicadores(dados);
  renderGraficoLinha(dados.por_dia);
  renderGraficoPizza(dados.por_categoria);
  renderTabelaLimites(dados.por_categoria);
}

function renderIndicadores(d) {
  $("d-total").textContent   = fmtMoeda(d.total_mes);
  $("d-receitas").textContent = fmtMoeda(d.receitas_mes);
  renderSaldo(d);
  renderVariacao($("d-var-gastos"),   d.variacao_pct?.gastos,   { subirEhBom: false });
  renderVariacao($("d-var-receitas"), d.variacao_pct?.receitas, { subirEhBom: true });
  $("d-qtd").textContent     = `${d.quantidade_gastos} ${d.quantidade_gastos === 1 ? "transação" : "transações"}`;
  $("d-alertas").textContent = d.alertas_pendentes;

  atualizarBadgeAlertas(d.alertas_pendentes);

  const maior = d.por_categoria.length
    ? d.por_categoria.reduce((a, b) => (a.total > b.total ? a : b))
    : null;

  $("d-maior-cat").textContent = maior ? `${maior.categoria.icone} ${maior.categoria.nome}` : "—";
  $("d-maior-val").textContent = maior
    ? `${fmtMoeda(maior.total)} · ${percentualDoTotal(maior.total, d.total_mes)}`
    : "sem gastos no período";

  $("d-estourados").textContent =
    d.por_categoria.filter((c) => c.uso_limite_pct >= LIMITE_CRITICO).length;
}

function renderSaldo(d) {
  const negativo = d.saldo < 0;
  const valor = $("d-saldo");
  valor.textContent = fmtMoeda(d.saldo);
  valor.classList.toggle("green", !negativo);
  valor.classList.toggle("red", negativo);
  $("d-saldo-card").classList.toggle("green", !negativo);
  $("d-saldo-card").classList.toggle("red", negativo);

  $("d-saldo-sub").textContent = !d.receitas_mes
    ? "registre suas receitas para ver o saldo"
    : negativo ? "gastou mais do que entrou" : "sobrou neste mês";
}

/**
 * "▲ 12% vs mês anterior". Para gastos, subir é ruim (vermelho); para
 * receitas, é bom (verde). Sem mês anterior a API manda null.
 */
function renderVariacao(alvo, pct, { subirEhBom }) {
  if (!alvo) return;
  alvo.classList.remove("variacao--boa", "variacao--ruim");
  if (pct == null) {
    alvo.textContent = "sem dados do mês anterior";
    return;
  }
  if (pct === 0) {
    alvo.textContent = "= igual ao mês anterior";
    return;
  }
  const subiu = pct > 0;
  alvo.textContent = `${subiu ? "▲" : "▼"} ${fmtPct(Math.abs(pct))} vs mês anterior`;
  alvo.classList.add(subiu === subirEhBom ? "variacao--boa" : "variacao--ruim");
}

const fmtPct = (n) => `${n.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;

/**
 * O percentual do total gasto no mês. O código antigo lia `maior.percentual`,
 * campo que a API nunca devolveu — o cartão exibia "(0%)" para todo mundo.
 */
function percentualDoTotal(valor, total) {
  if (!total) return "0%";
  return `${((valor / total) * 100).toFixed(0)}% do mês`;
}

export function atualizarBadgeAlertas(quantidade) {
  // A sidebar e o botão "Mais" do celular mostram a mesma contagem.
  for (const id of ["badge-alertas", "badge-alertas-mais"]) {
    const badge = $(id);
    if (!badge) continue;
    badge.textContent = quantidade;
    badge.classList.toggle("u-hidden", quantidade === 0);
  }
}

/* ── GRÁFICOS ──────────────────────────────────────────── */

const eixos = () => ({
  grid:  { color: token("--border") },
  ticks: { color: token("--muted") },
});

function renderGraficoLinha(dados) {
  const canvas = $("chart-linha");
  if (!canvas) return;

  chartLinha?.destroy();
  chartLinha = new Chart(canvas.getContext("2d"), {
    type: "line",
    data: {
      labels: dados.map((d) => d.data.slice(8)),
      datasets: [{
        label:                "Gastos",
        data:                 dados.map((d) => d.total),
        borderColor:          token("--green-vivo"),
        backgroundColor:      token("--chart-fill"),
        fill:                 true,
        // Monótona: a curva suaviza sem descer abaixo dos valores reais.
        cubicInterpolationMode: "monotone",
        pointBackgroundColor: token("--green-vivo"),
        pointRadius:          4,
        pointHoverRadius:     6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend:  { display: false },
        tooltip: { callbacks: { label: (ctx) => fmtMoeda(ctx.parsed.y) } },
      },
      scales: {
        x: eixos(),
        y: { ...eixos(), ticks: { color: token("--muted"), callback: (v) => `R$ ${fmtNum(v)}` } },
      },
    },
  });
}

function renderGraficoPizza(dados) {
  const canvas = $("chart-pizza");
  if (!canvas) return;

  chartPizza?.destroy();
  if (!dados.length) return;

  chartPizza = new Chart(canvas.getContext("2d"), {
    type: "doughnut",
    data: {
      labels: dados.map((d) => d.categoria.nome),
      datasets: [{
        data:            dados.map((d) => d.total),
        backgroundColor: dados.map((d) => d.categoria.cor),
        // A fatia ganha uma borda da cor do cartão: separa categorias de tons parecidos.
        borderColor:     token("--bg-card"),
        borderWidth:     2,
        hoverOffset:     8,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "65%",
      plugins: {
        legend:  { position: "right", labels: { color: token("--text"), font: { size: 12 }, padding: 16 } },
        tooltip: { callbacks: { label: (ctx) => `${ctx.label}: ${fmtMoeda(ctx.parsed)}` } },
      },
    },
  });
}

/* ── TABELA DE LIMITES ─────────────────────────────────── */

/* Texto usa a cor segura sobre o papel; a barra usa a versão viva. */
function coresDoUso(pct) {
  if (pct >= LIMITE_CRITICO) return { texto: "var(--red)",    barra: "var(--red-vivo)" };
  if (pct >= LIMITE_AVISO)   return { texto: "var(--yellow)", barra: "var(--yellow-vivo)" };
  return { texto: "var(--green)", barra: "var(--green-vivo)" };
}

function renderTabelaLimites(dados) {
  const corpo = $("cat-limits-body");
  if (!corpo) return;

  if (!dados.length) {
    render(corpo, el("tr", {},
      el("td", { colspan: "4", class: "empty", text: "Sem gastos neste período" }),
    ));
    return;
  }

  render(corpo, dados.map(linhaLimite));
}

function linhaLimite(item) {
  const temLimite = item.limite_mensal > 0;
  const pct       = Math.min(item.uso_limite_pct, 100);
  const cor       = coresDoUso(item.uso_limite_pct);

  const celulaUso = el("td", { class: "cat-uso" });
  if (temLimite) {
    celulaUso.append(
      el("span", { class: "u-sm", style: { color: cor.texto }, text: `${item.uso_limite_pct}%` }),
      el("div", { class: "progress-bar" },
        el("div", { class: "progress-fill", style: { width: `${pct}%`, background: cor.barra } }),
      ),
    );
  } else {
    celulaUso.append(el("span", { class: "u-muted u-sm", text: "sem limite" }));
  }

  return el("tr", { class: "cat-row" },
    el("td", { text: `${item.categoria.icone} ${item.categoria.nome}` }),
    el("td", { class: "cat-valor", text: fmtMoeda(item.total) }),
    el("td", { class: "u-muted", text: temLimite ? fmtMoeda(item.limite_mensal) : "—" }),
    celulaUso,
  );
}

/** Período atual, para os módulos que montam payloads da IA. */
export const periodoAtual = () => ({ mes: getMes(), ano: getAno() });
