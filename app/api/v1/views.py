"""Serve o frontend SPA e páginas standalone."""
from flask import Blueprint, render_template, request
from werkzeug.routing import PathConverter

from app.landing import contexto_landing

views_bp = Blueprint("views", __name__)


class SPAPathConverter(PathConverter):
    """
    Igual ao converter `path`, mas nunca casa com URLs sob /api/.

    Sem isso, o catch-all do SPA engoliria as rotas da API: um endpoint
    inexistente devolveria 200 + HTML em vez de 404 JSON, e um método
    errado (ex: GET em /auth/login) viria como 200 em vez de 405 —
    escondendo erros do cliente. Excluindo no *roteamento* (e não com um
    abort() dentro da view), o Flask consegue distinguir 404 de 405.
    """
    regex = r"(?!api/)[^/].*?"


@views_bp.route("/redefinir-senha")
def pagina_redefinir_senha():
    """
    Página standalone de redefinição de senha.
    Recebe o token via query string (?token=xxx) e exibe o formulário.
    """
    token = request.args.get("token", "")
    return render_template("redefinir_senha.html", token=token)


@views_bp.route("/inicio")
def landing():
    """Página de apresentação (rolagem narrativa). Standalone: não carrega o SPA."""
    return render_template("landing.html", **contexto_landing())


@views_bp.route("/", defaults={"path": ""})
@views_bp.route("/<spa_path:path>")
def index(path: str):
    """Serve o index.html para todas as rotas não-API (SPA)."""
    return render_template("index.html")