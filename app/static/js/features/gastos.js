/** Gastos: listagem, criação, edição e exclusão. */

import { API, apiFetch, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado, el, icone } from "../core/dom.js";
import { baixarArquivo } from "../core/download.js";
import { fmtDate, fmtMoeda, hojeISO } from "../core/format.js";
import { criarListaPaginada } from "../core/lista.js";
import { queryPeriodo } from "../core/periodo.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";

/* Recarregar o dashboard e os alertas depois de mexer num gasto é
   responsabilidade de quem monta o app, não deste módulo — daí o hook. */
let _aposMudanca = () => {};
export function aoMudarGastos(fn) { _aposMudanca = fn; }

/** Filtros da tela (mês, categoria e busca), sem a paginação. */
function filtros(q) {
  const params = new URLSearchParams(queryPeriodo());
  const categoria = $("filtro-cat")?.value;
  if (categoria) params.set("categoria_id", categoria);
  if (q) params.set("q", q);
  return params;
}

const lista = criarListaPaginada({
  lista:  "gastos-list",
  rodape: "gastos-rodape",
  busca:  "busca-gastos",
  oQue:   "seus gastos",
  vazio:  "Nenhum gasto registrado neste período",
  linha:  linhaGasto,
  url: (pagina, porPagina, q) => {
    const params = filtros(q);
    params.set("page", pagina);
    params.set("per_page", porPagina);
    return `${API}/gastos/?${params}`;
  },
});

export const carregarGastos = () => lista.recarregar();
export const ligarBuscaGastos = () => lista.ligarBusca();

export async function exportarGastos(btn) {
  await comBotaoOcupado(btn, "Baixando…", async () => {
    try {
      await baixarArquivo(`${API}/gastos/exportar?${filtros(lista.termo())}`, "gastos.csv");
    } catch (e) {
      falhaAoCarregar(e, "a exportação");
    }
  });
}

function linhaGasto(gasto) {
  return el("div", { class: "gasto-item", data: { item: gasto.id } },
    el("span", { class: "gasto-icone", text: gasto.categoria?.icone || "📦" }),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: gasto.descricao },
        gasto.recorrencia_id ? el("span", { class: "tag-recorrente", title: "Lançamento recorrente" }, icone("repetir")) : null,
      ),
      el("div", { class: "gasto-meta", text: `${gasto.categoria?.nome || "—"} · ${fmtDate(gasto.data)}` }),
    ),
    el("div", { class: "gasto-valor", text: `− ${fmtMoeda(gasto.valor)}` }),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        icone: "lapis",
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
        class: "btn btn-ghost btn-sm btn-remover",
        type:  "button",
        icone: "lixeira",
        "aria-label": `Remover ${gasto.descricao}`,
        data: { action: "abrir-exclusao", id: gasto.id, label: gasto.descricao, tipo: "gasto" },
      }),
    ),
  );
}

const TEMPO_DO_AVISO_MS = 7000;

/** O gasto cruzou um limite: o alerta que a API gerou aparece junto da confirmação. */
function avisarLimite(confirmacao, novos) {
  if (!novos?.length) return;
  const alerta = novos.find((a) => a.tipo === "critico") || novos[0];
  toast(`${confirmacao}. ${alerta.mensagem}`, false, TEMPO_DO_AVISO_MS);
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

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const resp = await apiFetch(`${API}/gastos/`, {
      method: "POST",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao salvar"), true);
      return;
    }

    const salvo = await resp.json().catch(() => ({}));
    toast("Gasto registrado");
    $("f-desc").value  = "";
    $("f-valor").value = "";
    $("f-desc").focus();
    lista.destacar(salvo.id);
    const [, novos] = await Promise.all([carregarGastos(), _aposMudanca()]);
    avisarLimite("Gasto registrado", novos);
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

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const resp = await apiFetch(`${API}/gastos/${id}`, {
      method: "PUT",
      body:   JSON.stringify(payload),
    });

    if (!resp.ok) {
      toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao atualizar"), true);
      return;
    }

    toast("Gasto atualizado");
    fecharModal("modal-edit");
    lista.destacar(id);
    const [, novos] = await Promise.all([carregarGastos(), _aposMudanca()]);
    avisarLimite("Gasto atualizado", novos);
  });
}

/* ── EXCLUSÃO ──────────────────────────────────────────── */

export async function excluirGasto(id) {
  const resp = await apiFetch(`${API}/gastos/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover", true); return; }

  toast("Gasto removido");
  await Promise.all([carregarGastos(), _aposMudanca()]);
}
