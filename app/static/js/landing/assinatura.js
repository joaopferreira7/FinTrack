/**
 * "A rolagem é o calendário" — o movimento-assinatura da landing (/inicio).
 *
 * O dia do mês é função da rolagem: a cena "Lançar" leva o calendário do dia 1
 * até `data-dia-lancar` (9), e o pico retoma exatamente daí até o dia 30. Cada
 * gasto do mês de demonstração vira um ponto na régua quando o dia chega nele,
 * as barras de limite somam os lançamentos até aquele dia e o alerta aparece no
 * dia em que Alimentação cruza 80% — o mesmo dia que o app calculou
 * (scripts/seed_demo.py → static/landing/demo.json).
 *
 * Sem JS, ou com movimento reduzido, a página mostra o mês já terminado.
 */

const CATEGORIA_DO_PICO = "Alimentação";
const FRACAO_DO_AVISO = 0.8;
const FIM_DO_PICO = 0.9;

const raiz = document.documentElement;
const reduzido = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const estreita = window.matchMedia("(max-width: 760px)");

const limitar = (v, min, max) => Math.min(max, Math.max(min, v));
const moeda = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

function iniciar() {
  const dados = JSON.parse(document.getElementById("demo-dados").textContent);
  const regua = document.getElementById("regua");
  const secLancar = document.getElementById("lancar");
  const secPico = document.getElementById("pico");
  const secIA = document.getElementById("ia");
  if (!regua || !secLancar || !secPico || !secIA) return;

  const totalDias = dados.dias_no_mes;
  const diaLancar = Number(regua.dataset.diaLancar);
  const cat = dados.categorias[CATEGORIA_DO_PICO];
  const diaAviso = cat.dia_aviso;
  const lancamentosDaCategoria = dados.lancamentos.filter((g) => g.categoria === CATEGORIA_DO_PICO);

  const trilho = document.getElementById("regua-trilho");
  const marca = document.getElementById("regua-marca");
  const legenda = document.getElementById("regua-dia");
  const diaGrande = document.getElementById("pico-dia");
  const alerta = document.getElementById("alerta");
  const fecho = document.getElementById("pico-fecho");
  const itensDaRegua = [...regua.querySelectorAll(".regua__dia")];
  const pontos = [...regua.querySelectorAll(".regua__ponto")].map((el) => ({
    el, dia: Number(el.closest(".regua__dia").dataset.dia),
  }));
  const linhas = [...document.querySelectorAll(".razao__linha")].map((el) => ({ el, dia: Number(el.dataset.dia) }));
  const barras = [...document.querySelectorAll("[data-limite]")].map((el) => ({
    el,
    fill: el.querySelector("[data-limite-fill]"),
    valor: el.querySelector("[data-limite-valor]"),
  }));

  let diaAnterior = -1;

  function acumuladoAte(dia) {
    return lancamentosDaCategoria.filter((g) => g.dia <= dia).reduce((soma, g) => soma + g.valor, 0);
  }

  /** Dia (fracionário) do calendário para a posição atual da rolagem. */
  function calcularDia() {
    const altura = window.innerHeight;
    const pico = secPico.getBoundingClientRect();
    if (pico.top <= 0) {
      const percurso = Math.max(secPico.offsetHeight - altura, 1);
      // O dia 30 chega aos 90% da cena: o último trecho fica parado, com o mês fechado.
      const p = limitar(-pico.top / (percurso * FIM_DO_PICO), 0, 1);
      return diaLancar + p * (totalDias - diaLancar);
    }
    // "Lançar" também prende a tela (grade sticky): enquanto ela está presa, o
    // calendário anda de 1 a diaLancar; depois fica parado até o pico encostar no
    // topo e retomar do mesmo dia. A régua nunca dá salto.
    const lancar = secLancar.getBoundingClientRect();
    const percurso = Math.max(secLancar.offsetHeight - altura, 1);
    return 1 + limitar(-lancar.top / percurso, 0, 1) * (diaLancar - 1);
  }

  /** Tudo que depende do dia inteiro (pontos, barras, linhas, alerta). */
  function aplicarDia(dia) {
    pontos.forEach((p) => p.el.classList.toggle("on", p.dia <= dia));
    linhas.forEach((l) => l.el.classList.toggle("on", l.dia <= dia));
    itensDaRegua.forEach((li) => li.classList.toggle("regua__dia--atual", Number(li.dataset.dia) === dia));

    const total = acumuladoAte(dia);
    const fracao = total / cat.limite;
    barras.forEach((b) => {
      b.fill.style.setProperty("--pct", fracao.toFixed(4));
      b.valor.textContent = moeda(total);
      b.el.dataset.estado = fracao >= FRACAO_DO_AVISO ? "aviso" : "ok";
    });

    alerta.classList.toggle("on", dia >= diaAviso);
    fecho.classList.toggle("on", dia >= totalDias);
    legenda.textContent = String(dia);
    diaGrande.textContent = String(dia);
  }

  function posicionarMarca(dia) {
    const posicao = (dia - 0.5) / totalDias;
    marca.style.transform = estreita.matches
      ? `translateX(${(posicao * trilho.offsetWidth).toFixed(1)}px)`
      : `translateY(${(posicao * trilho.offsetHeight - 1).toFixed(1)}px)`;
  }

  function atualizar() {
    const dia = calcularDia();
    const inteiro = limitar(Math.floor(dia + 1e-6), 1, totalDias);
    if (inteiro !== diaAnterior) {
      diaAnterior = inteiro;
      aplicarDia(inteiro);
    }
    posicionarMarca(dia);
    regua.classList.toggle("regua--oculta", secIA.getBoundingClientRect().top < window.innerHeight * 0.5);
  }

  if (reduzido) {
    // Sem movimento: o mês já terminado, tudo à vista.
    aplicarDia(totalDias);
    return;
  }

  let agendado = false;
  const aoRolar = () => {
    if (agendado) return;
    agendado = true;
    requestAnimationFrame(() => { agendado = false; atualizar(); });
  };

  window.addEventListener("scroll", aoRolar, { passive: true });
  window.addEventListener("resize", aoRolar);
  // As fontes mudam a altura das cenas: reposiciona quando terminam de carregar.
  window.addEventListener("load", aoRolar);
  atualizar();
}

/**
 * O botão fixo de "Criar conta" aparece quando o cabeçalho (que já o tem) sai
 * de vista e some quando o fechamento (que tem o botão grande) entra.
 * Vale também no movimento reduzido: é só um convite, não anima nada além do fade.
 */
function convidarAoLongoDaPagina() {
  const botao = document.getElementById("cta-fixo");
  const topo = document.querySelector(".topo");
  const fecho = document.getElementById("comecar");
  if (!botao || !topo || !fecho) return;

  let topoVisivel = true;
  let fechoVisivel = false;
  const atualizar = () => botao.classList.toggle("cta-fixo--visivel", !topoVisivel && !fechoVisivel);

  new IntersectionObserver(([e]) => { topoVisivel = e.isIntersecting; atualizar(); }).observe(topo);
  new IntersectionObserver(([e]) => { fechoVisivel = e.isIntersecting; atualizar(); }, { threshold: 0.35 }).observe(fecho);
}

raiz.classList.add("js-ativo");
iniciar();
convidarAoLongoDaPagina();
