/**
 * Minha conta: nome, troca de senha, portabilidade (LGPD) e exclusão.
 */

import { API, Auth, apiFetch, apiJson, mensagemErro } from "../core/api.js";
import { $, comBotaoOcupado } from "../core/dom.js";
import { baixarArquivo } from "../core/download.js";
import { abrirModal, falhaAoCarregar, fecharModal, mostrarTelaAuth, toast } from "../core/ui.js";

export async function carregarConta() {
  try {
    const usuario = await apiJson(`${API}/auth/me`);
    $("conta-nome").value  = usuario.nome;
    $("conta-email").value = usuario.email;
  } catch (e) {
    falhaAoCarregar(e, "seus dados");
  }
}

async function enviar(url, metodo, corpo) {
  const resp  = await apiFetch(url, { method: metodo, body: JSON.stringify(corpo) });
  const dados = await resp.json().catch(() => ({}));
  return { ok: resp.ok, dados };
}

export async function salvarNome(btn) {
  const nome = $("conta-nome").value.trim();
  if (nome.length < 2) { toast("O nome precisa ter pelo menos 2 letras", true); return; }

  await comBotaoOcupado(btn, "⏳ Salvando...", async () => {
    const { ok, dados } = await enviar(`${API}/conta/`, "PUT", { nome });
    if (!ok) { toast(mensagemErro(dados, "Erro ao salvar"), true); return; }
    $("user-nome").textContent = dados.nome;
    toast("✔ Nome atualizado!");
  });
}

export async function trocarSenha(btn) {
  const senhaAtual = $("conta-senha-atual").value;
  const novaSenha  = $("conta-senha-nova").value;
  const confirma   = $("conta-senha-confirma").value;

  if (!senhaAtual || !novaSenha) { toast("Preencha a senha atual e a nova", true); return; }
  if (novaSenha !== confirma)    { toast("A confirmação não confere com a nova senha", true); return; }

  await comBotaoOcupado(btn, "⏳ Trocando...", async () => {
    const { ok, dados } = await enviar(`${API}/conta/senha`, "POST", {
      senha_atual: senhaAtual,
      nova_senha:  novaSenha,
    });
    if (!ok) { toast(mensagemErro(dados, "Erro ao trocar a senha"), true); return; }

    // As outras sessões caíram; esta continua com os tokens novos.
    Auth.setTokens(dados.access_token, dados.refresh_token);
    for (const id of ["conta-senha-atual", "conta-senha-nova", "conta-senha-confirma"]) $(id).value = "";
    toast("✔ Senha trocada. Outros dispositivos foram desconectados.");
  });
}

export async function exportarDados(btn) {
  await comBotaoOcupado(btn, "⏳ Gerando...", async () => {
    try {
      await baixarArquivo(`${API}/conta/exportar`, "fintrack-meus-dados.json");
    } catch (e) {
      falhaAoCarregar(e, "a exportação");
    }
  });
}

export function abrirExclusaoConta() {
  $("excluir-conta-senha").value = "";
  abrirModal("modal-excluir-conta");
}

export async function confirmarExclusaoConta(btn) {
  const senha = $("excluir-conta-senha").value;
  if (!senha) { toast("Digite sua senha para confirmar", true); return; }

  await comBotaoOcupado(btn, "⏳ Excluindo...", async () => {
    const { ok, dados } = await enviar(`${API}/conta/`, "DELETE", { senha });
    if (!ok) { toast(mensagemErro(dados, "Erro ao excluir a conta"), true); return; }

    fecharModal("modal-excluir-conta");
    Auth.clearTokens();
    mostrarTelaAuth();
    toast("Sua conta e todos os seus dados foram excluídos.");
  });
}
