/**
 * Cliente HTTP e gestão de tokens JWT.
 *
 * Este módulo não conhece a interface: quando a sessão cai, ele apenas
 * avisa quem se registrou em `aoPerderSessao`. Isso evita o ciclo de
 * imports que existiria se ele chamasse a tela de login diretamente.
 */

export const API = "/api/v1";

const TOKEN_KEY   = "fintrack_access_token";
const REFRESH_KEY = "fintrack_refresh_token";

let _aoPerderSessao = () => {};
let _aoFalharRede   = () => {};

/** Registra o que fazer quando a sessão expira de vez. */
export function aoPerderSessao(fn) { _aoPerderSessao = fn; }

/** Registra o que fazer quando o servidor não responde. */
export function aoFalharRede(fn) { _aoFalharRede = fn; }

/**
 * Falha de uma chamada à API, com o status e o corpo já lidos.
 *
 * Existe para que quem carrega uma tela consiga distinguir "o servidor
 * recusou" de um erro de programação — antes, um 400 ou um 429 devolvia
 * `{erro, codigo}` que seguia direto para a função de render como se
 * fosse o dado esperado, e a tela quebrava no meio com um TypeError.
 */
export class ApiError extends Error {
  constructor(status, corpo, { sessaoPerdida = false } = {}) {
    super(mensagemErro(corpo, `Erro ${status}`));
    this.name          = "ApiError";
    this.status        = status;
    this.corpo         = corpo;
    // Sessão perdida já leva o usuário de volta ao login: quem trata o
    // erro não deve mostrar um toast por cima dessa transição.
    this.sessaoPerdida = sessaoPerdida;
  }
}

/** Falha de conexão — o servidor não respondeu. */
export class RedeError extends Error {
  constructor() {
    super("Sem conexão com o servidor.");
    this.name = "RedeError";
  }
}

export const Auth = {
  getToken:   () => localStorage.getItem(TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  isLoggedIn: () => !!localStorage.getItem(TOKEN_KEY),

  setTokens(access, refresh) {
    localStorage.setItem(TOKEN_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  },

  clearTokens() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },

  /**
   * Troca o refresh_token por um access_token novo.
   *
   * As chamadas concorrentes compartilham um único POST /auth/refresh: a
   * carga inicial dispara cinco requisições em paralelo e a troca de mês
   * dispara duas, então um token vencido gerava um refresh por requisição
   * — cada um invalidando o access_token que o anterior tinha acabado de
   * gravar. Guardar a promessa em voo resolve tudo em uma ida ao servidor.
   */
  refresh() {
    if (!_refreshEmVoo) {
      _refreshEmVoo = _executarRefresh().finally(() => { _refreshEmVoo = null; });
    }
    return _refreshEmVoo;
  },

  logout() {
    this.clearTokens();
    _aoPerderSessao();
  },
};

let _refreshEmVoo = null;

async function _executarRefresh() {
  const refreshToken = Auth.getRefresh();
  if (!refreshToken) { Auth.logout(); return false; }

  let resp;
  try {
    resp = await fetch(`${API}/auth/refresh`, {
      method:  "POST",
      headers: { Authorization: `Bearer ${refreshToken}` },
    });
  } catch {
    _aoFalharRede();
    throw new RedeError();
  }

  // Só a recusa do token encerra a sessão: um 429 ou um 5xx passam, e o
  // refresh_token continua valendo para a próxima tentativa.
  if (resp.status === 401 || resp.status === 422) { Auth.logout(); return false; }

  const corpo = await resp.json().catch(() => ({}));
  if (!resp.ok || !corpo.access_token) throw new ApiError(resp.status, corpo);

  localStorage.setItem(TOKEN_KEY, corpo.access_token);
  return true;
}

/** A API recusa o token com 401 — ou 422, quando nem a assinatura confere. */
async function recusouToken(resp) {
  if (resp.status === 401) return true;
  if (resp.status !== 422) return false;
  const corpo = await resp.clone().json().catch(() => ({}));
  return corpo.codigo === "INVALID_TOKEN";
}

/**
 * Toda chamada autenticada passa por aqui.
 *
 * Injeta o header Authorization, e se o access_token expirou tenta o
 * refresh uma única vez antes de reenviar a requisição original — o
 * usuário só é deslogado quando o refresh também falha.
 *
 * Devolve a Response crua: os formulários precisam do corpo do erro para
 * mostrar a mensagem no campo certo. Quem só quer o dado usa `apiJson`,
 * que transforma resposta de erro em exceção.
 */
export async function apiFetch(url, opts = {}) {
  const enviar = () => {
    const headers = {
      "Content-Type": "application/json",
      ...(opts.headers || {}),
    };
    const token = Auth.getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    return fetch(url, { ...opts, headers });
  };

  let resp;
  try {
    resp = await enviar();
  } catch {
    _aoFalharRede();
    throw new RedeError();
  }

  if (!await recusouToken(resp)) return resp;

  const corpo = await resp.json().catch(() => ({}));

  // O refresh relê o token do localStorage, então basta reenviar.
  if (corpo.codigo === "TOKEN_EXPIRED" && await Auth.refresh()) {
    try {
      return await enviar();
    } catch {
      _aoFalharRede();
      throw new RedeError();
    }
  }

  Auth.logout();
  throw new ApiError(resp.status, corpo, { sessaoPerdida: true });
}

/**
 * apiFetch + JSON, para os casos em que só interessa o corpo.
 * Resposta fora da faixa 2xx vira ApiError — nunca um corpo de erro
 * devolvido como se fosse dado.
 */
export async function apiJson(url, opts) {
  const resp = await apiFetch(url, opts);
  const corpo = await resp.json().catch(() => ({}));

  if (!resp.ok) throw new ApiError(resp.status, corpo);
  return corpo;
}

/**
 * Extrai a mensagem de erro da API.
 *
 * O campo `erro` é uma string nas exceções de domínio e um objeto
 * { campo: [mensagens] } quando o Marshmallow rejeita o corpo.
 */
export function mensagemErro(corpo, padrao = "Ocorreu um erro.") {
  const erro = corpo?.erro;
  if (!erro) return padrao;
  if (typeof erro === "string") return erro;
  return Object.values(erro).flat().join(" ") || padrao;
}
