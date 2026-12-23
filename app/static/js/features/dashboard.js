/** Visão geral: resumo do mês, leitura, limites, gastos por dia e últimos lançamentos. */

import { API, apiJson } from "../core/api.js";
import { $, el, menosMovimento, render } from "../core/dom.js";
import { fmtDate, fmtMesAno, fmtMoeda, fmtNum } from "../core/format.js";
import { getAno, getMes, queryPeriodo } from "../core/periodo.js";
import { falhaAoCarregar } from "../core/ui.js";

/* As cores do Chart.js vêm dos mesmos tokens do CSS: mudar o tema em
   tokens.css passa a valer para os gráficos, sem hex duplicado aqui. */
const token = (nome) =>
  getComputedStyle(document.documentElement).getPropertyValue(nome).trim();

let chartDias = null;

const LIMITE_CRITICO = 100;
const LIMITE_AVISO   = 80;

const ULTIMOS = 4;

// Uso (%) que a pessoa viu por último em cada mês: é de onde cada barra parte.
const usoVisto = new Map();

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
    if (minha === geracao) encerrarEspera();
    return;
  }
  if (minha !== geracao) return;

  encerrarEspera();
  renderResumo(dados, mes, ano);
  atualizarBadgeAlertas(dados.alertas_pendentes);

  const vazio = dados.quantidade_gastos === 0;
  $("d-vazio").classList.toggle("u-hidden", !vazio);
  $("d-detalhes").classList.toggle("u-hidden", vazio);
  $("d-vazio-titulo").textContent = `Nenhum gasto em ${fmtMesAno(mes, ano)}`;
  const periodo = `${ano}-${mes}`;
  if (vazio) {
    if (painelNaTela()) usoVisto.set(periodo, new Map());
    return;
  }

  renderLeitura(dados);
  renderLimites(dados, periodo);
  renderUltimos(ultimos.data);
  renderGraficoDias(dados.por_dia, mes, ano);
}

/** Fim do espaço reservado da primeira carga. Sem dados fica um traço, nunca "R$ 0,00". */
function encerrarEspera() {
  const resumo = $("d-resumo");
  resumo.classList.remove("resumo--carregando");
  resumo.removeAttribute("aria-busy");
}

const painelNaTela = () => $("page-dashboard").classList.contains("active");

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
  valor.classList.toggle("resumo__valor--falta", negativo);

  $("d-saldo-rotulo").textContent = negativo ? "Faltou este mês" : "Sobrou este mês";
  $("d-saldo-sub").textContent = !d.receitas_mes
    ? "registre suas receitas para ver o saldo"
    : negativo ? "gastou mais do que entrou" : "receitas − gastos";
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

/** Cria o gráfico na primeira vez; depois só troca os dados, sem redesenhar do zero. */
function desenhar(grafico, canvas, config) {
  if (!grafico) {
    Chart.defaults.font.family = token("--sans");
    if (menosMovimento()) config.options.animation = false;
    return new Chart(canvas.getContext("2d"), config);
  }
  grafico.data.labels = config.data.labels;
  Object.assign(grafico.data.datasets[0], config.data.datasets[0]);
  grafico.update(menosMovimento() ? "none" : undefined);
  return grafico;
}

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
  chartDias = desenhar(chartDias, canvas, {
    type: "bar",
    data: {
      labels: serie.map((d) => d.dia),
      datasets: [{
        label:           "Gastos",
        data:            serie.map((d) => d.total),
        backgroundColor: token("--terracota"),
        borderRadius:    10,
        maxBarThickness: 64,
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
        x: {
          grid:   { display: false },
          border: { display: false },
          ticks:  { color: token("--muted"), maxRotation: 0, autoSkipPadding: 8 },
        },
        y: {
          grid:   { color: token("--border") },
          border: { display: false },
          ticks:  { color: token("--muted"), maxTicksLimit: 4, callback: (v) => `R$ ${fmtNum(v)}` },
        },
      },
    },
  });
}

/* ── LIMITES E ÚLTIMOS GASTOS ──────────────────────────── */

/* Dentro do limite a barra é sálvia e não precisa de legenda; perto ou acima
   dele, a cor muda e o estado também é escrito. */
function estadoDoUso(pct) {
  if (pct >= LIMITE_CRITICO) return { rotulo: "Acima do limite", texto: "var(--acao)", barra: "var(--acao)" };
  if (pct >= LIMITE_AVISO) {
    return { rotulo: `${fmtPct(pct)} do limite`, texto: "var(--yellow)", barra: "var(--yellow-vivo)" };
  }
  return { rotulo: null, barra: "var(--green-vivo)" };
}

/** Uma ou duas frases sobre o mês, tiradas dos próprios números. */
function renderLeitura(d) {
  const nome = (c) => c.categoria.nome;
  const excesso = (c) => c.total - c.limite_mensal;
  const comLimite = d.por_categoria.filter((c) => c.limite_mensal > 0);
  const estouradas = comLimite
    .filter((c) => c.total > c.limite_mensal)
    .sort((a, b) => excesso(b) - excesso(a));
  const quase = comLimite
    .filter((c) => c.total <= c.limite_mensal && c.uso_limite_pct >= LIMITE_AVISO)
    .sort((a, b) => b.uso_limite_pct - a.uso_limite_pct);

  const frases = [];
  if (estouradas.length) {
    frases.push(`${nome(estouradas[0])} passou ${fmtMoeda(excesso(estouradas[0]))} do limite.`);
  } else if (quase.length) {
    frases.push(`${nome(quase[0])} já usou ${fmtPct(quase[0].uso_limite_pct)} do limite.`);
  } else if (comLimite.length) {
    frases.push("Nenhuma categoria chegou perto do limite.");
  }

  const [maior] = [...d.por_categoria].sort((a, b) => b.total - a.total);
  if (maior && d.total_mes > 0) {
    const parte = Math.round((maior.total / d.total_mes) * 100);
    frases.push(`${nome(maior)} é ${parte}% dos seus gastos no mês.`);
  }
  $("d-leitura").textContent = frases.join(" ");
}

/** Quem tem limite vem primeiro, do mais usado ao menos usado. */
const porUrgencia = (a, b) =>
  (b.limite_mensal > 0) - (a.limite_mensal > 0)
  || b.uso_limite_pct - a.uso_limite_pct
  || b.total - a.total;

function renderLimites(d, periodo) {
  const comLimite = d.por_categoria.filter((c) => c.limite_mensal > 0);
  const estourados = comLimite.filter((c) => c.uso_limite_pct >= LIMITE_CRITICO).length;

  const nota = $("d-estourados");
  nota.textContent = !comLimite.length
    ? "Nenhuma categoria com gasto tem limite definido."
    : estourados === 0 ? "Nenhuma categoria acima do limite."
    : estourados === 1 ? "1 categoria acima do limite."
    : `${estourados} categorias acima do limite.`;
  nota.classList.toggle("bloco-nota--alerta", estourados > 0);

  moverBarras(d.por_categoria, periodo);

  const alertas = $("d-alertas-link");
  alertas.textContent = d.alertas_pendentes === 1
    ? "Ver 1 alerta não lido"
    : `Ver ${d.alertas_pendentes} alertas não lidos`;
  alertas.classList.toggle("u-hidden", d.alertas_pendentes === 0);
}

/**
 * A barra anda do valor visto por último até o atual. Com o painel escondido
 * (gasto salvo em outra tela) ela fica no valor antigo, para andar quando a
 * pessoa voltar. Na primeira vez de um mês já nasce no lugar.
 */
function moverBarras(porCategoria, periodo) {
  const vistos = usoVisto.get(periodo);
  const itens = [...porCategoria].sort(porUrgencia);
  const lista = $("d-limites");

  render(lista, itens.map((c) =>
    itemLimite(c, vistos ? vistos.get(c.categoria.id) ?? 0 : c.uso_limite_pct)));
  if (!painelNaTela()) return;

  void lista.offsetWidth;   // fixa o ponto de partida antes de mudar a largura
  for (const barra of lista.querySelectorAll(".progress-fill")) {
    barra.style.width = `${barra.dataset.ate}%`;
  }
  usoVisto.set(periodo, new Map(itens.map((c) => [c.categoria.id, c.uso_limite_pct])));
}

function itemLimite(item, partida) {
  const temLimite = item.limite_mensal > 0;
  const estado = estadoDoUso(item.uso_limite_pct);

  return el("li", { class: "limite-item" },
    el("div", { class: "limite-item__topo" },
      el("span", { class: "limite-item__nome", text: `${item.categoria.icone} ${item.categoria.nome}` }),
      el("span", { class: "limite-item__valor" },
        el("strong", { text: fmtMoeda(item.total) }),
        temLimite ? ` de ${fmtMoeda(item.limite_mensal)}` : " · sem limite",
      ),
    ),
    temLimite ? el("div", { class: "progress-bar" },
      el("div", { class: "progress-fill",
        data:  { ate: Math.min(item.uso_limite_pct, 100) },
        style: { width: `${Math.min(partida, 100)}%`, background: estado.barra } }),
    ) : null,
    temLimite && estado.rotulo
      ? el("p", { class: "limite-item__estado", style: { color: estado.texto }, text: estado.rotulo })
      : null,
  );
}

function renderUltimos(gastos) {
  render($("d-ultimos"), gastos.map((g) =>
    el("li", { class: "ultimo-item" },
      el("div", { class: "ultimo-item__info" },
        el("div", { class: "ultimo-item__desc", text: g.descricao }),
        el("div", { class: "ultimo-item__meta", text: `${g.categoria?.nome || "—"} · ${fmtDate(g.data)}` }),
      ),
      el("span", { class: "ultimo-item__valor", text: fmtMoeda(g.valor) }),
    ),
  ));
}

/** Período atual, para os módulos que montam payloads da IA. */
export const periodoAtual = () => ({ mes: getMes(), ano: getAno() });
