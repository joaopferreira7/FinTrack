"""
Modelos ORM — mapeamento objeto-relacional com SQLAlchemy.

Decisões de design:
  - db.Numeric(12, 2) para valores monetários: evita imprecisão de Float
  - Índices explícitos nas colunas mais filtradas
  - CheckConstraints no banco (defesa em profundidade)
  - Todos os dados pertencem a um Usuario — multi-tenancy desde o início
"""
from app.extensions import db
from app.utils import hoje_local, iso_utc, utcnow


class Usuario(db.Model):
    __tablename__ = "usuarios"

    id         = db.Column(db.Integer, primary_key=True)
    email      = db.Column(db.String(254), unique=True, nullable=False)
    nome       = db.Column(db.String(100), nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    ativo      = db.Column(db.Boolean, default=True, nullable=False)
    criado_em  = db.Column(db.DateTime, default=utcnow, nullable=False)

    # Geração das credenciais deste usuário. Vai dentro do JWT (claim "tv") e é
    # conferida a cada requisição: incrementar aqui invalida, na hora, todo
    # token já emitido. Sem isso, um refresh_token roubado continuava válido
    # por 30 dias mesmo depois de a vítima trocar a senha.
    token_version = db.Column(db.Integer, default=1, nullable=False, server_default="1")

    categorias     = db.relationship("Categoria",          backref="usuario", lazy="dynamic", cascade="all, delete-orphan")
    gastos         = db.relationship("Gasto",              backref="usuario", lazy="dynamic", cascade="all, delete-orphan")
    alertas        = db.relationship("Alerta",             backref="usuario", lazy="dynamic", cascade="all, delete-orphan")
    perfil         = db.relationship("Perfil",             backref="usuario", uselist=False,  cascade="all, delete-orphan")
    reset_tokens   = db.relationship("PasswordResetToken", backref="usuario", lazy="dynamic", cascade="all, delete-orphan")
    receitas       = db.relationship("Receita",            backref="usuario", lazy="dynamic", cascade="all, delete-orphan")
    recorrencias   = db.relationship("Recorrencia",        backref="usuario", lazy="dynamic", cascade="all, delete-orphan")

    __table_args__ = (db.Index("idx_usuario_email", "email"),)

    def to_dict(self) -> dict:
        return {
            "id":        self.id,
            "email":     self.email,
            "nome":      self.nome,
            "criado_em": iso_utc(self.criado_em),
        }

    def __repr__(self) -> str:
        return f"<Usuario {self.email}>"


class PasswordResetToken(db.Model):
    """
    Token de recuperação de senha.

    Decisões de segurança:
      - token_hash: SHA-256 do token bruto — nunca salva o token puro no banco
        (SHA-256 é determinístico, permite buscar por hash sem bcrypt)
      - expira_em: validade de 1h — tokens velhos são inúteis mesmo se vazarem
      - usado: marcado True imediatamente após uso (evita replay attack)
      - Ao solicitar novo reset, todos os tokens anteriores são invalidados
    """
    __tablename__ = "password_reset_tokens"

    id          = db.Column(db.Integer, primary_key=True)
    usuario_id  = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    token_hash  = db.Column(db.String(64), nullable=False, unique=True)  # SHA-256 = 64 hex chars
    expira_em   = db.Column(db.DateTime, nullable=False)
    usado       = db.Column(db.Boolean, default=False, nullable=False)
    criado_em   = db.Column(db.DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        db.Index("idx_prt_token_hash", "token_hash"),
        db.Index("idx_prt_usuario_id", "usuario_id"),
    )

    @property
    def expirado(self) -> bool:
        return utcnow() > self.expira_em

    def __repr__(self) -> str:
        return f"<PasswordResetToken usuario_id={self.usuario_id} usado={self.usado}>"


class Categoria(db.Model):
    __tablename__ = "categorias"

    id            = db.Column(db.Integer, primary_key=True)
    usuario_id    = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    nome          = db.Column(db.String(50), nullable=False)
    icone         = db.Column(db.String(10), default="📦")
    cor           = db.Column(db.String(7), default="#6b7280")
    limite_mensal = db.Column(db.Numeric(12, 2), default=0)
    criado_em     = db.Column(db.DateTime, default=utcnow, nullable=False)

    gastos = db.relationship("Gasto", backref="categoria", lazy="dynamic", cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("idx_categoria_usuario", "usuario_id"),
        db.UniqueConstraint("usuario_id", "nome", name="uq_categoria_usuario_nome"),
        db.CheckConstraint("limite_mensal >= 0", name="ck_categoria_limite_positivo"),
    )

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "nome":          self.nome,
            "icone":         self.icone,
            "cor":           self.cor,
            "limite_mensal": float(self.limite_mensal or 0),
        }

    def __repr__(self) -> str:
        return f"<Categoria {self.nome}>"


class Gasto(db.Model):
    __tablename__ = "gastos"

    id           = db.Column(db.Integer, primary_key=True)
    usuario_id   = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    descricao    = db.Column(db.String(200), nullable=False)
    valor        = db.Column(db.Numeric(12, 2), nullable=False)
    data         = db.Column(db.Date, nullable=False, default=hoje_local)
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id", ondelete="SET NULL"), nullable=True)
    # Preenchido quando o gasto foi gerado por uma recorrência. Junto com a
    # data é único: o mesmo mês nunca é lançado duas vezes, nem com duas
    # requisições gerando ao mesmo tempo (NULLs não colidem entre si).
    recorrencia_id = db.Column(db.Integer, db.ForeignKey("recorrencias.id", ondelete="SET NULL"), nullable=True)
    criado_em    = db.Column(db.DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        db.Index("idx_gasto_usuario_data", "usuario_id", "data"),
        db.Index("idx_gasto_usuario_cat",  "usuario_id", "categoria_id"),
        db.Index("idx_gasto_data",         "data"),
        db.CheckConstraint("valor > 0",    name="ck_gasto_valor_positivo"),
        db.UniqueConstraint("recorrencia_id", "data", name="uq_gasto_recorrencia_data"),
    )

    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "descricao":    self.descricao,
            "valor":        float(self.valor),
            "data":         self.data.isoformat(),
            "categoria_id": self.categoria_id,
            "categoria":    self.categoria.to_dict() if self.categoria else None,
            "recorrencia_id": self.recorrencia_id,
            "criado_em":    iso_utc(self.criado_em),
        }

    def __repr__(self) -> str:
        return f"<Gasto {self.descricao} R${self.valor}>"


class Receita(db.Model):
    """Entrada de dinheiro (salário, freela, venda). Sem categoria, de propósito:
    para o controle mensal basta saber quanto entrou — e manter o formulário curto."""
    __tablename__ = "receitas"

    id             = db.Column(db.Integer, primary_key=True)
    usuario_id     = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    descricao      = db.Column(db.String(200), nullable=False)
    valor          = db.Column(db.Numeric(12, 2), nullable=False)
    data           = db.Column(db.Date, nullable=False, default=hoje_local)
    recorrencia_id = db.Column(db.Integer, db.ForeignKey("recorrencias.id", ondelete="SET NULL"), nullable=True)
    criado_em      = db.Column(db.DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        db.Index("idx_receita_usuario_data", "usuario_id", "data"),
        db.CheckConstraint("valor > 0", name="ck_receita_valor_positivo"),
        db.UniqueConstraint("recorrencia_id", "data", name="uq_receita_recorrencia_data"),
    )

    def to_dict(self) -> dict:
        return {
            "id":             self.id,
            "descricao":      self.descricao,
            "valor":          float(self.valor),
            "data":           self.data.isoformat(),
            "recorrencia_id": self.recorrencia_id,
            "criado_em":      iso_utc(self.criado_em),
        }

    def __repr__(self) -> str:
        return f"<Receita {self.descricao} R${self.valor}>"


class Recorrencia(db.Model):
    """
    Lançamento que se repete todo mês (aluguel, assinatura, salário).

    Não existe agendador: os lançamentos de cada mês são criados sob demanda
    por RecorrenciaService quando o usuário abre o app. `ultima_geracao`
    guarda o primeiro dia do último mês já lançado.
    """
    __tablename__ = "recorrencias"

    id             = db.Column(db.Integer, primary_key=True)
    usuario_id     = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    tipo           = db.Column(db.String(10), nullable=False)          # "gasto" | "receita"
    descricao      = db.Column(db.String(200), nullable=False)
    valor          = db.Column(db.Numeric(12, 2), nullable=False)
    # Só para tipo "gasto". Apagar a categoria apaga a recorrência, como já
    # acontece com os gastos dela.
    categoria_id   = db.Column(db.Integer, db.ForeignKey("categorias.id", ondelete="CASCADE"), nullable=True)
    dia            = db.Column(db.SmallInteger, nullable=False)        # 1–31; 31 vira o último dia do mês
    inicio         = db.Column(db.Date, nullable=False)
    ativo          = db.Column(db.Boolean, default=True, nullable=False)
    ultima_geracao = db.Column(db.Date, nullable=True)
    criado_em      = db.Column(db.DateTime, default=utcnow, nullable=False)

    categoria = db.relationship("Categoria")

    __table_args__ = (
        db.Index("idx_recorrencia_usuario", "usuario_id", "ativo"),
        db.CheckConstraint("valor > 0", name="ck_recorrencia_valor_positivo"),
        db.CheckConstraint("dia BETWEEN 1 AND 31", name="ck_recorrencia_dia"),
        db.CheckConstraint("tipo IN ('gasto', 'receita')", name="ck_recorrencia_tipo"),
    )

    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "tipo":         self.tipo,
            "descricao":    self.descricao,
            "valor":        float(self.valor),
            "categoria_id": self.categoria_id,
            "categoria":    self.categoria.to_dict() if self.categoria else None,
            "dia":          self.dia,
            "inicio":       self.inicio.isoformat(),
            "ativo":        self.ativo,
        }

    def __repr__(self) -> str:
        return f"<Recorrencia {self.tipo} {self.descricao} dia {self.dia}>"


class Alerta(db.Model):
    __tablename__ = "alertas"

    id         = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    mensagem   = db.Column(db.String(300), nullable=False)
    tipo       = db.Column(db.String(20), default="aviso")
    lido       = db.Column(db.Boolean, default=False, nullable=False)
    criado_em  = db.Column(db.DateTime, default=utcnow, nullable=False)

    # Origem do alerta de limite: permite emitir no máximo um por
    # (categoria, mês, nível, limite). Nulos em alertas criados antes destas colunas.
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id", ondelete="CASCADE"), nullable=True)
    mes          = db.Column(db.SmallInteger, nullable=True)
    ano          = db.Column(db.SmallInteger, nullable=True)
    # O limite em vigor quando o alerta saiu: um limite novo volta a avisar.
    limite       = db.Column(db.Numeric(12, 2), nullable=True)

    __table_args__ = (
        db.Index("idx_alerta_usuario_lido", "usuario_id", "lido"),
        db.Index("idx_alerta_criado",       "criado_em"),
        db.Index("idx_alerta_origem",       "usuario_id", "categoria_id", "ano", "mes"),
    )

    def to_dict(self) -> dict:
        return {
            "id":        self.id,
            "mensagem":  self.mensagem,
            "tipo":      self.tipo,
            "lido":      self.lido,
            "mes":       self.mes,
            "ano":       self.ano,
            "criado_em": iso_utc(self.criado_em),
        }

    def __repr__(self) -> str:
        return f"<Alerta {self.tipo}: {self.mensagem[:40]}>"


class Perfil(db.Model):
    __tablename__ = "perfis"

    id                  = db.Column(db.Integer, primary_key=True)
    usuario_id          = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), unique=True, nullable=False)
    salario             = db.Column(db.Numeric(12, 2), nullable=True)
    objetivo            = db.Column(db.String(30), default="controlar")
    situacao            = db.Column(db.String(20), default="individual")
    onboarding_completo = db.Column(db.Boolean, default=False)
    atualizado_em       = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "salario":             float(self.salario) if self.salario else None,
            "objetivo":            self.objetivo,
            "situacao":            self.situacao,
            "onboarding_completo": self.onboarding_completo,
        }

    def __repr__(self) -> str:
        return f"<Perfil usuario_id={self.usuario_id}>"