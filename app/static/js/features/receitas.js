/** Receitas: listagem, criação, edição, exclusão e exportação. */

import { API, apiFetch, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado, el, icone } from "../core/dom.js";
import { baixarArquivo } from "../core/download.js";
import { fmtDate, fmtMoeda, hojeISO } from "../core/format.js";
import { criarListaPaginada } from "../core/lista.js";
import { queryPeriodo } from "../core/periodo.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";

/* Receita muda o saldo do dashboard — quem monta o app decide o que recarregar. */
let _aposMudanca = () => {};
export function aoMudarReceitas(fn) { _aposMudanca = fn; }

function filtros(q) {
  const params = new URLSearchParams(queryPeriodo());
  if (q) params.set("q", q);
  return params;
}

const lista = criarListaPaginada({
  lista:  "receitas-list",
  rodape: "receitas-rodape",
  busca:  "busca-receitas",
  oQue:   "suas receitas",
  vazio:  "Nenhuma receita registrada neste período",
  linha:  linhaReceita,
  url: (pagina, porPagina, q) => {
    const params = filtros(q);
    params.set("page", pagina);
    params.set("per_page", porPagina);
    return `${API}/receitas/?${params}`;
  },
});

export const carregarReceitas = () => lista.recarregar();
export const ligarBuscaReceitas = () => lista.ligarBusca();

function linhaReceita(receita) {
  return el("div", { class: "gasto-item", data: { item: receita.id } },
    el("span", { class: "gasto-icone" }, icone("carteira")),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: receita.descricao },
        receita.recorrencia_id ? el("span", { class: "tag-recorrente", title: "Lançamento recorrente" }, icone("repetir")) : null,
      ),
      el("div", { class: "gasto-meta", text: fmtDate(receita.data) }),
    ),
    el("div", { class: "gasto-valor receita-valor", text: `+ ${fmtMoeda(receita.valor)}` }),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        icone: "lapis",
        "aria-label": `Editar ${receita.descricao}`,
        data: {
          action:      "abrir-edicao-receita",
          id:          receita.id,
          descricao:   receita.descricao,
          valor:       receita.valor,
          dataReceita: receita.data,
        },
      }),
      el("button", {
        class: "btn btn-ghost btn-sm btn-remover",
        type:  "button",
        icone: "lixeira",
        "aria-label": `Remover ${receita.descricao}`,
        data: { action: "abrir-exclusao", id: receita.id, label: receita.descricao, tipo: "receita" },
      }),
    ),
  );
}

/* ── CRIAÇÃO ───────────────────────────────────────────── */

export function prepararFormulario() {
  const campoData = $("r-data");
  if (campoData && !campoData.value) campoData.value = hojeISO();
}

/** Devolve o registro salvo, ou null (e o aviso) quando a API recusa. */
async function enviar(url, metodo, payload) {
  const resp = await apiFetch(url, { method: metodo, body: JSON.stringify(payload) });
  if (!resp.ok) {
    toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao salvar"), true);
    return null;
  }
  return resp.json().catch(() => ({}));
}

export async function registrarReceita(btn) {
  const payload = {
    descricao: $("r-desc").value.trim(),
    valor:     parseFloat($("r-valor").value),
    data:      $("r-data").value,
  };
  if (!payload.descricao || !payload.valor) {
    toast("Informe a descrição e o valor", true);
    return;
  }

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const salva = await enviar(`${API}/receitas/`, "POST", payload);
    if (!salva) return;
    lista.destacar(salva.id);
    toast("Receita registrada");
    $("r-desc").value  = "";
    $("r-valor").value = "";
    $("r-desc").focus();
    await Promise.all([carregarReceitas(), _aposMudanca()]);
  });
}

/* ── EDIÇÃO ────────────────────────────────────────────── */

export function abrirEdicao(btn) {
  const { id, descricao, valor, dataReceita } = btn.dataset;
  $("edit-r-id").value    = id;
  $("edit-r-desc").value  = descricao;
  $("edit-r-valor").value = valor;
  $("edit-r-data").value  = dataReceita;
  abrirModal("modal-edit-receita");
}

export async function salvarEdicao(btn) {
  const payload = {
    descricao: $("edit-r-desc").value.trim(),
    valor:     parseFloat($("edit-r-valor").value),
    data:      $("edit-r-data").value,
  };
  await comBotaoOcupado(btn, "Salvando…", async () => {
    const id = $("edit-r-id").value;
    if (!await enviar(`${API}/receitas/${id}`, "PUT", payload)) return;
    lista.destacar(id);
    toast("Receita atualizada");
    fecharModal("modal-edit-receita");
    await Promise.all([carregarReceitas(), _aposMudanca()]);
  });
}

/* ── EXCLUSÃO E EXPORTAÇÃO ─────────────────────────────── */

export async function excluirReceita(id) {
  const resp = await apiFetch(`${API}/receitas/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover", true); return; }
  toast("Receita removida");
  await Promise.all([carregarReceitas(), _aposMudanca()]);
}

export async function exportarReceitas(btn) {
  await comBotaoOcupado(btn, "Baixando…", async () => {
    try {
      await baixarArquivo(`${API}/receitas/exportar?${filtros(lista.termo())}`, "receitas.csv");
    } catch (e) {
      falhaAoCarregar(e, "a exportação");
    }
  });
}
