/** Categorias: carga, selects, listagem e criação. */

import { API, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado, el, emptyState, render, skeleton } from "../core/dom.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";
import { fmtMoeda } from "../core/format.js";

/** Cache em memória — várias telas precisam da lista e ela muda pouco. */
let _categorias = [];

export const getCategorias = () => _categorias;

export async function carregarCategorias() {
  _categorias = await apiJson(`${API}/categorias/`);
  preencherSelects();
  return _categorias;
}

/** Repopula os três <select> de categoria da aplicação. */
function preencherSelects() {
  for (const id of ["f-cat", "filtro-cat", "edit-cat"]) {
    const select = $(id);
    if (!select) continue;

    const ehFiltro = id === "filtro-cat";
    const anterior = select.value;

    const opcoes = _categorias.map((c) =>
      el("option", { value: c.id, text: `${c.icone} ${c.nome}` }),
    );
    if (ehFiltro) opcoes.unshift(el("option", { value: "", text: "Todas categorias" }));

    render(select, opcoes);

    // Preserva a escolha do usuário quando a categoria ainda existe.
    if (anterior && select.querySelector(`option[value="${anterior}"]`)) {
      select.value = anterior;
    }
  }
}

export async function carregarListaCategorias() {
  const lista = $("cats-list");
  render(lista, skeleton(4));

  try {
    await carregarCategorias();
  } catch (e) {
    falhaAoCarregar(e, "suas categorias");
    render(lista, emptyState("⚠️", "Não foi possível carregar as categorias"));
    return;
  }

  if (!_categorias.length) {
    render(lista, emptyState("🏷️", "Nenhuma categoria cadastrada"));
    return;
  }

  render(lista, _categorias.map(linhaCategoria));
}

function linhaCategoria(cat) {
  return el("div", { class: "gasto-item" },
    el("span", { class: "gasto-icone", text: cat.icone }),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: cat.nome }),
      el("div", {
        class: "gasto-meta",
        style: { color: cat.cor },
        text: cat.limite_mensal > 0 ? `limite: ${fmtMoeda(cat.limite_mensal)}` : "sem limite",
      }),
    ),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-danger btn-sm",
        type:  "button",
        text:  "🗑",
        "aria-label": `Remover categoria ${cat.nome}`,
        data: {
          action: "abrir-exclusao",
          id:     cat.id,
          label:  `${cat.icone} ${cat.nome}`,
          tipo:   "categoria",
        },
      }),
    ),
  );
}

export function abrirModalCategoria() {
  $("mc-nome").value   = "";
  $("mc-icone").value  = "";
  $("mc-limite").value = "";
  abrirModal("modal-cat");
}

export async function salvarCategoria(btn) {
  const payload = {
    nome:          $("mc-nome").value.trim(),
    icone:         $("mc-icone").value || "📦",
    cor:           $("mc-cor").value,
    limite_mensal: parseFloat($("mc-limite").value) || 0,
  };

  if (!payload.nome) { toast("Informe o nome da categoria", true); return; }

  await comBotaoOcupado(btn, "⏳ Salvando...", async () => {
    const resp = await apiFetch(`${API}/categorias/`, {
      method: "POST",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json(), "Erro ao criar categoria"), true);
      return;
    }

    toast("✔ Categoria criada!");
    fecharModal("modal-cat");
    await carregarListaCategorias();
  });
}

export async function excluirCategoria(id) {
  const resp = await apiFetch(`${API}/categorias/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover categoria", true); return; }

  toast("Categoria removida");
  await carregarListaCategorias();
}
