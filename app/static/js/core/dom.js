/**
 * Helpers de DOM.
 *
 * `el()` existe para que listas possam ser montadas sem innerHTML: texto
 * definido por textContent nunca é interpretado como HTML, então dado do
 * usuário não vira script. Onde innerHTML é inevitável, use escapeHtml().
 */

export const $  = (id)                 => document.getElementById(id);
export const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

/** Escapa os cinco caracteres que quebram um contexto HTML. */
export function escapeHtml(str) {
  if (str == null) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Cria um elemento.
 *
 *   el("div", { class: "gasto-item" }, el("span", { text: nome }))
 *
 * `text` vira textContent; `data` vira dataset; `on` vira addEventListener.
 */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);

  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;

    if (key === "text")       node.textContent = value;
    else if (key === "class") node.className   = value;
    else if (key === "data")  Object.assign(node.dataset, value);
    else if (key === "style") Object.assign(node.style, value);
    else if (key === "on")    for (const [ev, fn] of Object.entries(value)) node.addEventListener(ev, fn);
    else                      node.setAttribute(key, value);
  }

  for (const child of children.flat()) {
    if (child == null) continue;
    node.append(child);
  }
  return node;
}

/** Substitui todo o conteúdo de um container. */
export function render(container, ...children) {
  container.replaceChildren(...children.flat().filter(Boolean));
}

/** Placeholder animado com a forma do conteúdo que está por vir. */
export function skeleton(linhas = 4) {
  return Array.from({ length: linhas }, () => el("div", { class: "skeleton skeleton-row" }));
}

/** Estado vazio padrão de listas. */
export function emptyState(icone, texto) {
  return el("div", { class: "empty" },
    el("div", { class: "empty-icon", text: icone }),
    el("div", { class: "empty-text", text: texto }),
  );
}

/** Desabilita um botão enquanto `fn` roda, restaurando o rótulo depois. */
export async function comBotaoOcupado(btn, rotuloOcupado, fn) {
  if (!btn) return fn();
  const original = btn.textContent;
  btn.disabled = true;
  btn.textContent = rotuloOcupado;
  try {
    return await fn();
  } finally {
    btn.disabled = false;
    btn.textContent = original;
  }
}

/**
 * Texto da IA com o mínimo de formatação, sem innerHTML.
 *
 * Os modelos respondem em Markdown mesmo quando o prompt pede texto puro, e
 * exibido como texto o "**Avaliação**" aparecia com os asteriscos. Aqui só
 * `**negrito**` vira <strong> (montado nó a nó, então nada do texto é
 * interpretado como HTML) e marcadores de título (`### `) somem.
 */
export function textoFormatado(texto) {
  const frag = document.createDocumentFragment();
  const linhas = String(texto ?? "").split("\n");

  linhas.forEach((linha, i) => {
    if (i > 0) frag.append("\n");
    const semTitulo = linha.replace(/^\s{0,3}#{1,6}\s+/, "");
    semTitulo.split(/\*\*(.+?)\*\*/g).forEach((parte, j) => {
      if (!parte) return;
      // Índices ímpares são o que estava entre os **.
      frag.append(j % 2 ? el("strong", { text: parte }) : parte);
    });
  });
  return frag;
}
