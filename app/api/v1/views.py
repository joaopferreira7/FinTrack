"""Serve o frontend SPA."""
from flask import Blueprint, render_template

views_bp = Blueprint("views", __name__)


@views_bp.route("/", defaults={"path": ""})
@views_bp.route("/<path:path>")
def index(path: str):
    """Serve o index.html para todas as rotas não-API (SPA)."""
    return render_template("index.html")
