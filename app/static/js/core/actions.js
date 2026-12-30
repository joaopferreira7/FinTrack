/**
 * Roteador de ações por delegação de eventos.
 *
 * Substitui os ~45 atributos onclick="funcao()" que existiam no HTML.
 * Ganhos concretos:
 *   - As funções deixam de precisar ser globais, então o app pode ser
 *     um módulo ES de verdade, com imports explícitos.
 *   - A Content-Security-Policy pôde perder o 'unsafe-inline' em
 *     script-src: sem handler inline, nada em atributo é executado.
 *   - Um único listener no document cobre listas inteiras, inclusive
 *     itens criados depois — sem religar evento a cada renderização.
 *
 * Uso no HTML:  <button data-action="salvar-gasto">
 *               <input data-action-enter="login">
 */

const handlers = new Map();

/** Registra um mapa { "nome-da-acao": (elemento, evento) => ... }. */
export function registrarAcoes(mapa) {
  for (const [nome, fn] of Object.entries(mapa)) {
    handlers.set(nome, fn);
  }
}

function executar(nome, elemento, evento) {
  const handler = handlers.get(nome);
  if (!handler) {
    console.warn(`[actions] ação sem handler: "${nome}"`);
    return;
  }
  evento.preventDefault();
  handler(elemento, evento);
}

export function iniciarRoteadorDeAcoes(raiz = document) {
  raiz.addEventListener("click", (ev) => {
    const alvo = ev.target.closest("[data-action]");
    if (alvo) executar(alvo.dataset.action, alvo, ev);
  });

  raiz.addEventListener("keydown", (ev) => {
    // Tecla presa repete o evento: um Enter, uma ação.
    if (ev.key !== "Enter" || ev.shiftKey || ev.repeat) return;
    const alvo = ev.target.closest("[data-action-enter]");
    if (alvo) executar(alvo.dataset.actionEnter, alvo, ev);
  });
}
