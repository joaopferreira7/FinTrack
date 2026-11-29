/** Login, registro, logout e recuperação de senha. */

import { API, Auth, apiJson, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado } from "../core/dom.js";
import { abrirModal, fecharModal, mostrarTelaApp } from "../core/ui.js";

/* O que rodar depois de entrar — definido pelo bootstrap do app. */
let _aposEntrar = () => {};
export function aoEntrar(fn) { _aposEntrar = fn; }

/**
 * POST sem token: as rotas de autenticação são públicas, e mandar um
 * Authorization vencido nelas só geraria um 401 desnecessário.
 */
async function postPublico(caminho, corpo) {
  let resp;
  try {
    resp = await fetch(`${API}${caminho}`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(corpo),
    });
  } catch {
    // Mesmo formato de uma recusa: a tela mostra a mensagem no próprio campo.
    return { resp: { ok: false }, dados: { erro: "Sem conexão com o servidor." } };
  }
  return { resp, dados: await resp.json().catch(() => ({})) };
}

function entrarNaAplicacao(dados) {
  Auth.setTokens(dados.access_token, dados.refresh_token);
  $("user-nome").textContent = dados.usuario.nome;
  mostrarTelaApp();
  _aposEntrar();
}

export async function login(btn) {
  const email = $("auth-email").value.trim();
  const senha = $("auth-senha").value;
  const erro  = $("auth-erro");
  erro.textContent = "";

  if (!email || !senha) { erro.textContent = "Preencha e-mail e senha."; return; }

  await comBotaoOcupado(btn, "Entrando...", async () => {
    const { resp, dados } = await postPublico("/auth/login", { email, senha });
    if (!resp.ok) { erro.textContent = mensagemErro(dados, "Erro ao fazer login."); return; }
    entrarNaAplicacao(dados);
  });
}

export async function registrar(btn) {
  const nome  = $("reg-nome").value.trim();
  const email = $("reg-email").value.trim();
  const senha = $("reg-senha").value;
  const erro  = $("reg-erro");
  erro.textContent = "";

  if (!nome || !email || !senha) { erro.textContent = "Preencha todos os campos."; return; }

  await comBotaoOcupado(btn, "Criando conta...", async () => {
    const { resp, dados } = await postPublico("/auth/registro", { nome, email, senha });
    if (!resp.ok) { erro.textContent = mensagemErro(dados, "Erro ao criar conta."); return; }
    entrarNaAplicacao(dados);
  });
}

export function mostrarFormRegistro() {
  $("form-login").classList.add("u-hidden");
  $("form-registro").classList.remove("u-hidden");
  $("reg-nome").focus();
}

export function mostrarFormLogin() {
  $("form-registro").classList.add("u-hidden");
  $("form-login").classList.remove("u-hidden");
  $("auth-email").focus();
}

/**
 * Retoma uma sessão já existente ao (re)abrir a página.
 *
 * O nome no menu lateral só era escrito em `entrarNaAplicacao`, ou seja,
 * apenas no login: bastava um F5 para o campo ficar vazio pelo resto da
 * sessão. Além de preencher o nome, esta chamada é a confirmação de que o
 * token guardado no localStorage ainda vale — se não valer, o apiFetch já
 * cuida do refresh ou devolve o usuário à tela de login.
 */
export async function restaurarSessao() {
  const usuario = await apiJson(`${API}/auth/me`);
  $("user-nome").textContent = usuario.nome;
}

export function logout() {
  Auth.logout();
}

/* ── RECUPERAÇÃO DE SENHA ──────────────────────────────── */

export function abrirEsqueciSenha() {
  $("esqueci-email").value      = $("auth-email").value.trim();
  $("esqueci-msg").textContent  = "";
  $("esqueci-msg").className    = "auth-erro";
  $("btn-enviar-reset").classList.remove("u-hidden");
  abrirModal("modal-esqueci");
}

export function fecharEsqueciSenha() {
  fecharModal("modal-esqueci");
}

export async function enviarLinkReset(btn) {
  const email = $("esqueci-email").value.trim();
  const msg   = $("esqueci-msg");

  if (!email) {
    msg.className   = "auth-erro";
    msg.textContent = "Informe seu e-mail.";
    return;
  }

  msg.textContent = "";

  await comBotaoOcupado(btn, "⏳ Enviando...", async () => {
    const { resp, dados } = await postPublico("/auth/esqueci-senha", { email });

    if (resp.ok) {
      msg.className   = "auth-erro auth-sucesso";
      msg.textContent = dados.mensagem || "Link enviado! Verifique seu e-mail.";
      // Some com o botão: reenviar bate no limite de 3 por hora.
      btn.classList.add("u-hidden");
    } else {
      msg.className   = "auth-erro";
      msg.textContent = mensagemErro(dados, "Erro ao enviar.");
    }
  });
}
