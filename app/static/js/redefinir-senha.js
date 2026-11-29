/**
 * Página standalone de redefinição de senha.
 *
 * Fica fora do bundle da SPA porque é a única tela que roda sem sessão:
 * carrega só o que precisa, sem Chart.js nem os módulos do dashboard.
 */

import { API, mensagemErro } from "./core/api.js";
import { $, comBotaoOcupado } from "./core/dom.js";

const SENHA_MIN = 8;
const REDIRECT_MS = 2500;

/**
 * Espelha as regras do RegistroSchema no backend.
 * O servidor valida de novo — isto é só para o usuário descobrir o
 * problema antes de gastar a requisição.
 */
function validar(senha, confirmacao) {
  if (!senha || !confirmacao)      return "Preencha os dois campos.";
  if (senha.length < SENHA_MIN)    return `A senha deve ter pelo menos ${SENHA_MIN} caracteres.`;
  if (senha !== confirmacao)       return "As senhas não coincidem.";
  if (!/\d/.test(senha))           return "A senha deve conter pelo menos um número.";
  if (!/[a-zA-Z]/.test(senha))     return "A senha deve conter pelo menos uma letra.";
  return null;
}

function mostrar(texto, sucesso = false) {
  const msg = $("msg");
  msg.textContent = texto;
  msg.className   = sucesso ? "auth-erro auth-sucesso" : "auth-erro";
}

async function redefinir(btn, token) {
  const senha       = $("nova-senha").value;
  const confirmacao = $("confirmar-senha").value;

  const problema = validar(senha, confirmacao);
  if (problema) { mostrar(problema); return; }

  mostrar("");

  await comBotaoOcupado(btn, "⏳ Redefinindo...", async () => {
    try {
      const resp = await fetch(`${API}/auth/redefinir-senha`, {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ token, nova_senha: senha }),
      });
      const dados = await resp.json().catch(() => ({}));

      if (!resp.ok) {
        mostrar(mensagemErro(dados, "Erro ao redefinir a senha."));
        return;
      }

      mostrar("✔ Senha redefinida! Redirecionando para o login...", true);
      btn.classList.add("u-hidden");
      setTimeout(() => { window.location.href = "/"; }, REDIRECT_MS);
    } catch {
      mostrar("Sem conexão com o servidor. Tente novamente.");
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const card = $("form-reset");
  if (!card) return;   // token ausente: a página só mostra o aviso

  const token = card.dataset.token;
  const btn   = $("btn-redefinir");

  btn.addEventListener("click", () => redefinir(btn, token));
  $("confirmar-senha").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") redefinir(btn, token);
  });
});
