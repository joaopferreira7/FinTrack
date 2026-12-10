/**
 * Peças de interface transversais: toast, modais e navegação de páginas.
 */

import { ApiError } from "./api.js";
import { $, $$ } from "./dom.js";

/* ── TOAST ─────────────────────────────────────────────── */

let _toastTimer = null;

export function toast(mensagem, erro = false, duracaoMs = 3200) {
  const alvo = $("toast");
  if (!alvo) return;

  alvo.textContent = mensagem;
  alvo.className   = erro ? "show error" : "show";

  // Um toast novo reinicia a contagem — senão o anterior o apagaria cedo.
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => { alvo.className = ""; }, duracaoMs);
}

/**
 * Resposta padrão quando uma tela não consegue carregar seus dados.
 *
 * As funções de carga tratavam só o caminho feliz: o corpo `{erro, codigo}`
 * de um 400/429/500 chegava às funções de render como se fosse o dado, e o
 * dashboard exibia "undefined transações" antes de morrer num TypeError —
 * sem nenhum aviso ao usuário. Agora a falha vira uma mensagem visível.
 *
 * Dois casos ficam em silêncio de propósito: sessão perdida (o app já está
 * voltando para o login) e queda de rede (o toast já foi mostrado por
 * `aoFalharRede`, e duas telas falhando não devem dar dois avisos iguais).
 */
export function falhaAoCarregar(erro, oQue) {
  if (erro?.sessaoPerdida) return;
  if (erro?.name === "RedeError") return;

  console.error(`[fintrack] falha ao carregar ${oQue}:`, erro);
  toast(
    erro instanceof ApiError
      ? erro.message
      : `Não foi possível carregar ${oQue}.`,
    true,
  );
}

/* ── MODAIS ────────────────────────────────────────────── */

/** Guarda quem tinha o foco antes do modal abrir, para devolver ao fechar. */
let _focoAnterior = null;

export function abrirModal(id) {
  const modal = $(id);
  if (!modal) return;

  _focoAnterior = document.activeElement;
  modal.classList.add("open");

  // Foco no primeiro campo: quem usa teclado já começa dentro do modal.
  const primeiro = modal.querySelector("input:not([type='hidden']), select, textarea, button");
  primeiro?.focus();
}

export function fecharModal(id) {
  $(id)?.classList.remove("open");
  _focoAnterior?.focus?.();
  _focoAnterior = null;
}

export function fecharTodosModais() {
  $$(".modal-overlay.open").forEach((m) => m.classList.remove("open"));
  _focoAnterior?.focus?.();
  _focoAnterior = null;
}

/**
 * Esc fecha, e clique no fundo (não no conteúdo) também.
 * Ambos ficam no document, então valem para modais adicionados depois.
 */
export function iniciarComportamentoDeModais() {
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") fecharTodosModais();
  });

  document.addEventListener("click", (ev) => {
    if (ev.target.classList?.contains("modal-overlay")) {
      ev.target.classList.remove("open");
    }
  });
}

/* ── NAVEGAÇÃO ─────────────────────────────────────────── */

const aoEntrarNaPagina = new Map();

/** Define o que recarregar quando uma página vira a ativa. */
export function registrarPagina(nome, carregar) {
  aoEntrarNaPagina.set(nome, carregar);
}

export function mostrarPagina(nome) {
  $$(".page").forEach((p) => p.classList.toggle("active", p.id === `page-${nome}`));

  // Sidebar e barra inferior apontam para a mesma página: as duas marcam.
  $$("[data-action='mostrar-pagina']").forEach((btn) => {
    const ativo = btn.dataset.page === nome;
    btn.classList.toggle("active", ativo);
    btn.setAttribute("aria-current", ativo ? "page" : "false");
  });

  aoEntrarNaPagina.get(nome)?.();
}

/* ── TELAS ─────────────────────────────────────────────── */

/* Alternar a classe (e não style.display) mantém o display real no CSS:
   os dois containers são flex, e o JS apenas diz qual deles está visível. */
export function mostrarTelaAuth() {
  $("app-container").classList.add("u-hidden");
  $("auth-container").classList.remove("u-hidden");
}

export function mostrarTelaApp() {
  $("auth-container").classList.add("u-hidden");
  $("app-container").classList.remove("u-hidden");
}

const AVISO_KEY = "fintrack_aviso";

/**
 * Fim de sessão: recarrega a página em vez de só trocar de tela.
 *
 * Chat, análise da IA, passo do onboarding, filtros, modais abertos e a
 * senha digitada vivem na memória e no DOM. Escondê-los não basta — a
 * próxima pessoa a entrar na mesma aba os veria.
 */
export function voltarAoLogin(aviso) {
  if (aviso) sessionStorage.setItem(AVISO_KEY, aviso);
  window.location.replace("/");
}

/** Mostra o aviso que precisou atravessar o recarregamento. */
export function mostrarAvisoPendente() {
  const aviso = sessionStorage.getItem(AVISO_KEY);
  if (!aviso) return;
  sessionStorage.removeItem(AVISO_KEY);
  toast(aviso);
}
