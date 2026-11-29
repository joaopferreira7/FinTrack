/**
 * Mês/ano de referência.
 *
 * Dashboard, gastos, receitas e IA têm cada um o seu seletor no topo, todos
 * mostrando o mesmo período: trocar em um troca em todos e recarrega o que
 * depende dele. Quem se interessa se inscreve em `aoMudarPeriodo`.
 */

import { el } from "./dom.js";

const ANOS_PARA_TRAS = 3;
const inscritos = [];

let mes = new Date().getMonth() + 1;
let ano = new Date().getFullYear();

const seletores = (campo) => document.querySelectorAll(`select[data-periodo="${campo}"]`);

export function getMes() { return mes; }
export function getAno() { return ano; }

/** Query string `mes=8&ano=2026`, usada por várias chamadas. */
export function queryPeriodo() {
  return `mes=${getMes()}&ano=${getAno()}`;
}

export function aoMudarPeriodo(fn) {
  inscritos.push(fn);
}

function espelhar() {
  seletores("mes").forEach((s) => { s.value = mes; });
  seletores("ano").forEach((s) => { s.value = ano; });
}

function aoTrocar(ev) {
  const valor = Number(ev.target.value);
  if (ev.target.dataset.periodo === "mes") mes = valor;
  else ano = valor;
  espelhar();
  inscritos.forEach((fn) => fn());
}

export function iniciarSeletorDePeriodo() {
  const anoAtual = new Date().getFullYear();
  seletores("ano").forEach((seletor) => {
    for (let a = anoAtual; a >= anoAtual - ANOS_PARA_TRAS; a--) {
      seletor.append(el("option", { value: a, text: String(a) }));
    }
  });
  espelhar();

  seletores("mes").forEach((s) => s.addEventListener("change", aoTrocar));
  seletores("ano").forEach((s) => s.addEventListener("change", aoTrocar));
}
