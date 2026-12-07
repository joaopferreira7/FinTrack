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


class TestConfigFalhaFechada:
    """Configuração errada tem de impedir a subida, nunca cair em desenvolvimento."""

    @pytest.fixture
    def producao(self, monkeypatch):
        monkeypatch.setenv("FLASK_ENV", "production")
        monkeypatch.setenv("DATABASE_URL", "postgresql://u:s@db/f")
        monkeypatch.setenv("SECRET_KEY", "a" * 64)
        monkeypatch.setenv("JWT_SECRET_KEY", "b" * 64)
        return monkeypatch

    def test_producao_com_segredos_fortes_sobe_sem_debug(self, producao):
        from config import get_config
        cfg = get_config()

        assert cfg.DEBUG is False
        assert cfg.JWT_SECRET_KEY == "b" * 64

    @pytest.mark.parametrize("chave", ["SECRET_KEY", "JWT_SECRET_KEY"])
    @pytest.mark.parametrize("valor", ["curta", "jwt-dev-insecure-key",
                                       "TROQUE-POR-CHAVE-ALEATORIA-FORTE"])
    def test_producao_recusa_segredo_fraco(self, producao, chave, valor):
        from config import get_config
        producao.setenv(chave, valor)

        with pytest.raises(OSError, match=chave):
            get_config()

    def test_ambiente_desconhecido_nao_vira_desenvolvimento(self, monkeypatch):
        from config import get_config
        monkeypatch.setenv("FLASK_ENV", "prodution")

        with pytest.raises(OSError, match="prodution"):
            get_config()
