/**
 * Lista paginada com "Carregar mais" e busca por texto.
 *
 * Gastos e receitas têm a mesma mecânica: a primeira página substitui a
 * lista, as seguintes são acrescentadas no fim, e o botão some quando não
 * há mais páginas. Antes só a página 1 (50 itens) era carregada e o resto
 * do mês ficava invisível.
 */

import { apiJson } from "./api.js";
import { $, aguardarCarga, el, emptyState, render } from "./dom.js";
import { falhaAoCarregar } from "./ui.js";

const POR_PAGINA = 50;
const ESPERA_BUSCA_MS = 300;

/**
 * @param {object} cfg
 * @param {string}   cfg.lista      id do container
 * @param {string}   cfg.rodape     id do container do contador e do botão "Carregar mais"
 * @param {string}   cfg.busca      id do <input> de busca
 * @param {Function} cfg.url        (pagina, porPagina, q) => URL da API
 * @param {Function} cfg.linha      item => Node
 * @param {string}   cfg.oQue       "seus gastos" — para mensagens de erro
 * @param {string}   cfg.vazio      texto do estado vazio sem busca
 */
export function criarListaPaginada(cfg) {
  let pagina = 0;
  let totalPaginas = 0;
  let carregando = false;
  // Uma busca nova invalida a resposta de uma anterior que ainda esteja em voo.
  let geracao = 0;
  // Item recém-salvo, à espera de a lista aparecer na tela.
  let destaque = null;

  const termo = () => ($(cfg.busca)?.value || "").trim();

  async function buscar(numero) {
    const minha = ++geracao;
    const dados = await apiJson(cfg.url(numero, POR_PAGINA, termo()));
    return minha === geracao ? dados : null;
  }

  function renderRodape(meta, exibidos) {
    const rodape = $(cfg.rodape);
    if (!rodape) return;
    if (!meta || !meta.total) { render(rodape); return; }

    const partes = [
      el("span", { class: "lista-contagem", text: `Mostrando ${exibidos} de ${meta.total}` }),
    ];
    if (meta.page < meta.pages) {
      partes.push(el("button", {
        class: "btn btn-ghost btn-sm",
        type:  "button",
        text:  "Carregar mais",
        on:    { click: carregarMais },
      }));
    }
    render(rodape, partes);
  }

  /** Na próxima vez que a lista aparecer na tela, este item chama a atenção. */
  function destacar(id) { destaque = id; }

  function marcarDestaque(lista) {
    // Escondida, a animação passaria sem ninguém ver.
    if (destaque == null || !lista.closest(".page")?.classList.contains("active")) return;
    const linha = lista.querySelector(`[data-item="${destaque}"]`);
    destaque = null;
    if (!linha) return;
    linha.classList.add("item-salvo");
    linha.addEventListener("animationend", () => linha.classList.remove("item-salvo"), { once: true });
  }

  async function recarregar() {
    const lista = $(cfg.lista);
    if (!lista) return;
    aguardarCarga(lista, 5);
    // O "Carregar mais" da consulta antiga cancelaria a recarga: fica sem clique até ela chegar.
    const rodape = $(cfg.rodape);
    if (rodape) rodape.inert = true;

    let dados;
    try {
      dados = await buscar(1);
    } catch (e) {
      falhaAoCarregar(e, cfg.oQue);
      render(lista, emptyState("alerta", `Não foi possível carregar ${cfg.oQue}`));
      render($(cfg.rodape));
      return;
    }
    if (!dados) return;   // superada por uma busca mais nova

    pagina = 1;
    totalPaginas = dados.meta.pages;
    const itens = dados.data || [];

    if (!itens.length) {
      render(lista, termo()
        ? emptyState("busca", `Nada encontrado para "${termo()}"`)
        : emptyState("caixa", cfg.vazio));
      render($(cfg.rodape));
      marcarDestaque(lista);
      return;
    }
    render(lista, itens.map(cfg.linha));
    renderRodape(dados.meta, itens.length);
    marcarDestaque(lista);
  }

  async function carregarMais() {
    if (carregando || pagina >= totalPaginas) return;
    carregando = true;
    try {
      const dados = await buscar(pagina + 1);
      if (!dados) return;
      pagina = dados.meta.page;
      const lista = $(cfg.lista);
      lista.append(...(dados.data || []).map(cfg.linha));
      renderRodape(dados.meta, lista.childElementCount);
    } catch (e) {
      falhaAoCarregar(e, cfg.oQue);
    } finally {
      carregando = false;
    }
  }

  /** Liga o campo de busca (com espera, para não buscar a cada tecla). Chamar uma vez. */
  function ligarBusca() {
    const campo = $(cfg.busca);
    if (!campo) return;
    let timer = null;
    campo.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(recarregar, ESPERA_BUSCA_MS);
    });
  }

  return { recarregar, carregarMais, ligarBusca, termo, destacar };
}
