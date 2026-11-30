/**
 * Modal único de confirmação de exclusão.
 *
 * Gastos e categorias usavam o mesmo modal por meio de duas variáveis
 * soltas no escopo global (`_deleteId`, `_deleteType`). Aqui o estado
 * fica fechado dentro do módulo e o item a excluir é descrito por um
 * registro — acrescentar um terceiro tipo é uma entrada no mapa.
 */

import { $ } from "../core/dom.js";
import { abrirModal, fecharModal } from "../core/ui.js";
import { excluirGasto } from "./gastos.js";
import { excluirCategoria } from "./categorias.js";
import { excluirReceita } from "./receitas.js";
import { excluirRecorrencia } from "./recorrencias.js";

const TIPOS = {
  gasto: {
    titulo:   "Remover gasto?",
    subtitulo: "Essa ação não pode ser desfeita.",
    excluir:  excluirGasto,
  },
  categoria: {
    titulo:   "Remover categoria?",
    subtitulo: "Isso remove a categoria e todos os gastos e recorrências vinculados a ela.",
    excluir:  excluirCategoria,
  },
  receita: {
    titulo:   "Remover receita?",
    subtitulo: "Essa ação não pode ser desfeita.",
    excluir:  excluirReceita,
  },
  recorrencia: {
    titulo:   "Remover recorrência?",
    subtitulo: "Os lançamentos já feitos continuam; só param os próximos.",
    excluir:  excluirRecorrencia,
  },
};

let _pendente = null;

export function abrirConfirmacao(btn) {
  const { id, tipo, label } = btn.dataset;
  const config = TIPOS[tipo];
  if (!config) return;

  _pendente = { id, tipo };

  $("delete-title").textContent      = config.titulo;
  $("delete-subtitle").textContent   = config.subtitulo;
  $("delete-item-label").textContent = label;
  abrirModal("modal-delete");
}

export function fecharConfirmacao() {
  fecharModal("modal-delete");
  _pendente = null;
}

export async function confirmarExclusao() {
  if (!_pendente) return;

  const { id, tipo } = _pendente;
  fecharConfirmacao();
  await TIPOS[tipo].excluir(id);
}
