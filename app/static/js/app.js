/* ── STATE ── */
let chartLinha = null;
let chartPizza = null;
let categorias = [];
let chatHistorico = [];
const now = new Date();

/* ── SEGURANÇA: sanitização de HTML ── */
/**
 * Escapa caracteres especiais HTML para prevenir XSS.
 * Use SEMPRE que inserir dados do servidor/usuário via innerHTML.
 */
function escapeHtml(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/* ── INIT ── */
document.addEventListener('DOMContentLoaded', () => {
  initMonthPicker();
  loadCategorias().then(() => {
    loadDashboard();
    loadGastos();
    loadAlertas();
    loadCatsList();
    verificarOnboarding();
  });
  document.getElementById('f-data').value = now.toISOString().slice(0, 10);

  // Enviar chat com Enter
  const chatInput = document.getElementById('chat-input');
  if (chatInput) {
    chatInput.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviarChat(); }
    });
  }

  // Fechar modais clicando fora deles
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', e => {
      if (e.target === overlay) overlay.classList.remove('open');
    });
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-overlay.open').forEach(o => o.classList.remove('open'));
      fecharModalDelete();
    }
  });
});

/* ── NAVIGATION ── */
// Recebe o próprio botão como parâmetro — evita dependência do `event` global implícito
function showPage(name, btn) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('page-' + name).classList.add('active');
  if (btn) btn.classList.add('active');
  if (name === 'gastos')      loadGastos();
  if (name === 'alertas')     loadAlertas();
  if (name === 'categorias')  loadCatsList();
  if (name === 'dashboard')   loadDashboard();
}

/* ── TOAST ── */
function toast(msg, error = false) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'show' + (error ? ' error' : '');
  setTimeout(() => t.className = '', 3000);
}

/* ── FETCH COM TRATAMENTO DE ERRO ── */
async function apiFetch(url, opts = {}) {
  try {
    const r = await fetch(url, opts);
    return r;
  } catch (err) {
    toast('❌ Sem conexão com o servidor. Verifique se o app está rodando.', true);
    throw err;
  }
}

/* ── MONTH PICKER ── */
function initMonthPicker() {
  const selMes = document.getElementById('sel-mes');
  const selAno = document.getElementById('sel-ano');
  selMes.value = now.getMonth() + 1;
  for (let y = now.getFullYear(); y >= now.getFullYear() - 3; y--) {
    const o = document.createElement('option');
    o.value = y; o.textContent = y;
    selAno.appendChild(o);
  }
}

function getMes() { return +document.getElementById('sel-mes').value; }
function getAno() { return +document.getElementById('sel-ano').value; }

/* ── CATEGORIAS ── */
async function loadCategorias() {
  const r = await apiFetch('/api/categorias/');
  categorias = await r.json();
  populateCatSelects();
}

function populateCatSelects() {
  ['f-cat', 'filtro-cat', 'edit-cat'].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    const isFilter = id === 'filtro-cat';
    sel.innerHTML = isFilter ? '<option value="">Todas categorias</option>' : '';
    categorias.forEach(c => {
      const o = document.createElement('option');
      o.value = c.id;
      // textContent é seguro — não interpreta HTML
      o.textContent = `${c.icone} ${c.nome}`;
      sel.appendChild(o);
    });
  });
}

async function loadCatsList() {
  await loadCategorias();
  const list = document.getElementById('cats-list');
  if (!categorias.length) {
    list.innerHTML = '<div class="empty"><div class="empty-icon">🏷️</div><div class="empty-text">Nenhuma categoria</div></div>';
    return;
  }

  // Constrói itens via DOM (evita XSS via innerHTML com dados do servidor)
  list.innerHTML = '';
  categorias.forEach(c => {
    const item = document.createElement('div');
    item.className = 'gasto-item';

    const icone = document.createElement('span');
    icone.className = 'gasto-icone';
    icone.textContent = c.icone;

    const info = document.createElement('div');
    info.className = 'gasto-info';

    const desc = document.createElement('div');
    desc.className = 'gasto-desc';
    desc.textContent = c.nome;

    const meta = document.createElement('div');
    meta.className = 'gasto-meta';
    meta.style.color = c.cor;
    meta.textContent = `limite: R$ ${fmtNum(c.limite_mensal)}`;

    info.appendChild(desc);
    info.appendChild(meta);

    const actions = document.createElement('div');
    actions.className = 'gasto-actions';

    const btnDel = document.createElement('button');
    btnDel.className = 'btn btn-danger';
    btnDel.type = 'button';
    btnDel.textContent = '🗑';
    btnDel.dataset.id = c.id;
    btnDel.dataset.label = `${c.icone} ${c.nome}`;
    btnDel.dataset.type = 'categoria';
    btnDel.addEventListener('click', () => abrirModalDelete(btnDel));

    actions.appendChild(btnDel);
    item.appendChild(icone);
    item.appendChild(info);
    item.appendChild(actions);
    list.appendChild(item);
  });
}

function openModalCat() {
  document.getElementById('modal-cat').classList.add('open');
}
function closeModalCat() {
  document.getElementById('modal-cat').classList.remove('open');
}

async function salvarCategoria() {
  const payload = {
    nome:         document.getElementById('mc-nome').value.trim(),
    icone:        document.getElementById('mc-icone').value || '📦',
    cor:          document.getElementById('mc-cor').value,
    limite_mensal: parseFloat(document.getElementById('mc-limite').value) || 0,
  };
  if (!payload.nome) { toast('Informe o nome da categoria', true); return; }

  const r = await apiFetch('/api/categorias/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (r.ok) {
    toast('✔ Categoria criada!');
    closeModalCat();
    document.getElementById('mc-nome').value = '';
    document.getElementById('mc-icone').value = '';
    await loadCategorias();
    loadCatsList();
  } else {
    const e = await r.json();
    toast(e.erro || 'Erro ao criar categoria', true);
  }
}

async function _executarDeletarCategoria(id) {
  const r = await apiFetch(`/api/categorias/${id}`, { method: 'DELETE' });
  if (r.ok) { toast('Categoria removida'); await loadCategorias(); loadCatsList(); }
  else toast('Erro ao remover categoria', true);
}

/* ── DASHBOARD ── */
async function loadDashboard() {
  const mes = getMes(), ano = getAno();
  const r = await apiFetch(`/api/dashboard/?mes=${mes}&ano=${ano}`);
  const d = await r.json();

  document.getElementById('d-total').textContent = 'R$ ' + fmtNum(d.total_mes);
  document.getElementById('d-qtd').textContent = `${d.quantidade_gastos} transações`;
  document.getElementById('d-alertas').textContent = d.alertas_pendentes;

  const badge = document.getElementById('badge-alertas');
  badge.textContent = d.alertas_pendentes;
  badge.style.display = d.alertas_pendentes > 0 ? 'inline-block' : 'none';

  document.getElementById('d-maior-cat').textContent = '—';
  document.getElementById('d-maior-val').textContent = '—';

  if (d.por_categoria.length) {
    const maior = d.por_categoria.reduce((a, b) => a.total > b.total ? a : b);
    // textContent é seguro aqui
    document.getElementById('d-maior-cat').textContent = `${maior.categoria.icone} ${maior.categoria.nome}`;
    document.getElementById('d-maior-val').textContent = `R$ ${fmtNum(maior.total)} (${maior.percentual}%)`;
  }

  const estourados = d.por_categoria.filter(c => c.uso_limite_pct >= 100).length;
  document.getElementById('d-estourados').textContent = estourados;

  renderChartLinha(d.por_dia);
  renderChartPizza(d.por_categoria);
  renderCatLimits(d.por_categoria);
}

function renderChartLinha(dados) {
  const ctx = document.getElementById('chart-linha').getContext('2d');
  if (chartLinha) chartLinha.destroy();
  chartLinha = new Chart(ctx, {
    type: 'line',
    data: {
      labels: dados.map(d => d.data.slice(8)),
      datasets: [{
        label: 'Gastos (R$)',
        data: dados.map(d => d.total),
        borderColor: '#10b981',
        backgroundColor: 'rgba(16,185,129,.12)',
        fill: true,
        tension: 0.4,
        pointBackgroundColor: '#10b981',
        pointRadius: 4,
      }]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: '#1e2d47' }, ticks: { color: '#64748b', font: { family: 'DM Mono' } } },
        y: { grid: { color: '#1e2d47' }, ticks: { color: '#64748b', font: { family: 'DM Mono' }, callback: v => 'R$' + v } },
      }
    }
  });
}

function renderChartPizza(dados) {
  const ctx = document.getElementById('chart-pizza').getContext('2d');
  if (chartPizza) chartPizza.destroy();
  if (!dados.length) return;
  chartPizza = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: dados.map(d => d.categoria.nome),
      datasets: [{
        data: dados.map(d => d.total),
        backgroundColor: dados.map(d => d.categoria.cor),
        borderWidth: 0,
        hoverOffset: 8,
      }]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { position: 'right', labels: { color: '#e2e8f0', font: { family: 'DM Mono', size: 12 }, padding: 16 } }
      },
      cutout: '65%',
    }
  });
}

function renderCatLimits(dados) {
  const body = document.getElementById('cat-limits-body');
  if (!dados.length) {
    body.innerHTML = '<tr><td colspan="4" style="color:var(--muted);text-align:center;padding:20px">Sem dados</td></tr>';
    return;
  }
  // Usa escapeHtml nos dados que vêm do servidor
  body.innerHTML = dados.map(c => {
    const pct = Math.min(c.uso_limite_pct, 100);
    const cor = pct >= 100 ? 'var(--red)' : pct >= 80 ? 'var(--yellow)' : 'var(--green)';
    return `<tr class="cat-row">
      <td>${escapeHtml(c.categoria.icone)} ${escapeHtml(c.categoria.nome)}</td>
      <td style="font-family:var(--mono)">R$ ${fmtNum(c.total)}</td>
      <td style="font-family:var(--mono);color:var(--muted)">${c.limite_mensal > 0 ? 'R$ ' + fmtNum(c.limite_mensal) : '—'}</td>
      <td style="min-width:120px">
        ${c.limite_mensal > 0 ? `
          <span style="font-family:var(--mono);font-size:12px;color:${cor}">${escapeHtml(String(c.uso_limite_pct))}%</span>
          <div class="progress-bar"><div class="progress-fill" style="width:${pct}%;background:${cor}"></div></div>
        ` : '<span style="color:var(--muted);font-size:12px">sem limite</span>'}
      </td>
    </tr>`;
  }).join('');
}

/* ── GASTOS ── */
async function loadGastos() {
  const catId = document.getElementById('filtro-cat').value;
  const mes = getMes(), ano = getAno();
  let url = `/api/gastos/?mes=${mes}&ano=${ano}`;
  if (catId) url += `&categoria_id=${catId}`;
  const r = await apiFetch(url);
  const gastos = await r.json();
  const list = document.getElementById('gastos-list');

  if (!gastos.length) {
    list.innerHTML = '<div class="empty"><div class="empty-icon">📭</div><div class="empty-text">Nenhum gasto registrado neste período</div></div>';
    return;
  }

  // Constrói itens via DOM para evitar XSS (descricao é input do usuário)
  list.innerHTML = '';
  gastos.forEach(g => {
    const item = document.createElement('div');
    item.className = 'gasto-item';

    const icone = document.createElement('span');
    icone.className = 'gasto-icone';
    icone.textContent = g.categoria?.icone || '📦';

    const info = document.createElement('div');
    info.className = 'gasto-info';

    const desc = document.createElement('div');
    desc.className = 'gasto-desc';
    desc.textContent = g.descricao;  // textContent — seguro contra XSS

    const meta = document.createElement('div');
    meta.className = 'gasto-meta';
    meta.textContent = `${g.categoria?.nome || '—'} · ${fmtDate(g.data)}`;

    info.appendChild(desc);
    info.appendChild(meta);

    const valor = document.createElement('div');
    valor.className = 'gasto-valor';
    valor.textContent = `- R$ ${fmtNum(g.valor)}`;

    const actions = document.createElement('div');
    actions.className = 'gasto-actions';

    const btnEdit = document.createElement('button');
    btnEdit.className = 'btn btn-ghost';
    btnEdit.type = 'button';
    btnEdit.style.cssText = 'padding:6px 12px;font-size:12px';
    btnEdit.textContent = '✏';
    // Armazena dados no botão para evitar injeção via onclick string
    btnEdit.dataset.id = g.id;
    btnEdit.dataset.descricao = g.descricao;
    btnEdit.dataset.valor = g.valor;
    btnEdit.dataset.data = g.data;
    btnEdit.dataset.categoriaId = g.categoria_id;
    btnEdit.addEventListener('click', () => abrirEdicao(
      btnEdit.dataset.id,
      btnEdit.dataset.descricao,
      btnEdit.dataset.valor,
      btnEdit.dataset.data,
      btnEdit.dataset.categoriaId,
    ));

    const btnDel = document.createElement('button');
    btnDel.className = 'btn btn-danger';
    btnDel.type = 'button';
    btnDel.textContent = '🗑';
    btnDel.dataset.id = g.id;
    btnDel.dataset.label = g.descricao;
    btnDel.dataset.type = 'gasto';
    btnDel.addEventListener('click', () => abrirModalDelete(btnDel));

    actions.appendChild(btnEdit);
    actions.appendChild(btnDel);

    item.appendChild(icone);
    item.appendChild(info);
    item.appendChild(valor);
    item.appendChild(actions);
    list.appendChild(item);
  });
}

async function registrarGasto() {
  const btn = document.getElementById('btn-salvar-gasto');
  const payload = {
    descricao:    document.getElementById('f-desc').value.trim(),
    valor:        parseFloat(document.getElementById('f-valor').value),
    data:         document.getElementById('f-data').value,
    categoria_id: parseInt(document.getElementById('f-cat').value),
  };
  if (!payload.descricao || !payload.valor || !payload.categoria_id) {
    toast('Preencha todos os campos', true);
    return;
  }

  // Desabilita botão para evitar duplo clique
  if (btn) { btn.disabled = true; btn.textContent = '⏳ Salvando...'; }
  try {
    const r = await apiFetch('/api/gastos/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (r.ok) {
      toast('✔ Gasto registrado!');
      document.getElementById('f-desc').value = '';
      document.getElementById('f-valor').value = '';
      loadGastos();
      loadDashboard();
      loadAlertas();
    } else {
      const e = await r.json();
      toast(e.erro || 'Erro ao salvar', true);
    }
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '✔ Salvar Gasto'; }
  }
}

function abrirEdicao(id, desc, valor, data, catId) {
  document.getElementById('edit-id').value = id;
  document.getElementById('edit-desc').value = desc;
  document.getElementById('edit-valor').value = valor;
  document.getElementById('edit-data').value = data;
  document.getElementById('edit-cat').value = catId;
  document.getElementById('modal-edit').classList.add('open');
}

async function salvarEdicao() {
  const id = document.getElementById('edit-id').value;
  const btn = document.getElementById('btn-salvar-edicao');
  const payload = {
    descricao:    document.getElementById('edit-desc').value.trim(),
    valor:        parseFloat(document.getElementById('edit-valor').value),
    data:         document.getElementById('edit-data').value,
    categoria_id: parseInt(document.getElementById('edit-cat').value),
  };

  if (btn) { btn.disabled = true; btn.textContent = '⏳ Salvando...'; }
  try {
    const r = await apiFetch(`/api/gastos/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (r.ok) {
      toast('✔ Gasto atualizado!');
      document.getElementById('modal-edit').classList.remove('open');
      loadGastos();
      loadDashboard();
    } else {
      const e = await r.json();
      toast(e.erro || 'Erro ao atualizar', true);
    }
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Salvar'; }
  }
}

/* ── MODAL DELETE ── */
let _deleteId = null;
let _deleteType = null;

function abrirModalDelete(btn) {
  const id    = btn.dataset.id;
  const label = btn.dataset.label;
  const type  = btn.dataset.type;
  _deleteId   = id;
  _deleteType = type;
  const titulo    = type === 'gasto' ? 'Remover gasto?' : 'Remover categoria?';
  const subtitulo = type === 'gasto'
    ? 'Essa ação não pode ser desfeita.'
    : 'Isso irá remover a categoria e <strong>todos os gastos</strong> vinculados a ela.';
  document.querySelector('#modal-delete .delete-title').textContent = titulo;
  document.querySelector('#modal-delete .delete-subtitle').innerHTML = subtitulo;
  // textContent — label vem do servidor, não do usuário direto, mas sanitizamos por segurança
  document.getElementById('delete-item-label').textContent = label;
  document.getElementById('modal-delete').classList.add('open');
}

function fecharModalDelete() {
  document.getElementById('modal-delete').classList.remove('open');
  _deleteId = null;
  _deleteType = null;
}

async function confirmarDelete() {
  if (!_deleteId || !_deleteType) return;
  const id   = _deleteId;
  const type = _deleteType;
  fecharModalDelete();
  if (type === 'gasto') await _executarDeletarGasto(id);
  else await _executarDeletarCategoria(id);
}

async function _executarDeletarGasto(id) {
  const r = await apiFetch(`/api/gastos/${id}`, { method: 'DELETE' });
  if (r.ok) { toast('Gasto removido'); loadGastos(); loadDashboard(); }
  else toast('Erro ao remover', true);
}

/* ── ALERTAS ── */
async function loadAlertas() {
  const r = await apiFetch('/api/dashboard/alertas');
  const alertas = await r.json();
  const list = document.getElementById('alertas-list');

  const badge = document.getElementById('badge-alertas');
  const naoLidos = alertas.filter(a => !a.lido).length;
  badge.textContent = naoLidos;
  badge.style.display = naoLidos > 0 ? 'inline-block' : 'none';

  if (!alertas.length) {
    list.innerHTML = '<div class="empty"><div class="empty-icon">✅</div><div class="empty-text">Nenhum alerta</div></div>';
    return;
  }

  // Usa escapeHtml para a mensagem (gerada pelo servidor, mas pode conter dados do usuário)
  list.innerHTML = alertas.map(a => `
    <div class="alerta-item ${escapeHtml(a.tipo)} ${a.lido ? 'lido' : ''}">
      <div style="flex:1">
        <div class="alerta-msg">${escapeHtml(a.mensagem)}</div>
        <div class="alerta-time">${fmtDatetime(a.criado_em)}</div>
      </div>
      ${!a.lido ? `<button class="btn btn-ghost" type="button" style="padding:5px 10px;font-size:12px" onclick="marcarLido(${Number(a.id)})">✓ Lido</button>` : ''}
    </div>
  `).join('');
}

async function marcarLido(id) {
  await apiFetch(`/api/dashboard/alertas/${id}/lido`, { method: 'PATCH' });
  loadAlertas();
}

async function limparAlertas() {
  await apiFetch('/api/dashboard/alertas/limpar', { method: 'DELETE' });
  loadAlertas();
  toast('Alertas lidos removidos');
}

/* ── IA ── */
async function analisarIA() {
  const btn = document.getElementById('btn-analisar-ia');
  const box = document.getElementById('ia-response');
  box.style.display = 'block';
  box.innerHTML = '<span class="spinner"></span> Analisando seus gastos com IA...';
  if (btn) btn.disabled = true;
  try {
    const r = await apiFetch('/api/ia/analisar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mes: getMes(), ano: getAno() }),
    });
    const d = await r.json();
    // textContent — resposta da IA não deve ser renderizada como HTML
    box.textContent = d.analise || d.erro || 'Sem resposta.';
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function dicaIA() {
  const btn = document.getElementById('btn-dica-ia');
  const box = document.getElementById('ia-response');
  box.style.display = 'block';
  box.innerHTML = '<span class="spinner"></span> Buscando dica do dia...';
  if (btn) btn.disabled = true;
  try {
    const r = await apiFetch('/api/ia/dica');
    const d = await r.json();
    box.textContent = '💡 ' + (d.dica || d.erro || 'Sem resposta.');
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* ── CHAT IA ── */
function appendChatMsg(role, text) {
  const msgs = document.getElementById('chat-msgs');
  const div = document.createElement('div');
  div.className = 'chat-msg chat-' + role;
  div.textContent = text;  // textContent — nunca innerHTML para mensagens do usuário
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
}

async function enviarChat() {
  const input = document.getElementById('chat-input');
  const mensagem = input.value.trim();
  if (!mensagem) return;
  if (mensagem.length > 1000) {
    toast('Mensagem muito longa (máximo 1000 caracteres)', true);
    return;
  }
  input.value = '';
  input.disabled = true;

  appendChatMsg('user', mensagem);

  const msgs = document.getElementById('chat-msgs');
  const placeholder = document.createElement('div');
  placeholder.className = 'chat-msg chat-assistant chat-loading';
  placeholder.innerHTML = '<span class="spinner"></span>';
  msgs.appendChild(placeholder);
  msgs.scrollTop = msgs.scrollHeight;

  try {
    const r = await apiFetch('/api/ia/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        mes: getMes(),
        ano: getAno(),
        historico: chatHistorico,
        mensagem,
      }),
    });
    const d = await r.json();
    placeholder.remove();

    const resposta = d.resposta || d.erro || 'Erro desconhecido.';
    appendChatMsg('assistant', resposta);

    chatHistorico.push({ role: 'user', content: mensagem });
    chatHistorico.push({ role: 'assistant', content: resposta });
    if (chatHistorico.length > 20) chatHistorico = chatHistorico.slice(-20);
  } catch (e) {
    placeholder.remove();
    appendChatMsg('assistant', '❌ Erro ao conectar com a IA.');
  } finally {
    input.disabled = false;
    input.focus();
  }
}

function limparChat() {
  chatHistorico = [];
  const msgs = document.getElementById('chat-msgs');
  msgs.innerHTML = '<div class="chat-msg chat-assistant">👋 Olá! Sou o FinBot, seu assistente financeiro. Posso analisar seus gastos, responder dúvidas e dar dicas personalizadas. Como posso ajudar?</div>';
}

/* ── UTILS ── */
function fmtNum(n) {
  return (n || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtDate(iso) {
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
}
function fmtDatetime(iso) {
  const dt = new Date(iso);
  return dt.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/* ══════════════════════════════════════════════
   ONBOARDING
   ══════════════════════════════════════════════ */

let _obDados = { situacao: '', objetivo: '', salario: null };

async function verificarOnboarding() {
  try {
    const r = await apiFetch('/api/perfil/');
    if (!r.ok) return;
    const perfil = await r.json();
    if (!perfil.onboarding_completo) {
      document.getElementById('modal-onboarding').classList.add('open');
    }
  } catch (_) { /* se falhar, não bloqueia o app */ }
}

function obStep(n) {
  document.querySelectorAll('.ob-step').forEach(s => s.style.display = 'none');
  const el = document.getElementById('ob-step-' + n);
  if (el) el.style.display = 'block';
}

function selecionarOpcao(btn, campoId) {
  btn.closest('.ob-options').querySelectorAll('.ob-option').forEach(b => b.classList.remove('selected'));
  btn.classList.add('selected');
  document.getElementById(campoId).value = btn.dataset.val;
}

function obProximo(atual, proximo, campoId, msgErro) {
  const val = document.getElementById(campoId).value;
  if (!val) { toast(msgErro, true); return; }
  if (atual === 2) _obDados.situacao = val;
  if (atual === 3) _obDados.objetivo = val;
  obStep(proximo);
}

async function finalizarOnboarding() {
  const salarioInput = document.getElementById('ob-salario').value;
  _obDados.salario = salarioInput ? parseFloat(salarioInput) : null;

  const btn = document.getElementById('btn-ob-finalizar');
  btn.disabled = true;
  btn.textContent = '⏳ Consultando IA...';

  try {
    const r = await apiFetch('/api/ia/sugerir-limites', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        salario:  _obDados.salario,
        objetivo: _obDados.objetivo,
        situacao: _obDados.situacao,
      }),
    });
    const d = await r.json();
    obStep(5);
    _renderPreviewLimites(d.sugestoes || {}, d.explicacao || '');
  } catch (_) {
    toast('Erro ao consultar a IA. Tente novamente.', true);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Gerar limites com IA ✨';
  }
}

function _renderPreviewLimites(sugestoes, explicacao) {
  document.getElementById('ob-explicacao').textContent = explicacao;
  const container = document.getElementById('ob-limites-preview');
  container.innerHTML = '';

  Object.entries(sugestoes).forEach(([nome, valor]) => {
    const row = document.createElement('div');
    row.className = 'ob-limit-row';

    const label = document.createElement('span');
    label.className = 'ob-lim-label';

    // Encontra ícone da categoria
    const cat = categorias.find(c => c.nome === nome);
    label.textContent = (cat ? cat.icone + ' ' : '') + nome;

    const input = document.createElement('input');
    input.type = 'number';
    input.min = '0';
    input.step = '50';
    input.value = valor;
    input.dataset.cat = nome;
    input.title = 'Ajuste o valor se quiser';

    const prefix = document.createElement('span');
    prefix.textContent = 'R$';
    prefix.style.cssText = 'font-size:13px;color:var(--muted)';

    row.appendChild(label);
    row.appendChild(prefix);
    row.appendChild(input);
    container.appendChild(row);
  });

  if (!Object.keys(sugestoes).length) {
    container.textContent = 'A IA não conseguiu gerar sugestões. Você pode configurar manualmente nas Categorias.';
  }
}

async function aplicarLimites() {
  const inputs = document.querySelectorAll('#ob-limites-preview input');
  const limites = {};
  inputs.forEach(inp => {
    const v = parseFloat(inp.value);
    if (!isNaN(v) && v >= 0) limites[inp.dataset.cat] = v;
  });

  const btn = document.getElementById('btn-ob-aplicar');
  btn.disabled = true;
  btn.textContent = '⏳ Aplicando...';

  try {
    const r = await apiFetch('/api/ia/aplicar-limites', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        limites,
        salario:  _obDados.salario,
        objetivo: _obDados.objetivo,
        situacao: _obDados.situacao,
      }),
    });
    if (r.ok) {
      obStep(6);
      await loadCategorias();
    } else {
      toast('Erro ao aplicar limites', true);
    }
  } finally {
    btn.disabled = false;
    btn.textContent = '✔ Aplicar esses limites';
  }
}

async function pularOnboarding() {
  // Marca como completo mesmo pulando para não mostrar de novo
  await apiFetch('/api/perfil/', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ onboarding_completo: true }),
  }).catch(() => {});
  fecharOnboarding();
}

function fecharOnboarding() {
  document.getElementById('modal-onboarding').classList.remove('open');
  loadDashboard();
}