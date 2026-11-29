/**
 * Mês/ano de referência — o seletor no topo do dashboard.
 *
 * Dashboard, gastos e IA leem o mesmo período daqui, então trocar o mês
 * atualiza as três telas sem que uma precise conhecer a outra: quem se
 * interessa se inscreve em `aoMudarPeriodo`.
 */

import { $, el } from "./dom.js";

const ANOS_PARA_TRAS = 3;
const inscritos = [];

export function getMes() { return Number($("sel-mes")?.value) || new Date().getMonth() + 1; }
export function getAno() { return Number($("sel-ano")?.value) || new Date().getFullYear(); }

/** Query string `mes=8&ano=2026`, usada por várias chamadas. */
export function queryPeriodo() {
  return `mes=${getMes()}&ano=${getAno()}`;
}

export function aoMudarPeriodo(fn) {
  inscritos.push(fn);
}

export function iniciarSeletorDePeriodo() {
  const selMes = $("sel-mes");
  const selAno = $("sel-ano");
  if (!selMes || !selAno) return;

  const agora = new Date();
  selMes.value = agora.getMonth() + 1;

  const anoAtual = agora.getFullYear();
  for (let ano = anoAtual; ano >= anoAtual - ANOS_PARA_TRAS; ano--) {
    selAno.append(el("option", { value: ano, text: String(ano) }));
  }

  const notificar = () => inscritos.forEach((fn) => fn());
  selMes.addEventListener("change", notificar);
  selAno.addEventListener("change", notificar);
}
