"""
Testes de integração — rotas de IA.

O IAService é sempre mockado: estes testes verificam o contrato HTTP
(auth, validação de entrada, formato da resposta), não a qualidade da IA.
"""
from unittest.mock import patch

from app.models import Categoria, Perfil


class TestAutenticacao:

    def test_rotas_exigem_token(self, client):
        assert client.post("/api/v1/ia/analisar", json={}).status_code         == 401
        assert client.get("/api/v1/ia/dica").status_code                       == 401
        assert client.post("/api/v1/ia/chat", json={}).status_code             == 401
        assert client.post("/api/v1/ia/sugerir-limites", json={}).status_code  == 401
        assert client.post("/api/v1/ia/aplicar-limites", json={}).status_code  == 401


class TestAnalisar:

    def test_analisa_periodo(self, client, auth_headers, gastos_do_mes):
        with patch("app.services.ia_service.IAService._chamar_groq",
                   return_value="seus gastos estão altos"):
            resp = client.post("/api/v1/ia/analisar", headers=auth_headers, json={
                "mes": gastos_do_mes["mes"],
                "ano": gastos_do_mes["ano"],
            })

        assert resp.status_code == 200
        assert resp.get_json()["analise"] == "seus gastos estão altos"

    def test_usa_periodo_atual_por_padrao(self, client, auth_headers, gastos_do_mes):
        with patch("app.services.ia_service.IAService._chamar_groq", return_value="ok"):
            resp = client.post("/api/v1/ia/analisar", headers=auth_headers, json={})

        assert resp.status_code == 200

    def test_mes_invalido_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/analisar", headers=auth_headers,
                           json={"mes": 99, "ano": 2026})
        assert resp.status_code == 400

    def test_ano_invalido_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/analisar", headers=auth_headers,
                           json={"mes": 6, "ano": 1800})
        assert resp.status_code == 400


class TestDica:

    def test_retorna_dica(self, client, auth_headers):
        with patch("app.services.ia_service.IAService._chamar_groq",
                   return_value="guarde 10% do salário"):
            resp = client.get("/api/v1/ia/dica", headers=auth_headers)

        assert resp.status_code == 200
        assert resp.get_json()["dica"] == "guarde 10% do salário"


class TestChat:

    def test_conversa(self, client, auth_headers):
        with patch("app.services.ia_service.IAService._chamar_groq",
                   return_value="posso ajudar sim"):
            resp = client.post("/api/v1/ia/chat", headers=auth_headers, json={
                "mensagem":  "como economizo?",
                "historico": [],
            })

        assert resp.status_code == 200
        assert resp.get_json()["resposta"] == "posso ajudar sim"

    def test_mensagem_vazia_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/chat", headers=auth_headers,
                           json={"mensagem": "   "})
        assert resp.status_code == 400

    def test_mensagem_ausente_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/chat", headers=auth_headers, json={})
        assert resp.status_code == 400

    def test_mensagem_longa_demais_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/chat", headers=auth_headers,
                           json={"mensagem": "x" * 1001})
        assert resp.status_code == 400


class TestSugerirLimites:

    def test_sugere_limites(self, client, auth_headers):
        payload = '{"sugestoes": {"Alimentação": 800}, "explicacao": "ok"}'
        with patch("app.services.ia_service.IAService._chamar_groq",
                   return_value=payload):
            resp = client.post("/api/v1/ia/sugerir-limites", headers=auth_headers, json={
                "salario":  3000,
                "objetivo": "economizar",
                "situacao": "individual",
            })

        assert resp.status_code == 200
        assert resp.get_json()["sugestoes"] == {"Alimentação": 800.0}

    def test_funciona_sem_salario(self, client, auth_headers):
        with patch("app.services.ia_service.IAService._chamar_groq",
                   return_value='{"sugestoes": {}}'):
            resp = client.post("/api/v1/ia/sugerir-limites", headers=auth_headers,
                               json={"objetivo": "controlar"})

        assert resp.status_code == 200

    def test_salario_nao_numerico_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/sugerir-limites", headers=auth_headers,
                           json={"salario": "muito dinheiro"})
        assert resp.status_code == 400


class TestAplicarLimites:

    def test_aplica_limites_e_conclui_onboarding(self, client, auth_headers, usuario):
        resp = client.post("/api/v1/ia/aplicar-limites", headers=auth_headers, json={
            "limites":  {"Alimentação": 850, "Lazer": 250},
            "salario":  4200,
            "objetivo": "investir",
            "situacao": "casal",
        })

        assert resp.status_code == 200
        assert resp.get_json()["atualizadas"] == 2

        cats = {
            c.nome: float(c.limite_mensal)
            for c in Categoria.query.filter_by(usuario_id=usuario.id).all()
        }
        assert cats["Alimentação"] == 850
        assert cats["Lazer"]       == 250

        perfil = Perfil.query.filter_by(usuario_id=usuario.id).first()
        assert perfil.onboarding_completo is True
        assert float(perfil.salario)      == 4200

    def test_limites_vazios_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/aplicar-limites", headers=auth_headers,
                           json={"limites": {}})
        assert resp.status_code == 400

    def test_body_sem_limites_retorna_400(self, client, auth_headers):
        resp = client.post("/api/v1/ia/aplicar-limites", headers=auth_headers, json={})
        assert resp.status_code == 400

    def test_nao_aplica_em_categorias_de_outro_usuario(
        self, client, auth_headers, outro_usuario
    ):
        client.post("/api/v1/ia/aplicar-limites", headers=auth_headers,
                    json={"limites": {"Alimentação": 999}})

        cat_alheia = Categoria.query.filter_by(
            usuario_id=outro_usuario.id, nome="Alimentação"
        ).first()
        assert float(cat_alheia.limite_mensal) == 500
