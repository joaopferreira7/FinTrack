/** Painel: resumo do mês, limites, últimos gastos e gráficos. */

import { API, apiJson } from "../core/api.js";
import { $, el, render } from "../core/dom.js";
import { fmtDate, fmtMesAno, fmtMoeda, fmtNum } from "../core/format.js";
import { getAno, getMes, queryPeriodo } from "../core/periodo.js";
import { falhaAoCarregar } from "../core/ui.js";

/* As cores do Chart.js vêm dos mesmos tokens do CSS: mudar o tema em
   tokens.css passa a valer para os gráficos, sem hex duplicado aqui. */
const token = (nome) =>
  getComputedStyle(document.documentElement).getPropertyValue(nome).trim();

let chartDias = null;
let chartPizza = null;

const LIMITE_CRITICO = 100;
const LIMITE_AVISO   = 80;

const ULTIMOS = 7;

// Trocar de mês depressa não pode deixar a resposta antiga vencer a nova.
let geracao = 0;

export async function carregarDashboard() {
  const minha = ++geracao;
  const mes = getMes();
  const ano = getAno();

  let dados, ultimos;
  try {
    dados = await apiJson(`${API}/dashboard/?${queryPeriodo()}`);
    // Em sequência: o resumo lança as recorrências pendentes antes da lista.
    ultimos = await apiJson(`${API}/gastos/?${queryPeriodo()}&per_page=${ULTIMOS}`);
  } catch (e) {
    falhaAoCarregar(e, "o painel");
    return;
  }
  if (minha !== geracao) return;

  renderResumo(dados, mes, ano);
  atualizarBadgeAlertas(dados.alertas_pendentes);

  const vazio = dados.quantidade_gastos === 0;
  $("d-vazio").classList.toggle("u-hidden", !vazio);
  $("d-detalhes").classList.toggle("u-hidden", vazio);
  $("d-vazio-titulo").textContent = `Nenhum gasto em ${fmtMesAno(mes, ano)}`;
  if (vazio) return;

  renderLimites(dados);
  renderUltimos(ultimos.data);
  renderGraficoDias(dados.por_dia, mes, ano);
  renderGraficoPizza(dados.por_categoria);
}

function renderResumo(d, mes, ano) {
  $("d-total").textContent    = fmtMoeda(d.total_mes);
  $("d-receitas").textContent = fmtMoeda(d.receitas_mes);
  $("d-qtd").textContent      = `${d.quantidade_gastos} ${d.quantidade_gastos === 1 ? "lançamento" : "lançamentos"}`;
  renderSaldo(d);

  const base = periodoComparado(d.comparacao_ate_dia, mes, ano);
  renderVariacao($("d-var-gastos"),   d.variacao_pct?.gastos,   { subirEhBom: false, base });
  renderVariacao($("d-var-receitas"), d.variacao_pct?.receitas, { subirEhBom: true, base });
}

function renderSaldo(d) {
  const negativo = d.saldo < 0;
  const valor = $("d-saldo");
  valor.textContent = fmtMoeda(d.saldo);
  valor.classList.toggle("resumo__valor--sobra", d.saldo > 0);
  valor.classList.toggle("resumo__valor--falta", negativo);

  $("d-saldo-sub").textContent = !d.receitas_mes
    ? "registre suas receitas para ver o saldo"
    : negativo ? "gastou mais do que entrou" : "sobrou neste mês";
}

/** "1–6 de out." quando o mês atual está em andamento; null para meses completos. */
function periodoComparado(ateDia, mes, ano) {
  if (!ateDia) return null;
  const anterior = new Date(ano, mes - 2, 1).toLocaleDateString("pt-BR", { month: "short" });
  const ultimo = Math.min(ateDia, new Date(ano, mes - 1, 0).getDate());
  return `${ultimo > 1 ? `1–${ultimo}` : "1"} de ${anterior}`;
}

/**
 * "▲ 12% vs 1–6 de out.". Para gastos, subir é ruim (vermelho); para
 * receitas, é bom (verde). Sem base de comparação a API manda null.
 */
function renderVariacao(alvo, pct, { subirEhBom, base }) {
  alvo.classList.remove("variacao--boa", "variacao--ruim");
  if (pct == null) {
    alvo.textContent = base ? `sem dados de ${base}` : "sem dados do mês anterior";
    return;
  }
  if (pct === 0) {
    alvo.textContent = base ? `igual a ${base}` : "igual ao mês anterior";
    return;
  }
  const subiu = pct > 0;
  alvo.textContent = `${subiu ? "▲" : "▼"} ${fmtPct(Math.abs(pct))} vs ${base || "mês anterior"}`;
  alvo.classList.add(subiu === subirEhBom ? "variacao--boa" : "variacao--ruim");
}

const fmtPct = (n) => `${n.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;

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

/**
 * Um valor para cada dia, inclusive os sem gasto. No mês em andamento o eixo
 * para em hoje (ou no último lançamento futuro): zeros adiante pareceriam
 * dias sem gastar.
 */
function serieDiaria(porDia, mes, ano) {
  const totais = new Map(porDia.map((d) => [Number(d.data.slice(8)), d.total]));
  const hoje = new Date();
  const emAndamento = ano === hoje.getFullYear() && mes === hoje.getMonth() + 1;
  const ultimo = emAndamento
    ? Math.max(hoje.getDate(), ...totais.keys())
    : new Date(ano, mes, 0).getDate();
  return Array.from({ length: ultimo }, (_, i) => ({ dia: i + 1, total: totais.get(i + 1) || 0 }));
}

function renderGraficoDias(porDia, mes, ano) {
  const canvas = $("chart-linha");
  if (!canvas) return;

  const serie = serieDiaria(porDia, mes, ano);
  chartDias?.destroy();
  chartDias = new Chart(canvas.getContext("2d"), {
    type: "bar",
    data: {
      labels: serie.map((d) => d.dia),
      datasets: [{
        label:           "Gastos",
        data:            serie.map((d) => d.total),
        backgroundColor: token("--green"),
        borderRadius:    2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend:  { display: false },
        tooltip: { callbacks: {
          title: (itens) => `Dia ${itens[0].label}`,
          label: (ctx) => fmtMoeda(ctx.parsed.y),
        } },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: token("--muted"), maxRotation: 0, autoSkipPadding: 8 } },
        y: { ...eixos(), ticks: { color: token("--muted"), callback: (v) => `R$ ${fmtNum(v)}` } },
      },
    },
  });
}

function renderGraficoPizza(dados) {
  const canvas = $("chart-pizza");
  if (!canvas) return;

  chartPizza?.destroy();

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

/* ── LIMITES E ÚLTIMOS GASTOS ──────────────────────────── */

/* Texto usa a cor segura sobre o papel; a barra usa a versão viva. */
function coresDoUso(pct) {
  if (pct >= LIMITE_CRITICO) return { texto: "var(--red)",    barra: "var(--red-vivo)" };
  if (pct >= LIMITE_AVISO)   return { texto: "var(--yellow)", barra: "var(--yellow-vivo)" };
  return { texto: "var(--muted)", barra: "var(--green-vivo)" };
}

/** Quem tem limite vem primeiro, do mais usado ao menos usado. */
const porUrgencia = (a, b) =>
  (b.limite_mensal > 0) - (a.limite_mensal > 0)
  || b.uso_limite_pct - a.uso_limite_pct
  || b.total - a.total;

function renderLimites(d) {
  const comLimite = d.por_categoria.filter((c) => c.limite_mensal > 0);
  const estourados = comLimite.filter((c) => c.uso_limite_pct >= LIMITE_CRITICO).length;

  const nota = $("d-estourados");
  nota.textContent = !comLimite.length
    ? "Nenhuma categoria com gasto tem limite definido."
    : estourados === 0 ? "Nenhuma categoria acima do limite."
    : estourados === 1 ? "1 categoria acima do limite."
    : `${estourados} categorias acima do limite.`;
  nota.classList.toggle("bloco-nota--alerta", estourados > 0);

  render($("d-limites"), [...d.por_categoria].sort(porUrgencia).map(itemLimite));

  const alertas = $("d-alertas-link");
  alertas.textContent = d.alertas_pendentes === 1
    ? "Ver 1 alerta não lido"
    : `Ver ${d.alertas_pendentes} alertas não lidos`;
  alertas.classList.toggle("u-hidden", d.alertas_pendentes === 0);
}

function itemLimite(item) {
  const temLimite = item.limite_mensal > 0;
  const cor = coresDoUso(item.uso_limite_pct);

  return el("li", { class: "limite-item" },
    el("div", { class: "limite-item__topo" },
      el("span", { class: "limite-item__nome", text: `${item.categoria.icone} ${item.categoria.nome}` }),
      el("span", { class: "limite-item__valor", text: temLimite
        ? `${fmtMoeda(item.total)} de ${fmtMoeda(item.limite_mensal)}`
        : `${fmtMoeda(item.total)} · sem limite` }),
    ),
    temLimite ? el("div", { class: "limite-item__uso" },
      el("div", { class: "progress-bar" },
        el("div", { class: "progress-fill",
          style: { width: `${Math.min(item.uso_limite_pct, 100)}%`, background: cor.barra } }),
      ),
      el("span", { class: "limite-item__pct", style: { color: cor.texto }, text: fmtPct(item.uso_limite_pct) }),
    ) : null,
  );
}

function renderUltimos(gastos) {
  render($("d-ultimos"), gastos.map((g) =>
    el("li", { class: "ultimo-item" },
      el("span", { class: "ultimo-item__icone", "aria-hidden": "true", text: g.categoria?.icone || "📦" }),
      el("div", { class: "ultimo-item__info" },
        el("div", { class: "ultimo-item__desc", text: g.descricao }),
        el("div", { class: "ultimo-item__meta", text: `${g.categoria?.nome || "—"} · ${fmtDate(g.data)}` }),
      ),
      el("span", { class: "ultimo-item__valor", text: `− ${fmtMoeda(g.valor)}` }),
    ),
  ));
}

/** Período atual, para os módulos que montam payloads da IA. */
export const periodoAtual = () => ({ mes: getMes(), ano: getAno() });
