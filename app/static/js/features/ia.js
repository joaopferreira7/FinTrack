/** Análise com IA e chat do FinBot. */

import { API, apiJson } from "../core/api.js";
import { $, comBotaoOcupado, el, render, textoFormatado } from "../core/dom.js";
import { getAno, getMes, queryPeriodo } from "../core/periodo.js";
import { falhaAoCarregar, toast } from "../core/ui.js";

const MSG_MAX_LEN   = 1000;   // espelha IA_MSG_MAX_LEN no backend
const HIST_MAX_MSGS = 20;     // 10 turnos — o que a API considera

const SAUDACAO = "👋 Olá! Sou o FinBot, seu assistente financeiro. "
               + "Posso analisar seus gastos, responder dúvidas e dar dicas personalizadas. "
               + "Como posso ajudar?";

let historico = [];

/* ── ANÁLISE E DICA ────────────────────────────────────── */

function mostrarCarregando(caixa, mensagem) {
  caixa.classList.remove("u-hidden");
  render(caixa, el("span", { class: "spinner" }), document.createTextNode(mensagem));
}

/** A análise na tela é de um mês específico: ao trocar o período, ela sai. */
export function limparAnalise() {
  $("ia-response").classList.add("u-hidden");
}

export async function analisarMes(btn) {
  const caixa   = $("ia-response");
  const periodo = queryPeriodo();
  mostrarCarregando(caixa, "Analisando seus gastos com IA...");

  await comBotaoOcupado(btn, "⏳ Analisando...", async () => {
    try {
      const dados = await apiJson(`${API}/ia/analisar`, {
        method: "POST",
        body:   JSON.stringify({ mes: getMes(), ano: getAno() }),
      });
      if (periodo !== queryPeriodo()) return;   // trocou de mês enquanto a IA respondia
      render(caixa, textoFormatado(dados.analise || "Sem resposta."));
    } catch (e) {
      falhaAoCarregar(e, "a análise");
      caixa.classList.add("u-hidden");
    }
  });
}

export async function pedirDica(btn) {
  const caixa = $("ia-response");
  mostrarCarregando(caixa, "Buscando uma dica...");

  await comBotaoOcupado(btn, "⏳ Buscando...", async () => {
    try {
      const dados = await apiJson(`${API}/ia/dica`);
      render(caixa, textoFormatado(`💡 ${dados.dica || "Sem resposta."}`));
    } catch (e) {
      falhaAoCarregar(e, "a dica");
      caixa.classList.add("u-hidden");
    }
  });
}

/* ── CHAT ──────────────────────────────────────────────── */

function adicionarMensagem(papel, texto) {
  const caixa = $("chat-msgs");
  // Só a resposta da IA ganha formatação; o que o usuário digitou vai como texto puro.
  const conteudo = papel === "assistant" ? textoFormatado(texto) : texto;
  caixa.append(el("div", { class: `chat-msg chat-${papel}` }, conteudo));
  caixa.scrollTop = caixa.scrollHeight;
  return caixa;
}

export async function enviarMensagemChat() {
  const campo    = $("chat-input");
  const mensagem = campo.value.trim();
  if (!mensagem) return;

  if (mensagem.length > MSG_MAX_LEN) {
    toast(`Mensagem muito longa (máximo ${MSG_MAX_LEN} caracteres)`, true);
    return;
  }

  campo.value    = "";
  campo.disabled = true;
  adicionarMensagem("user", mensagem);

  const caixa = $("chat-msgs");
  const aguardando = el("div", { class: "chat-msg chat-assistant chat-loading" },
    el("span", { class: "spinner" }),
  );
  caixa.append(aguardando);
  caixa.scrollTop = caixa.scrollHeight;

  try {
    const dados = await apiJson(`${API}/ia/chat`, {
      method: "POST",
      body:   JSON.stringify({ mes: getMes(), ano: getAno(), historico, mensagem }),
    });

    const resposta = dados.resposta || "Erro desconhecido.";
    adicionarMensagem("assistant", resposta);

    historico.push({ role: "user", content: mensagem });
    historico.push({ role: "assistant", content: resposta });
    if (historico.length > HIST_MAX_MSGS) historico = historico.slice(-HIST_MAX_MSGS);
  } catch {
    adicionarMensagem("assistant", "❌ Erro ao conectar com a IA.");
  } finally {
    aguardando.remove();
    campo.disabled = false;
    campo.focus();
  }
}

export function limparChat() {
  historico = [];
  render($("chat-msgs"), el("div", { class: "chat-msg chat-assistant", text: SAUDACAO }));
}
