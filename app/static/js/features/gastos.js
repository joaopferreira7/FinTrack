/** Gastos: listagem, criação, edição e exclusão. */

import { API, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado, el, emptyState, render, skeleton } from "../core/dom.js";
import { fmtDate, fmtMoeda, hojeISO } from "../core/format.js";
import { queryPeriodo } from "../core/periodo.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";

const POR_PAGINA = 50;

/* Recarregar o dashboard e os alertas depois de mexer num gasto é
   responsabilidade de quem monta o app, não deste módulo — daí o hook. */
let _aposMudanca = () => {};
export function aoMudarGastos(fn) { _aposMudanca = fn; }

export async function carregarGastos() {
  const lista = $("gastos-list");
  render(lista, skeleton(5));

  const filtroCat = $("filtro-cat")?.value;
  let url = `${API}/gastos/?${queryPeriodo()}&page=1&per_page=${POR_PAGINA}`;
  if (filtroCat) url += `&categoria_id=${filtroCat}`;

  let gastos;
  try {
    gastos = (await apiJson(url)).data || [];
  } catch (e) {
    falhaAoCarregar(e, "seus gastos");
    render(lista, emptyState("⚠️", "Não foi possível carregar os gastos"));
    return;
  }

  if (!gastos.length) {
    render(lista, emptyState("📭", "Nenhum gasto registrado neste período"));
    return;
  }

  render(lista, gastos.map(linhaGasto));
}

function linhaGasto(gasto) {
  return el("div", { class: "gasto-item" },
    el("span", { class: "gasto-icone", text: gasto.categoria?.icone || "📦" }),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: gasto.descricao }),
      el("div", { class: "gasto-meta", text: `${gasto.categoria?.nome || "—"} · ${fmtDate(gasto.data)}` }),
    ),
    el("div", { class: "gasto-valor", text: `− ${fmtMoeda(gasto.valor)}` }),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        text:  "✏",
        "aria-label": `Editar ${gasto.descricao}`,
        data: {
          action:      "abrir-edicao",
          id:          gasto.id,
          descricao:   gasto.descricao,
          valor:       gasto.valor,
          dataGasto:   gasto.data,
          categoriaId: gasto.categoria_id ?? "",
        },
      }),
      el("button", {
        class: "btn btn-danger btn-sm",
        type:  "button",
        text:  "🗑",
        "aria-label": `Remover ${gasto.descricao}`,
        data: { action: "abrir-exclusao", id: gasto.id, label: gasto.descricao, tipo: "gasto" },
      }),
    ),
  );
}

/* ── CRIAÇÃO ───────────────────────────────────────────── */

export function prepararFormulario() {
  const campoData = $("f-data");
  if (campoData && !campoData.value) campoData.value = hojeISO();
}

export async function registrarGasto(btn) {
  const payload = {
    descricao:    $("f-desc").value.trim(),
    valor:        parseFloat($("f-valor").value),
    data:         $("f-data").value,
    categoria_id: parseInt($("f-cat").value, 10),
  };

  if (!payload.descricao || !payload.valor || !payload.categoria_id) {
    toast("Preencha todos os campos", true);
    return;
  }

  await comBotaoOcupado(btn, "⏳ Salvando...", async () => {
    const resp = await apiFetch(`${API}/gastos/`, {
      method: "POST",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json(), "Erro ao salvar"), true);
      return;
    }

    toast("✔ Gasto registrado!");
    $("f-desc").value  = "";
    $("f-valor").value = "";
    $("f-desc").focus();
    await Promise.all([carregarGastos(), _aposMudanca()]);
  });
}

/* ── EDIÇÃO ────────────────────────────────────────────── */

export function abrirEdicao(btn) {
  const { id, descricao, valor, dataGasto, categoriaId } = btn.dataset;
  $("edit-id").value    = id;
  $("edit-desc").value  = descricao;
  $("edit-valor").value = valor;
  $("edit-data").value  = dataGasto;
  $("edit-cat").value   = categoriaId;
  abrirModal("modal-edit");
}

export async function salvarEdicao(btn) {
  const id = $("edit-id").value;
  const payload = {
    descricao:    $("edit-desc").value.trim(),
    valor:        parseFloat($("edit-valor").value),
    data:         $("edit-data").value,
    categoria_id: parseInt($("edit-cat").value, 10),
  };

  await comBotaoOcupado(btn, "⏳ Salvando...", async () => {
    const resp = await apiFetch(`${API}/gastos/${id}`, {
      method: "PUT",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json(), "Erro ao atualizar"), true);
      return;
    }

    toast("✔ Gasto atualizado!");
    fecharModal("modal-edit");
    await Promise.all([carregarGastos(), _aposMudanca()]);
  });
}

/* ── EXCLUSÃO ──────────────────────────────────────────── */

export async function excluirGasto(id) {
  const resp = await apiFetch(`${API}/gastos/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover", true); return; }

  toast("Gasto removido");
  await Promise.all([carregarGastos(), _aposMudanca()]);
}
