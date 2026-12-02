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

/* ── ERROS POR CAMPO ───────────────────────────────────────
   Cada campo tem um <p id="<campo>-erro"> logo abaixo. A mensagem aparece
   perto de quem errou, o campo ganha aria-invalid e, ao enviar, o foco vai
   para o primeiro com problema (o leitor de tela lê rótulo + erro). O
   `auth-erro` do topo fica só para o que não é de um campo (rede, 401). */

// Mesmas regras de app/constants.py e app/schemas/auth.py. O servidor continua
// sendo quem decide; aqui só se evita a ida e volta para o erro óbvio.
const SENHA_MIN = 8;
const SENHA_MAX = 128;
const EMAIL_VALIDO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

const REGRAS_DA_SENHA = {
  tamanho: (s) => s.length >= SENHA_MIN && s.length <= SENHA_MAX,
  letra:   (s) => /\p{L}/u.test(s),
  numero:  (s) => /\d/.test(s),
};

const O_QUE_FALTA = { tamanho: "8 ou mais caracteres", letra: "uma letra", numero: "um número" };

/** "Falta: 8 ou mais caracteres e um número." — só o que ainda não está na senha. */
function mensagemDaSenha(senha) {
  if (senha.length > SENHA_MAX) return `A senha pode ter no máximo ${SENHA_MAX} caracteres.`;
  const faltas = Object.keys(REGRAS_DA_SENHA).filter((k) => !REGRAS_DA_SENHA[k](senha)).map((k) => O_QUE_FALTA[k]);
  const ultima = faltas.pop();
  return `Falta: ${faltas.length ? `${faltas.join(", ")} e ` : ""}${ultima}.`;
}

function marcarCampo(id, mensagem) {
  const campo = $(id);
  $(`${id}-erro`).textContent = mensagem;
  if (mensagem) campo.setAttribute("aria-invalid", "true");
  else campo.removeAttribute("aria-invalid");
}

function limparCampos(ids, erroGeral) {
  ids.forEach((id) => marcarCampo(id, ""));
  erroGeral.textContent = "";
}

/** Aplica `{ id: mensagem }`, leva o foco ao primeiro campo com erro e diz se houve algum. */
function mostrarErrosDosCampos(erros) {
  const ids = Object.keys(erros);
  ids.forEach((id) => marcarCampo(id, erros[id]));
  if (ids.length) $(ids[0]).focus();
  return ids.length > 0;
}

/**
 * Traduz a recusa do servidor para os campos. `erro` vem como
 * `{ senha: ["..."] }` nas validações e como texto nas demais.
 */
function errosDoServidor(resp, dados, camposPorChave) {
  const erro = dados?.erro;
  if (erro && typeof erro === "object") {
    const achados = {};
    for (const [chave, msgs] of Object.entries(erro)) {
      const id = camposPorChave[chave];
      if (id) achados[id] = [].concat(msgs).join(" ");
    }
    if (Object.keys(achados).length) return achados;
  }
  // E-mail repetido chega como conflito (409): o problema é do campo e-mail.
  if (resp.status === 409 && camposPorChave.email) return { [camposPorChave.email]: mensagemErro(dados) };
  return null;
}

export async function login(btn) {
  const email = $("auth-email").value.trim();
  const senha = $("auth-senha").value;
  const erro  = $("auth-erro");
  limparCampos(["auth-email", "auth-senha"], erro);

  const pendencias = {};
  if (!email) pendencias["auth-email"] = "Informe seu e-mail.";
  if (!senha) pendencias["auth-senha"] = "Informe sua senha.";
  if (mostrarErrosDosCampos(pendencias)) return;

  await comBotaoOcupado(btn, "Entrando...", async () => {
    const { resp, dados } = await postPublico("/auth/login", { email, senha });
    if (!resp.ok) {
      erro.textContent = mensagemErro(dados, "Erro ao fazer login.");
      // O botão fica desabilitado durante o envio e o navegador tira o foco dele:
      // sem isto, quem usa teclado volta ao início da página a cada erro.
      $("auth-senha").focus();
      return;
    }
    entrarNaAplicacao(dados);
  });
}

export async function registrar(btn) {
  const nome  = $("reg-nome").value.trim();
  const email = $("reg-email").value.trim();
  const senha = $("reg-senha").value;
  const erro  = $("reg-erro");
  limparCampos(["reg-nome", "reg-email", "reg-senha"], erro);

  const pendencias = {};
  if (nome.length < 2) pendencias["reg-nome"] = "Informe seu nome, com pelo menos 2 letras.";
  if (!EMAIL_VALIDO.test(email)) pendencias["reg-email"] = "Informe um e-mail válido, como nome@email.com.";
  if (!Object.values(REGRAS_DA_SENHA).every((ok) => ok(senha))) {
    pendencias["reg-senha"] = mensagemDaSenha(senha);
  }
  if (mostrarErrosDosCampos(pendencias)) return;

  await comBotaoOcupado(btn, "Criando conta...", async () => {
    const { resp, dados } = await postPublico("/auth/registro", { nome, email, senha });
    if (resp.ok) { entrarNaAplicacao(dados); return; }

    const doServidor = errosDoServidor(resp, dados, { nome: "reg-nome", email: "reg-email", senha: "reg-senha" });
    if (doServidor) {
      mostrarErrosDosCampos(doServidor);
    } else {
      erro.textContent = mensagemErro(dados, "Erro ao criar conta.");
      $("reg-senha").focus();   // mesmo motivo do login: o botão perdeu o foco ao ser desabilitado
    }
  });
}

/** Mostrar/ocultar a senha. O botão carrega o id do campo em data-alvo. */
export function alternarSenha(botao) {
  const campo = $(botao.dataset.alvo);
  const mostrar = campo.type === "password";
  campo.type = mostrar ? "text" : "password";
  botao.textContent = mostrar ? "Ocultar" : "Mostrar";
  botao.setAttribute("aria-pressed", String(mostrar));
  botao.setAttribute("aria-label", mostrar ? "Ocultar senha" : "Mostrar senha");
  campo.focus();
}

/** Liga o que não é clique: a lista de requisitos da senha acompanha a digitação. */
export function iniciarFormulariosDeAuth() {
  const lista = $("reg-senha-regras");
  $("reg-senha").addEventListener("input", (ev) => {
    for (const item of lista.children) {
      item.dataset.ok = String(REGRAS_DA_SENHA[item.dataset.regra](ev.target.value));
    }
    // Quem corrige o campo não precisa ver o aviso antigo até enviar de novo.
    if (ev.target.getAttribute("aria-invalid") === "true" && Object.values(REGRAS_DA_SENHA).every((ok) => ok(ev.target.value))) {
      marcarCampo("reg-senha", "");
    }
  });

  // E-mail: aponta o erro ao sair do campo (se já tem algo digitado), em vez de só no envio.
  // Em branco não é erro de formato; quem não chegou a digitar vê "Informe…" ao enviar.
  const email = $("reg-email");
  email.addEventListener("blur", () => {
    const valor = email.value.trim();
    if (valor && !EMAIL_VALIDO.test(valor)) marcarCampo("reg-email", "Informe um e-mail válido, como nome@email.com.");
  });
  email.addEventListener("input", () => {
    if (email.getAttribute("aria-invalid") === "true" && EMAIL_VALIDO.test(email.value.trim())) marcarCampo("reg-email", "");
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
