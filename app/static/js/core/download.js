/**
 * Download de arquivo gerado pela API (CSV, JSON).
 *
 * Um <a href> comum não serve: o endpoint exige o header Authorization,
 * que só o fetch envia. Então o arquivo vem pelo apiFetch (com refresh de
 * token e tudo), vira um Blob e é salvo por um link temporário.
 */

import { ApiError, apiFetch } from "./api.js";

/** Nome sugerido pelo servidor em Content-Disposition, ou o padrão. */
function nomeDoArquivo(resp, padrao) {
  const cabecalho = resp.headers.get("Content-Disposition") || "";
  const achado = /filename="?([^";]+)"?/i.exec(cabecalho);
  return achado ? achado[1] : padrao;
}

export async function baixarArquivo(url, nomePadrao) {
  const resp = await apiFetch(url);
  if (!resp.ok) {
    throw new ApiError(resp.status, await resp.json().catch(() => ({})));
  }

  const blob = await resp.blob();
  const link = document.createElement("a");
  link.href     = URL.createObjectURL(blob);
  link.download = nomeDoArquivo(resp, nomePadrao);
  document.body.append(link);
  link.click();
  link.remove();
  // Dá tempo do navegador começar o download antes de soltar o Blob.
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
