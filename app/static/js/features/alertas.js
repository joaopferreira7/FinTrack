/** Alertas de limite: listagem, marcar como lido e limpeza. */

import { API, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, aguardarCarga, el, emptyState, render } from "../core/dom.js";
import { fmtDatetime, fmtMesAno } from "../core/format.js";
import { falhaAoCarregar, toast } from "../core/ui.js";
import { atualizarBadgeAlertas } from "./dashboard.js";

const TIPOS_CONHECIDOS = new Set(["critico", "aviso", "info"]);

// Alertas da última carga. null antes da primeira: até lá nada conta como novo.
let conhecidos = null;

/** Recarrega a lista e devolve os alertas não lidos que surgiram desde a carga anterior. */
export async function carregarAlertas() {
  const lista = $("alertas-list");
  aguardarCarga(lista, 3);

  let alertas;
  try {
    alertas = await apiJson(`${API}/dashboard/alertas`);
  } catch (e) {
    falhaAoCarregar(e, "seus alertas");
    render(lista, emptyState("alerta", "Não foi possível carregar os alertas"));
    return [];
  }

  const novos = conhecidos ? alertas.filter((a) => !a.lido && !conhecidos.has(a.id)) : [];
  conhecidos = new Set(alertas.map((a) => a.id));

  atualizarBadgeAlertas(alertas.filter((a) => !a.lido).length);

  if (!alertas.length) {
    render(lista, emptyState("ok", "Nenhum alerta por aqui"));
    return novos;
  }

  render(lista, alertas.map(linhaAlerta));
  return novos;
}

/** Quando o alerta saiu e de qual mês ele fala (alertas antigos não guardam o mês). */
function legenda(alerta) {
  const quando = fmtDatetime(alerta.criado_em);
  return alerta.mes ? `${quando} · referente a ${fmtMesAno(alerta.mes, alerta.ano)}` : quando;
}

function linhaAlerta(alerta) {
  // O tipo vem do banco; validar contra a lista conhecida impede que um
  // valor inesperado vire uma classe CSS arbitrária.
  const tipo = TIPOS_CONHECIDOS.has(alerta.tipo) ? alerta.tipo : "info";

  const item = el("div", { class: `alerta-item ${tipo}${alerta.lido ? " lido" : ""}` },
    el("div", { class: "alerta-body" },
      el("div", { class: "alerta-msg", text: alerta.mensagem }),
      el("div", { class: "alerta-time", text: legenda(alerta) }),
    ),
  );

  if (!alerta.lido) {
    item.append(el("button", {
      class: "btn btn-ghost btn-sm",
      type:  "button",
      text:  "Marcar como lido",
      data:  { action: "marcar-alerta-lido", id: alerta.id },
    }));
  }

  return item;
}

export async function marcarAlertaLido(btn) {
  const resp = await apiFetch(`${API}/dashboard/alertas/${btn.dataset.id}/lido`, { method: "PATCH" });
  if (!resp.ok) toast("Erro ao marcar o alerta como lido", true);
  await carregarAlertas();
}

export async function limparAlertasLidos() {
  const resp  = await apiFetch(`${API}/dashboard/alertas/limpar`, { method: "DELETE" });
  const dados = await resp.json().catch(() => ({}));

  if (!resp.ok) { toast(mensagemErro(dados, "Erro ao limpar os alertas"), true); return; }

  const { removidos = 0 } = dados;
  await carregarAlertas();
  toast(removidos ? `${removidos} alerta(s) removido(s)` : "Nenhum alerta lido para remover");
}
