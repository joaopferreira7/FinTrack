"""
Modelos ORM — mapeamento objeto-relacional com SQLAlchemy.

Decisões de design:
  - db.Numeric(12, 2) para valores monetários: evita imprecisão de Float
    (10.10 + 20.20 em Float = 30.299999999...)
  - Índices explícitos nas colunas mais filtradas (data, usuario_id)
  - CheckConstraints no banco (defesa em profundidade além da validação na API)
  - Todos os dados pertencem a um Usuario — multi-tenancy desde o início
  - Soft-delete via campo 'ativo' no Usuario (dados não são destruídos)
"""
from datetime import datetime, date as date_type
from decimal import Decimal
from app.extensions import db


class Usuario(db.Model):
    """Conta de usuário. Todas as demais entidades referenciam esta."""
    __tablename__ = "usuarios"

    id         = db.Column(db.Integer, primary_key=True)
    email      = db.Column(db.String(254), unique=True, nullable=False)
    nome       = db.Column(db.String(100), nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    ativo      = db.Column(db.Boolean, default=True, nullable=False)
    criado_em  = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relacionamentos
    categorias = db.relationship("Categoria", backref="usuario", lazy="dynamic",
                                  cascade="all, delete-orphan")
    gastos     = db.relationship("Gasto",     backref="usuario", lazy="dynamic",
                                  cascade="all, delete-orphan")
    alertas    = db.relationship("Alerta",    backref="usuario", lazy="dynamic",
                                  cascade="all, delete-orphan")
    perfil     = db.relationship("Perfil",    backref="usuario", uselist=False,
                                  cascade="all, delete-orphan")

    __table_args__ = (
        db.Index("idx_usuario_email", "email"),
    )

    def to_dict(self) -> dict:
        return {
            "id":        self.id,
            "email":     self.email,
            "nome":      self.nome,
            "criado_em": self.criado_em.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<Usuario {self.email}>"


class Categoria(db.Model):
    """Categoria de gasto de um usuário."""
    __tablename__ = "categorias"

    id            = db.Column(db.Integer, primary_key=True)
    usuario_id    = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"),
                               nullable=False)
    nome          = db.Column(db.String(50), nullable=False)
    icone         = db.Column(db.String(10), default="📦")
    cor           = db.Column(db.String(7), default="#6b7280")
    limite_mensal = db.Column(db.Numeric(12, 2), default=0)
    criado_em     = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    gastos = db.relationship("Gasto", backref="categoria", lazy="dynamic",
                              cascade="all, delete-orphan")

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
    """Registro de um gasto do usuário."""
    __tablename__ = "gastos"

    id           = db.Column(db.Integer, primary_key=True)
    usuario_id   = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"),
                              nullable=False)
    descricao    = db.Column(db.String(200), nullable=False)
    # Numeric(12, 2): até R$ 9.999.999.999,99 sem imprecisão de ponto flutuante
    valor        = db.Column(db.Numeric(12, 2), nullable=False)
    data         = db.Column(db.Date, nullable=False, default=datetime.utcnow().date)
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id", ondelete="SET NULL"),
                              nullable=True)
    criado_em    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        # Índices nas colunas mais filtradas
        db.Index("idx_gasto_usuario_data",  "usuario_id", "data"),
        db.Index("idx_gasto_usuario_cat",   "usuario_id", "categoria_id"),
        db.Index("idx_gasto_data",          "data"),
        # Constraints de integridade no banco (defesa em profundidade)
        db.CheckConstraint("valor > 0", name="ck_gasto_valor_positivo"),
    )

    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "descricao":    self.descricao,
            "valor":        float(self.valor),
            "data":         self.data.isoformat(),
            "categoria_id": self.categoria_id,
            "categoria":    self.categoria.to_dict() if self.categoria else None,
            "criado_em":    self.criado_em.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<Gasto {self.descricao} R${self.valor}>"


class Alerta(db.Model):
    """Alerta financeiro gerado automaticamente para o usuário."""
    __tablename__ = "alertas"

    id         = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"),
                            nullable=False)
    mensagem   = db.Column(db.String(300), nullable=False)
    tipo       = db.Column(db.String(20), default="aviso")  # aviso | critico | info
    lido       = db.Column(db.Boolean, default=False, nullable=False)
    criado_em  = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.Index("idx_alerta_usuario_lido",    "usuario_id", "lido"),
        db.Index("idx_alerta_criado",          "criado_em"),
    )

    def to_dict(self) -> dict:
        return {
            "id":        self.id,
            "mensagem":  self.mensagem,
            "tipo":      self.tipo,
            "lido":      self.lido,
            "criado_em": self.criado_em.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<Alerta {self.tipo}: {self.mensagem[:40]}>"


class Perfil(db.Model):
    """Perfil financeiro do usuário — usado para personalizar a IA."""
    __tablename__ = "perfis"

    id                  = db.Column(db.Integer, primary_key=True)
    usuario_id          = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"),
                                     unique=True, nullable=False)
    salario             = db.Column(db.Numeric(12, 2), nullable=True)
    objetivo            = db.Column(db.String(30), default="controlar")
    situacao            = db.Column(db.String(20), default="individual")
    onboarding_completo = db.Column(db.Boolean, default=False)
    atualizado_em       = db.Column(db.DateTime, default=datetime.utcnow,
                                     onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "salario":             float(self.salario) if self.salario else None,
            "objetivo":            self.objetivo,
            "situacao":            self.situacao,
            "onboarding_completo": self.onboarding_completo,
        }

    def __repr__(self) -> str:
        return f"<Perfil usuario_id={self.usuario_id}>"
