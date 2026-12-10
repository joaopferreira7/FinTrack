/** Categorias: carga, selects, listagem, criação, edição e exclusão. */

import { API, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, aguardarCarga, comBotaoOcupado, el, emptyState, render } from "../core/dom.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";
import { fmtMoeda } from "../core/format.js";

/* Limite, nome e exclusão mudam o dashboard, os alertas e a lista de gastos. */
let _aposMudanca = () => {};
export function aoMudarCategorias(fn) { _aposMudanca = fn; }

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
  aguardarCarga(lista, 4);

  try {
    await carregarCategorias();
  } catch (e) {
    falhaAoCarregar(e, "suas categorias");
    render(lista, emptyState("alerta", "Não foi possível carregar as categorias"));
    return;
  }

  if (!_categorias.length) {
    render(lista, emptyState("etiqueta", "Nenhuma categoria cadastrada"));
    return;
  }

  render(lista, _categorias.map(linhaCategoria));
}

function linhaCategoria(cat) {
  return el("div", { class: "gasto-item" },
    el("span", { class: "gasto-icone", text: cat.icone }),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: cat.nome }),
      // A cor da categoria é escolhida pelo usuário e pode ser clara demais para
      // texto sobre o papel: ela vira uma amostra, e o texto fica na cor padrão.
      el("div", { class: "gasto-meta" },
        el("span", { class: "cat-cor", style: { background: cat.cor }, "aria-hidden": "true" }),
        el("span", { text: cat.limite_mensal > 0 ? `limite: ${fmtMoeda(cat.limite_mensal)}` : "sem limite" }),
      ),
    ),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        icone: "lapis",
        "aria-label": `Editar categoria ${cat.nome}`,
        data: {
          action: "abrir-edicao-categoria",
          id:     cat.id,
          nome:   cat.nome,
          icone:  cat.icone,
          cor:    cat.cor,
          limite: cat.limite_mensal || "",
        },
      }),
      el("button", {
        class: "btn btn-ghost btn-sm btn-remover",
        type:  "button",
        icone: "lixeira",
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

const COR_PADRAO = "#10b981";

/** O mesmo modal cria (sem id) e edita (com id). */
function abrirFormulario({ id = "", nome = "", icone = "", cor = COR_PADRAO, limite = "" } = {}) {
  $("titulo-modal-cat").textContent = id ? "Editar categoria" : "Nova categoria";
  $("mc-id").value     = id;
  $("mc-nome").value   = nome;
  $("mc-icone").value  = icone;
  $("mc-cor").value    = cor;
  $("mc-limite").value = limite;
  abrirModal("modal-cat");
}

export const abrirModalCategoria = () => abrirFormulario();
export const abrirEdicaoCategoria = (btn) => abrirFormulario(btn.dataset);

export async function salvarCategoria(btn) {
  const id = $("mc-id").value;
  const payload = {
    nome:          $("mc-nome").value.trim(),
    icone:         $("mc-icone").value || "📦",
    cor:           $("mc-cor").value,
    limite_mensal: parseFloat($("mc-limite").value) || 0,
  };

  if (!payload.nome) { toast("Informe o nome da categoria", true); return; }

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const resp = await apiFetch(`${API}/categorias/${id}`, {
      method: id ? "PUT" : "POST",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao salvar a categoria"), true);
      return;
    }

    toast(id ? "Categoria atualizada" : "Categoria criada");
    fecharModal("modal-cat");
    await carregarListaCategorias();
    await _aposMudanca();
  });
}

export async function excluirCategoria(id) {
  const resp = await apiFetch(`${API}/categorias/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover categoria", true); return; }

  toast("Categoria removida");
  await carregarListaCategorias();
  await _aposMudanca();
}
