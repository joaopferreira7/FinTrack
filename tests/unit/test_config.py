"""
Testes de config.py que não dependem de app.

O driver de produção é o psycopg 3. O SQLAlchemy só o usa com o dialeto
explícito `postgresql+psycopg://`; uma URL `postgresql://` (o formato que
Heroku, Render, Railway e o próprio docker-compose entregam) cairia no
psycopg2, que não está instalado, e a app não subiria.
"""
import pytest

from config import normalizar_db_url


@pytest.mark.parametrize("entrada, esperado", [
    ("postgresql://u:s@db:5432/fintrack", "postgresql+psycopg://u:s@db:5432/fintrack"),
    ("postgres://u:s@db:5432/fintrack",   "postgresql+psycopg://u:s@db:5432/fintrack"),
    ("postgresql+psycopg://u:s@db/f",      "postgresql+psycopg://u:s@db/f"),
    ("postgresql+psycopg2://u:s@db/f",     "postgresql+psycopg2://u:s@db/f"),
    ("sqlite:///fintrack.db",              "sqlite:///fintrack.db"),
    ("sqlite:///:memory:",                 "sqlite:///:memory:"),
])
def test_normaliza_url_do_postgres_para_psycopg3(entrada, esperado):
    assert normalizar_db_url(entrada) == esperado


def test_driver_do_postgres_esta_instalado():
    """Sem isto, o item 1.1 do PLAN volta: a imagem sobe sem driver."""
    import psycopg  # noqa: F401


class TestEnvVazia:
    """
    `.env` e docker-compose entregam variável não preenchida como string
    vazia. Tratar vazio como ausente evita `int("")` derrubando a app e
    valores vazios (remetente, URL) quebrando funcionalidades em silêncio.
    """

    def test_vazia_usa_default(self, monkeypatch):
        from config import _env
        monkeypatch.setenv("FT_TESTE", "")
        assert _env("FT_TESTE", "padrao") == "padrao"

    def test_ausente_usa_default(self, monkeypatch):
        from config import _env
        monkeypatch.delenv("FT_TESTE", raising=False)
        assert _env("FT_TESTE", "padrao") == "padrao"

    def test_preenchida_vence(self, monkeypatch):
        from config import _env
        monkeypatch.setenv("FT_TESTE", "valor")
        assert _env("FT_TESTE", "padrao") == "valor"

    def test_config_sobe_com_variaveis_numericas_vazias(self, monkeypatch):
        import importlib

        import config
        for chave in ("MAIL_PORT", "TRUSTED_PROXY_COUNT", "RATELIMIT_DEFAULT", "FRONTEND_URL"):
            monkeypatch.setenv(chave, "")
        recarregado = importlib.reload(config)
        try:
            assert recarregado.Config.MAIL_PORT == 587
            assert recarregado.Config.TRUSTED_PROXY_COUNT == 0
            assert recarregado.Config.RATELIMIT_DEFAULT == "1000 per hour"
            assert recarregado.Config.FRONTEND_URL == "http://localhost:5000"
        finally:
            monkeypatch.undo()
            importlib.reload(config)
