/**
 * Formatação pt-BR.
 *
 * Os formatadores do Intl são criados uma vez e reaproveitados: construir
 * um NumberFormat por linha de tabela é caro e foi o que o código antigo
 * fazia ao chamar toLocaleString dentro do loop de renderização.
 */

const NUMERO = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const MOEDA = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
});

const DATA_HORA = new Intl.DateTimeFormat("pt-BR", {
  day: "2-digit", month: "2-digit", year: "numeric",
  hour: "2-digit", minute: "2-digit",
});

const MES_E_ANO = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" });

/** (10, 2026) → "outubro de 2026" */
export const fmtMesAno = (mes, ano) => MES_E_ANO.format(new Date(ano, mes - 1, 1));

/** 1234.5 → "1.234,50" */
export const fmtNum = (n) => NUMERO.format(Number(n) || 0);

/** 1234.5 → "R$ 1.234,50" */
export const fmtMoeda = (n) => MOEDA.format(Number(n) || 0);

/**
 * "2026-08-26" → "26/08/2026".
 *
 * Divide a string em vez de usar new Date(): `new Date("2026-08-26")` é
 * interpretado como UTC e, em fusos negativos como o do Brasil, exibe o
 * dia anterior.
 */
export function fmtDate(iso) {
  if (!iso) return "—";
  const [ano, mes, dia] = String(iso).split("-");
  return `${dia}/${mes}/${ano}`;
}

/** ISO datetime → "26/08/2026 14:30" */
export function fmtDatetime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : DATA_HORA.format(d);
}

/** Data de hoje no formato aceito por <input type="date">. */
export function hojeISO() {
  const agora = new Date();
  const offset = agora.getTimezoneOffset() * 60_000;
  return new Date(agora - offset).toISOString().slice(0, 10);
}
