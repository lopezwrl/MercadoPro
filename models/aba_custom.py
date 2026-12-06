import json
from datetime import datetime
from decimal import Decimal

from . import db


class AbaPersonalizada(db.Model):
    """Aba dinâmica criada pelo dono da loja sem alterar código-fonte."""

    __tablename__ = "abas_personalizadas"

    LAYOUTS = ("tabela", "atalhos", "avisos")

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(60), nullable=False)
    slug = db.Column(db.String(60), unique=True, nullable=False, index=True)
    icone = db.Column(db.String(24), nullable=False, default="file")
    layout = db.Column(db.String(20), nullable=False, default="tabela")
    descricao = db.Column(db.String(200), nullable=True, default="")
    conteudo_json = db.Column(db.Text, nullable=False, default="{}")
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    ordem = db.Column(db.Integer, nullable=False, default=1)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    registros = db.relationship(
        "RegistroAba", back_populates="aba", cascade="all, delete-orphan"
    )

    @property
    def dados(self):
        try:
            return json.loads(self.conteudo_json or "{}")
        except ValueError:
            return {}


class RegistroAba(db.Model):
    """Registro armazenado em uma aba personalizada do tipo tabela/lista."""

    __tablename__ = "registros_aba"

    id = db.Column(db.Integer, primary_key=True)
    aba_id = db.Column(db.Integer, db.ForeignKey("abas_personalizadas.id"), nullable=False, index=True)
    titulo = db.Column(db.String(160), nullable=False)
    detalhe = db.Column(db.String(255), nullable=True, default="")
    valor = db.Column(db.Numeric(10, 2), nullable=True, default=Decimal("0.00"))
    status = db.Column(db.String(40), nullable=False, default="Ativo")
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    aba = db.relationship("AbaPersonalizada", back_populates="registros")
