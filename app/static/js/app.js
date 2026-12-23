/**
 * FinTrack — ponto de entrada.
 *
 * Este arquivo só faz a ligação: registra as ações do HTML, conecta os
 * módulos entre si e dispara a carga inicial. Nenhuma regra de tela mora
 * aqui — cada uma vive no seu módulo em features/.
 *
 * Antes era um único app.js de 947 linhas com 12 variáveis globais e 45
 * funções que o HTML chamava por onclick.
 */

import { ApiError, Auth, aoFalharRede, aoPerderSessao } from "./core/api.js";
import { iniciarRoteadorDeAcoes, registrarAcoes } from "./core/actions.js";
import { $ } from "./core/dom.js";
import { aoMudarPeriodo, iniciarSeletorDePeriodo } from "./core/periodo.js";
import {
  abrirModal,
  falhaAoCarregar,
  fecharModal,
  iniciarComportamentoDeModais,
  mostrarAvisoPendente,
  mostrarPagina,
  mostrarTelaApp,
  mostrarTelaAuth,
  registrarPagina,
  toast,
  voltarAoLogin,
} from "./core/ui.js";

import * as alertas    from "./features/alertas.js";
import * as auth       from "./features/auth.js";
import * as categorias from "./features/categorias.js";
import * as conta      from "./features/conta.js";
import * as dashboard  from "./features/dashboard.js";
import * as exclusao   from "./features/exclusao.js";
import * as gastos     from "./features/gastos.js";
import * as ia         from "./features/ia.js";
import * as onboarding from "./features/onboarding.js";
import * as receitas   from "./features/receitas.js";
import * as recorrencias from "./features/recorrencias.js";

/* ── Ações declaradas no HTML via data-action ──────────── */

registrarAcoes({
  // Autenticação
  "login":              ()    => auth.login($("btn-login")),
  "registrar":          ()    => auth.registrar($("btn-registrar")),
  "form-registro":      ()    => auth.mostrarFormRegistro(),
  "form-login":         ()    => auth.mostrarFormLogin(),
  "alternar-senha":     (btn) => auth.alternarSenha(btn),
  "logout":            ()    => auth.logout(),
  "abrir-esqueci":      ()    => auth.abrirEsqueciSenha(),
  "fechar-esqueci":     ()    => auth.fecharEsqueciSenha(),
  "enviar-reset":       ()    => auth.enviarLinkReset($("btn-enviar-reset")),

  // Navegação
  "mostrar-pagina":     (btn) => { fecharModal("modal-mais"); mostrarPagina(btn.dataset.page); },
  "abrir-mais":         ()    => abrirModal("modal-mais"),
  // Atalhos dentro das telas: navegam sem virar "item de menu ativo".
  "ir-para":            (btn) => mostrarPagina(btn.dataset.page),

  // Gastos
  "salvar-gasto":       ()    => gastos.registrarGasto($("btn-salvar-gasto")),
  "abrir-edicao":       (btn) => { gastos.abrirEdicao(btn); alertas.carregarAlertas(); },
  "salvar-edicao":      ()    => gastos.salvarEdicao($("btn-salvar-edicao")),
  "exportar-gastos":    (btn) => gastos.exportarGastos(btn),

  // Receitas
  "salvar-receita":         ()    => receitas.registrarReceita($("btn-salvar-receita")),
  "abrir-edicao-receita":   (btn) => receitas.abrirEdicao(btn),
  "salvar-edicao-receita":  ()    => receitas.salvarEdicao($("btn-salvar-edicao-receita")),
  "exportar-receitas":      (btn) => receitas.exportarReceitas(btn),

  // Recorrências
  "salvar-recorrencia":     ()    => recorrencias.criarRecorrencia($("btn-salvar-recorrencia")),
  "alternar-recorrencia":   (btn) => recorrencias.alternarRecorrencia(btn),
  "abrir-edicao-recorrencia":  (btn) => recorrencias.abrirEdicao(btn),
  "salvar-edicao-recorrencia": ()    => recorrencias.salvarEdicao($("btn-salvar-edicao-recorrencia")),

  // Minha conta
  "salvar-nome":             ()    => conta.salvarNome($("btn-salvar-nome")),
  "trocar-senha":            ()    => conta.trocarSenha($("btn-trocar-senha")),
  "exportar-dados":          (btn) => conta.exportarDados(btn),
  "abrir-excluir-conta":     ()    => conta.abrirExclusaoConta(),
  "confirmar-excluir-conta": ()    => conta.confirmarExclusaoConta($("btn-excluir-conta")),

  // Exclusão (gastos e categorias)
  "abrir-exclusao":     (btn) => exclusao.abrirConfirmacao(btn),
  "fechar-exclusao":    ()    => exclusao.fecharConfirmacao(),
  "confirmar-exclusao": ()    => exclusao.confirmarExclusao(),

  // Categorias
  "abrir-modal-categoria": ()    => categorias.abrirModalCategoria(),
  "abrir-edicao-categoria": (btn) => categorias.abrirEdicaoCategoria(btn),
  "salvar-categoria":      ()    => categorias.salvarCategoria($("btn-salvar-categoria")),

  // Alertas
  "marcar-alerta-lido": (btn) => alertas.marcarAlertaLido(btn),
  "limpar-alertas":     ()    => alertas.limparAlertasLidos(),

  // IA
  "analisar-ia":        (btn) => ia.analisarMes(btn),
  "dica-ia":            (btn) => ia.pedirDica(btn),
  "enviar-chat":        ()    => ia.enviarMensagemChat(),
  "limpar-chat":        ()    => ia.limparChat(),

  // Onboarding
  "ob-passo":           (btn) => onboarding.irParaPasso(Number(btn.dataset.para)),
  "ob-selecionar":      (btn) => onboarding.selecionarOpcao(btn),
  "ob-avancar":         (btn) => onboarding.avancarPasso(btn),
  "ob-gerar-limites":   (btn) => onboarding.gerarLimites(btn),
  "ob-aplicar-limites": (btn) => onboarding.aplicarLimites(btn),
  "ob-pular":           ()    => onboarding.pularOnboarding(),
  "ob-concluir":        ()    => onboarding.concluirOnboarding(),

  // Fechamento genérico de modal: data-modal diz qual.
  "fechar-modal":       (btn) => $(btn.dataset.modal)?.classList.remove("open"),
});

/* ── Ligações entre módulos ────────────────────────────── */

// Um gasto alterado muda os totais e pode gerar alerta. Devolve os alertas novos.
const recarregarResumo = async () => {
  const [, novos] = await Promise.all([
    dashboard.carregarDashboard(),
    alertas.carregarAlertas(),
  ]);
  return novos;
};
gastos.aoMudarGastos(recarregarResumo);
receitas.aoMudarReceitas(() => dashboard.carregarDashboard());
// Limite, ícone ou exclusão de categoria aparecem no resumo e nos gastos.
categorias.aoMudarCategorias(() => Promise.all([recarregarResumo(), gastos.carregarGastos()]));
// Uma recorrência nova pode lançar o mês corrente na hora.
recorrencias.aoMudarRecorrencias(recarregarResumo);

// Trocar o mês recarrega o que depende dele.
aoMudarPeriodo(() => {
  dashboard.carregarDashboard();
  gastos.carregarGastos();
  receitas.carregarReceitas();
  ia.limparAnalise();
});

onboarding.aoConcluirOnboarding(() => dashboard.carregarDashboard());
auth.aoEntrar(() => iniciarAplicacao());
auth.iniciarFormulariosDeAuth();

// Logout ou sessão recusada: recarrega, para nada sobrar para o próximo login.
aoPerderSessao(() => voltarAoLogin());
aoFalharRede(()   => toast("Sem conexão com o servidor.", true));

// Quem salva algo não trata a falha do refresh (429, 5xx): sem isto o botão
// só voltaria ao normal, sem dizer nada. falhaAoCarregar ignora sessão perdida.
window.addEventListener("unhandledrejection", (ev) => {
  if (ev.reason instanceof ApiError) falhaAoCarregar(ev.reason, "a resposta do servidor");
});

// Cada página recarrega os próprios dados ao virar a ativa.
registrarPagina("dashboard",  dashboard.carregarDashboard);
// Quem vai anotar um gasto começa já no primeiro campo. Os alertas são renovados
// aqui (e ao abrir a edição) para que só o que surgir depois seja atribuído ao gasto.
registrarPagina("registrar",  () => { $("f-desc").focus(); alertas.carregarAlertas(); });
registrarPagina("gastos",     gastos.carregarGastos);
registrarPagina("alertas",    alertas.carregarAlertas);
registrarPagina("categorias", categorias.carregarListaCategorias);
registrarPagina("receitas",   receitas.carregarReceitas);
registrarPagina("recorrencias", recorrencias.carregarRecorrencias);
registrarPagina("conta",      conta.carregarConta);

/* ── Inicialização ─────────────────────────────────────── */

async function iniciarAplicacao() {
  iniciarSeletorDePeriodo();
  gastos.prepararFormulario();
  receitas.prepararFormulario();

  // Categorias primeiro: os selects de gasto dependem delas. Se falhar, as
  // demais telas ainda carregam — cada uma avisa da própria falha.
  try {
    await categorias.carregarCategorias();
  } catch (e) {
    falhaAoCarregar(e, "suas categorias");
  }

  await Promise.all([
    dashboard.carregarDashboard(),
    gastos.carregarGastos(),
    alertas.carregarAlertas(),
  ]);

  onboarding.verificarOnboarding();
}

document.addEventListener("DOMContentLoaded", () => {
  iniciarRoteadorDeAcoes();
  iniciarComportamentoDeModais();

  // Fora de iniciarAplicacao, que também roda a cada login: aqui é uma vez só.
  $("filtro-cat")?.addEventListener("change", () => gastos.carregarGastos());
  $("rec-tipo")?.addEventListener("change", () => recorrencias.aoTrocarTipo());
  gastos.ligarBuscaGastos();
  receitas.ligarBuscaReceitas();

  if (Auth.isLoggedIn()) {
    mostrarTelaApp();
    // Sessão vinda do localStorage: o nome do usuário não está na tela.
    auth.restaurarSessao().catch((e) => falhaAoCarregar(e, "seu perfil"));
    iniciarAplicacao();
  } else {
    mostrarTelaAuth();
    // A landing (/inicio) aponta para "/#criar-conta": abre direto no cadastro.
    if (window.location.hash === "#criar-conta") auth.mostrarFormRegistro();
  }
  mostrarAvisoPendente();
});
