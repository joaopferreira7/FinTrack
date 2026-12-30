/**
 * Lançamentos recorrentes (aluguel, assinatura, salário).
 *
 * O servidor lança cada mês sob demanda quando o app abre: aqui só se
 * cadastra a regra. Pausar (ativo=false) para os próximos lançamentos sem
 * apagar a regra; editar vale só para os próximos; excluir mantém os
 * lançamentos já feitos.
 */

import { API, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, aguardarCarga, comBotaoOcupado, el, emptyState, icone, render } from "../core/dom.js";
import { fmtMoeda } from "../core/format.js";
import { abrirModal, falhaAoCarregar, fecharModal, toast } from "../core/ui.js";
import { getCategorias } from "./categorias.js";

/* Criar uma recorrência pode lançar o mês corrente na hora. */
let _aposMudanca = () => {};
export function aoMudarRecorrencias(fn) { _aposMudanca = fn; }

export async function carregarRecorrencias() {
  const lista = $("recorrencias-list");
  if (!lista) return;
  aguardarCarga(lista, 3);
  preencherCategorias();

  let recs;
  try {
    recs = await apiJson(`${API}/recorrencias/`);
  } catch (e) {
    falhaAoCarregar(e, "seus lançamentos recorrentes");
    render(lista, emptyState("alerta", "Não foi possível carregar os recorrentes"));
    return;
  }

  if (!recs.length) {
    render(lista, emptyState("repetir", "Nenhum lançamento recorrente. Cadastre aluguel, assinaturas ou salário acima."));
    return;
  }
  render(lista, recs.map(linhaRecorrencia));
}

function preencherCategorias(id = "rec-cat") {
  const select = $(id);
  if (!select) return;
  const anterior = select.value;
  render(select, getCategorias().map((c) =>
    el("option", { value: c.id, text: `${c.icone} ${c.nome}` }),
  ));
  if (anterior && select.querySelector(`option[value="${anterior}"]`)) select.value = anterior;
}

function descricaoDia(dia) {
  return dia >= 29 ? `todo dia ${dia} (ou o último dia do mês)` : `todo dia ${dia}`;
}

function linhaRecorrencia(rec) {
  const ehGasto = rec.tipo === "gasto";
  const meta    = [
    ehGasto ? (rec.categoria?.nome || "—") : "Receita",
    descricaoDia(rec.dia),
    rec.ativo ? null : "pausado",
  ].filter(Boolean).join(" · ");

  return el("div", { class: `gasto-item${rec.ativo ? "" : " item-pausado"}` },
    el("span", { class: "gasto-icone" }, ehGasto ? rec.categoria?.icone || "📦" : icone("carteira")),
    el("div", { class: "gasto-info" },
      el("div", { class: "gasto-desc", text: rec.descricao }),
      el("div", { class: "gasto-meta", text: meta }),
    ),
    el("div", {
      class: `gasto-valor${ehGasto ? "" : " receita-valor"}`,
      text:  `${ehGasto ? "−" : "+"} ${fmtMoeda(rec.valor)}`,
    }),
    el("div", { class: "gasto-actions" },
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        icone: rec.ativo ? "pausar" : "retomar",
        title: rec.ativo ? "Pausar" : "Retomar",
        "aria-label": `${rec.ativo ? "Pausar" : "Retomar"} ${rec.descricao}`,
        data: { action: "alternar-recorrencia", id: rec.id, ativo: String(rec.ativo) },
      }),
      el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        icone: "lapis",
        title: "Editar",
        "aria-label": `Editar ${rec.descricao}`,
        data: {
          action:      "abrir-edicao-recorrencia",
          id:          rec.id,
          tipo:        rec.tipo,
          descricao:   rec.descricao,
          valor:       rec.valor,
          dia:         rec.dia,
          categoriaId: rec.categoria_id ?? "",
        },
      }),
      el("button", {
        class: "btn btn-ghost btn-sm btn-remover",
        type:  "button",
        icone: "lixeira",
        "aria-label": `Remover ${rec.descricao}`,
        data: { action: "abrir-exclusao", id: rec.id, label: rec.descricao, tipo: "recorrencia" },
      }),
    ),
  );
}

/** A categoria só faz sentido para gasto. */
export function aoTrocarTipo() {
  const ehGasto = $("rec-tipo").value === "gasto";
  $("rec-cat-grupo").classList.toggle("u-hidden", !ehGasto);
}

export async function criarRecorrencia(btn) {
  const tipo = $("rec-tipo").value;
  const payload = {
    tipo,
    descricao: $("rec-desc").value.trim(),
    valor:     parseFloat($("rec-valor").value),
    dia:       parseInt($("rec-dia").value, 10),
  };
  if (tipo === "gasto") payload.categoria_id = parseInt($("rec-cat").value, 10);

  if (!payload.descricao || !payload.valor || !payload.dia) {
    toast("Preencha descrição, valor e dia", true);
    return;
  }

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const resp = await apiFetch(`${API}/recorrencias/`, { method: "POST", body: JSON.stringify(payload) });
    if (!resp.ok) {
      toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao salvar"), true);
      return;
    }
    toast("Recorrência criada");
    $("rec-desc").value  = "";
    $("rec-valor").value = "";
    await Promise.all([carregarRecorrencias(), _aposMudanca()]);
  });
}

export function abrirEdicao(btn) {
  const { id, tipo, descricao, valor, dia, categoriaId } = btn.dataset;
  const ehGasto = tipo === "gasto";
  preencherCategorias("edit-rec-cat");
  $("edit-rec-id").value    = id;
  $("edit-rec-desc").value  = descricao;
  $("edit-rec-valor").value = valor;
  $("edit-rec-dia").value   = dia;
  $("edit-rec-cat").value   = categoriaId;
  $("edit-rec-cat-grupo").classList.toggle("u-hidden", !ehGasto);
  abrirModal("modal-edit-recorrencia");
}

export async function salvarEdicao(btn) {
  const payload = {
    descricao: $("edit-rec-desc").value.trim(),
    valor:     parseFloat($("edit-rec-valor").value),
    dia:       parseInt($("edit-rec-dia").value, 10),
  };
  if (!$("edit-rec-cat-grupo").classList.contains("u-hidden")) {
    payload.categoria_id = parseInt($("edit-rec-cat").value, 10);
  }

  if (!payload.descricao || !payload.valor || !payload.dia) {
    toast("Preencha descrição, valor e dia", true);
    return;
  }

  await comBotaoOcupado(btn, "Salvando…", async () => {
    const resp = await apiFetch(`${API}/recorrencias/${$("edit-rec-id").value}`, {
      method: "PUT",
      body:   JSON.stringify(payload),
    });
    if (!resp.ok) {
      toast(mensagemErro(await resp.json().catch(() => ({})), "Erro ao atualizar"), true);
      return;
    }
    toast("Recorrência atualizada");
    fecharModal("modal-edit-recorrencia");
    await Promise.all([carregarRecorrencias(), _aposMudanca()]);
  });
}

export async function alternarRecorrencia(btn) {
  const { id, ativo } = btn.dataset;
  const resp = await apiFetch(`${API}/recorrencias/${id}`, {
    method: "PUT",
    body:   JSON.stringify({ ativo: ativo !== "true" }),
  });
  if (!resp.ok) { toast("Erro ao atualizar", true); return; }
  toast(ativo === "true" ? "Recorrência pausada" : "Recorrência retomada");
  await Promise.all([carregarRecorrencias(), _aposMudanca()]);
}

export async function excluirRecorrencia(id) {
  const resp = await apiFetch(`${API}/recorrencias/${id}`, { method: "DELETE" });
  if (!resp.ok) { toast("Erro ao remover", true); return; }
  toast("Recorrência removida");
  await carregarRecorrencias();
}
