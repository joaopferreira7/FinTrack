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

import { Auth, aoFalharRede, aoPerderSessao } from "./core/api.js";
import { iniciarRoteadorDeAcoes, registrarAcoes } from "./core/actions.js";
import { $ } from "./core/dom.js";
import { aoMudarPeriodo, iniciarSeletorDePeriodo } from "./core/periodo.js";
import {
  falhaAoCarregar,
  iniciarComportamentoDeModais,
  mostrarPagina,
  mostrarTelaApp,
  mostrarTelaAuth,
  registrarPagina,
  toast,
} from "./core/ui.js";

import * as alertas    from "./features/alertas.js";
import * as auth       from "./features/auth.js";
import * as categorias from "./features/categorias.js";
import * as dashboard  from "./features/dashboard.js";
import * as exclusao   from "./features/exclusao.js";
import * as gastos     from "./features/gastos.js";
import * as ia         from "./features/ia.js";
import * as onboarding from "./features/onboarding.js";

/* ── Ações declaradas no HTML via data-action ──────────── */

registrarAcoes({
  // Autenticação
  "login":              ()    => auth.login($("btn-login")),
  "registrar":          ()    => auth.registrar($("btn-registrar")),
  "form-registro":      ()    => auth.mostrarFormRegistro(),
  "form-login":         ()    => auth.mostrarFormLogin(),
  "logout":             ()    => auth.logout(),
  "abrir-esqueci":      ()    => auth.abrirEsqueciSenha(),
  "fechar-esqueci":     ()    => auth.fecharEsqueciSenha(),
  "enviar-reset":       ()    => auth.enviarLinkReset($("btn-enviar-reset")),

  // Navegação
  "mostrar-pagina":     (btn) => mostrarPagina(btn.dataset.page),

  // Gastos
  "salvar-gasto":       (btn) => gastos.registrarGasto(btn),
  "abrir-edicao":       (btn) => gastos.abrirEdicao(btn),
  "salvar-edicao":      (btn) => gastos.salvarEdicao(btn),

  // Exclusão (gastos e categorias)
  "abrir-exclusao":     (btn) => exclusao.abrirConfirmacao(btn),
  "fechar-exclusao":    ()    => exclusao.fecharConfirmacao(),
  "confirmar-exclusao": ()    => exclusao.confirmarExclusao(),

  // Categorias
  "abrir-modal-categoria": ()    => categorias.abrirModalCategoria(),
  "salvar-categoria":      (btn) => categorias.salvarCategoria(btn),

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

// Um gasto alterado muda os totais e pode gerar alerta.
gastos.aoMudarGastos(() => Promise.all([
  dashboard.carregarDashboard(),
  alertas.carregarAlertas(),
]));

// Trocar o mês recarrega o que depende dele.
aoMudarPeriodo(() => {
  dashboard.carregarDashboard();
  gastos.carregarGastos();
});

onboarding.aoConcluirOnboarding(() => dashboard.carregarDashboard());
auth.aoEntrar(() => iniciarAplicacao());

// A sessão só cai de vez depois do refresh falhar; aí voltamos ao login.
aoPerderSessao(() => mostrarTelaAuth());
aoFalharRede(()   => toast("❌ Sem conexão com o servidor.", true));

// Cada página recarrega os próprios dados ao virar a ativa.
registrarPagina("dashboard",  dashboard.carregarDashboard);
registrarPagina("gastos",     gastos.carregarGastos);
registrarPagina("alertas",    alertas.carregarAlertas);
registrarPagina("categorias", categorias.carregarListaCategorias);

/* ── Inicialização ─────────────────────────────────────── */

async function iniciarAplicacao() {
  iniciarSeletorDePeriodo();
  gastos.prepararFormulario();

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

  // Fora de iniciarAplicacao: sair e entrar de novo sem recarregar a página
  // chamaria a função outra vez, e o filtro passaria a listar duas vezes.
  $("filtro-cat")?.addEventListener("change", () => gastos.carregarGastos());

  if (Auth.isLoggedIn()) {
    mostrarTelaApp();
    // Sessão vinda do localStorage: o nome do usuário não está na tela.
    auth.restaurarSessao().catch((e) => falhaAoCarregar(e, "seu perfil"));
    iniciarAplicacao();
  } else {
    mostrarTelaAuth();
  }
});
