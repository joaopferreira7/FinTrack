"""
Ponto de entrada da aplicação.

Desenvolvimento : python run.py
Produção        : gunicorn -c gunicorn.conf.py run:app
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        # Só a própria máquina por padrão: em desenvolvimento o debugger do
        # Werkzeug fica ligado e não pode ficar exposto à rede.
        host=os.environ.get("FLASK_HOST", "127.0.0.1"),
        port=int(os.environ.get("FLASK_PORT", 5000)),
        # debug é controlado via DevelopmentConfig.DEBUG — não hardcoded aqui
    )
