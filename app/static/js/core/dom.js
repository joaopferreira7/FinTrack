/**
 * Helpers de DOM.
 *
 * `el()` existe para que listas possam ser montadas sem innerHTML: texto
 * definido por textContent nunca é interpretado como HTML, então dado do
 * usuário não vira script. Onde innerHTML é inevitável, use escapeHtml().
 */

export const $  = (id)                 => document.getElementById(id);
export const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const SVG_NS = "http://www.w3.org/2000/svg";

/** Ícone de linha do sprite de templates/partials/_icones.html (herda a cor do texto). */
export function icone(nome) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", "icone");
  svg.setAttribute("aria-hidden", "true");
  const uso = document.createElementNS(SVG_NS, "use");
  uso.setAttribute("href", `#i-${nome}`);
  svg.append(uso);
  return svg;
}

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
 * `text` vira textContent; `data` vira dataset; `on` vira addEventListener;
 * `icone` acrescenta um ícone do sprite antes dos filhos.
 */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);

  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;

    if (key === "text")       node.textContent = value;
    else if (key === "icone") node.prepend(icone(value));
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

/** Substitui todo o conteúdo de um container (e encerra a recarga, se havia uma). */
export function render(container, ...children) {
  container.removeAttribute("aria-busy");
  container.inert = false;
  container.replaceChildren(...children.flat().filter(Boolean));
}

/** Placeholder animado com a forma do conteúdo que está por vir. */
export function skeleton(linhas = 4) {
  return Array.from({ length: linhas }, () => el("div", { class: "skeleton skeleton-row" }));
}

/**
 * Antes de buscar de novo: o que já está na tela continua lá, esmaecido e sem
 * aceitar cliques, em vez de piscar para o esqueleto. `render` encerra o estado.
 */
export function aguardarCarga(container, linhas) {
  const primeiro = container.firstElementChild;
  if (!primeiro || primeiro.classList.contains("skeleton")) {
    render(container, skeleton(linhas));
    return;
  }
  container.setAttribute("aria-busy", "true");
  container.inert = true;
}

/** A preferência do sistema, para o que o CSS não alcança (canvas, JavaScript). */
export const menosMovimento = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Estado vazio padrão de listas. */
export function emptyState(nomeDoIcone, texto) {
  return el("div", { class: "empty" },
    el("div", { class: "empty-icon" }, icone(nomeDoIcone)),
    el("div", { class: "empty-text", text: texto }),
  );
}

/** Desabilita um botão enquanto `fn` roda, restaurando o rótulo depois. */
export async function comBotaoOcupado(btn, rotuloOcupado, fn) {
  if (!btn) return fn();
  // Já está salvando (Enter de novo, por exemplo): não envia duas vezes.
  if (btn.disabled) return undefined;
  // Guarda os nós (e não só o texto) para devolver ícones e marcação intactos.
  const original = Array.from(btn.childNodes);
  btn.disabled = true;
  btn.textContent = rotuloOcupado;
  try {
    return await fn();
  } finally {
    btn.disabled = false;
    btn.replaceChildren(...original);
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
