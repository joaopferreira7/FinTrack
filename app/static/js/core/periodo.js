/**
 * Mês/ano de referência.
 *
 * Dashboard, gastos, receitas e IA têm cada um o seu seletor no topo, todos
 * mostrando o mesmo período: trocar em um troca em todos e recarrega o que
 * depende dele. Quem se interessa se inscreve em `aoMudarPeriodo`.
 */

import { el } from "./dom.js";

const ANO_MINIMO = 2000;   // espelha GASTO_ANO_MIN no backend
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
  // Do ano que vem (a API aceita lançamentos até lá) ao mais antigo aceito.
  const ultimo = new Date().getFullYear() + 1;
  seletores("ano").forEach((seletor) => {
    for (let a = ultimo; a >= ANO_MINIMO; a--) {
      seletor.append(el("option", { value: a, text: String(a) }));
    }
  });
  espelhar();

  seletores("mes").forEach((s) => s.addEventListener("change", aoTrocar));
  seletores("ano").forEach((s) => s.addEventListener("change", aoTrocar));
}
