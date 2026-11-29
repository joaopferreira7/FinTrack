"""Health check — usado pelo HEALTHCHECK do Docker e por orquestradores."""
from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db, limiter

health_bp = Blueprint("health", __name__)


@health_bp.route("/", methods=["GET"])
@limiter.exempt   # sonda a cada 30s não pode consumir a cota do rate limit
def health():
    """
    Estado da aplicação e do banco.

    Antes o HEALTHCHECK do Dockerfile batia em `/`, que renderiza o SPA
    inteiro: o container era declarado saudável mesmo com o banco fora do
    ar, e cada sonda gastava uma requisição do rate limit. Aqui o SELECT 1
    é o que de fato responde "dá para servir tráfego?".
    """
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        return jsonify({"status": "degradado", "banco": "indisponivel"}), 503

    return jsonify({"status": "ok", "banco": "ok"}), 200
