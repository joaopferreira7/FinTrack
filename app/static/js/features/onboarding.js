/** Onboarding: perfil financeiro e limites sugeridos pela IA. */

import { API, apiFetch, mensagemErro } from "../core/api.js";
import { $, $$, comBotaoOcupado, el, render } from "../core/dom.js";
import { fecharModal, toast } from "../core/ui.js";
import { carregarCategorias, getCategorias } from "./categorias.js";

const TOTAL_PASSOS = 6;

const perfil = { situacao: "", objetivo: "", salario: null };

/* Ao fechar, o dashboard precisa refletir os limites recém-aplicados. */
let _aoConcluir = () => {};
export function aoConcluirOnboarding(fn) { _aoConcluir = fn; }

/** Abre o assistente se o usuário ainda não passou por ele. */
export async function verificarOnboarding() {
  try {
    const resp = await apiFetch(`${API}/perfil/`);
    if (!resp.ok) return;

    const dados = await resp.json();
    if (!dados.onboarding_completo) $("modal-onboarding").classList.add("open");
  } catch {
    /* Falha aqui nunca deve impedir o uso do app. */
  }
}

export function irParaPasso(numero) {
  for (let i = 1; i <= TOTAL_PASSOS; i++) {
    $(`ob-step-${i}`)?.classList.toggle("u-hidden", i !== numero);
  }
}

/** Marca o cartão escolhido e guarda o valor no campo oculto. */
export function selecionarOpcao(btn) {
  const grupo = btn.closest(".ob-options");
  $$(".ob-option", grupo).forEach((b) => {
    const selecionado = b === btn;
    b.classList.toggle("selected", selecionado);
    b.setAttribute("aria-pressed", String(selecionado));
  });
  $(btn.dataset.campo).value = btn.dataset.val;
}

export function avancarPasso(btn) {
  const { de, para, campo, erro } = btn.dataset;
  const valor = $(campo).value;

  if (!valor) { toast(erro, true); return; }

  if (campo === "ob-situacao") perfil.situacao = valor;
  if (campo === "ob-objetivo") perfil.objetivo = valor;

  irParaPasso(Number(para) || Number(de) + 1);
}

export async function gerarLimites(btn) {
  perfil.salario = parseFloat($("ob-salario").value) || null;

  await comBotaoOcupado(btn, "⏳ Consultando IA...", async () => {
    const resp = await apiFetch(`${API}/ia/sugerir-limites`, {
      method: "POST",
      body:   JSON.stringify(perfil),
    });
    const dados = await resp.json().catch(() => ({}));

    // Falha (limite de uso, IA fora do ar): fica no passo, para tentar de novo.
    if (!resp.ok) {
      toast(mensagemErro(dados, "Não foi possível gerar as sugestões."), true);
      return;
    }

    irParaPasso(5);
    renderPreview(dados.sugestoes || {}, dados.explicacao || "");
  });
}

function renderPreview(sugestoes, explicacao) {
  $("ob-explicacao").textContent = explicacao;

  const container = $("ob-limites-preview");
  const entradas  = Object.entries(sugestoes);

  if (!entradas.length) {
    render(container, el("p", {
      class: "ob-hint",
      text:  "A IA não conseguiu gerar sugestões. Você pode configurar os limites manualmente em Categorias.",
    }));
    return;
  }

  const categorias = getCategorias();

  render(container, entradas.map(([nome, valor]) => {
    const cat = categorias.find((c) => c.nome === nome);
    return el("div", { class: "ob-limit-row" },
      el("span", { class: "ob-lim-label", text: cat ? `${cat.icone} ${nome}` : nome }),
      el("span", { class: "u-muted u-sm", text: "R$" }),
      el("input", {
        type: "number", min: "0", step: "50",
        value: valor,
        "aria-label": `Limite mensal para ${nome}`,
        data: { cat: nome },
      }),
    );
  }));
}

export async function aplicarLimites(btn) {
  const limites = {};
  for (const input of $$("#ob-limites-preview input")) {
    const valor = parseFloat(input.value);
    if (Number.isFinite(valor) && valor >= 0) limites[input.dataset.cat] = valor;
  }

  if (!Object.keys(limites).length) {
    toast("Nenhum limite para aplicar", true);
    return;
  }

  await comBotaoOcupado(btn, "⏳ Aplicando...", async () => {
    const resp = await apiFetch(`${API}/ia/aplicar-limites`, {
      method: "POST",
      body:   JSON.stringify({ limites, ...perfil }),
    });

    if (!resp.ok) { toast("Erro ao aplicar limites", true); return; }

    irParaPasso(6);
    await carregarCategorias();
  });
}

export async function pularOnboarding() {
  // Marca como concluído para o assistente não reaparecer a cada login.
  await apiFetch(`${API}/perfil/`, {
    method: "PUT",
    body:   JSON.stringify({ onboarding_completo: true }),
  }).catch(() => {});

  concluirOnboarding();
}

export function concluirOnboarding() {
  fecharModal("modal-onboarding");
  _aoConcluir();
}
