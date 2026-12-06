from datetime import datetime
from decimal import Decimal

from . import db


class Orcamento(db.Model):
    """Pré-venda / orçamento salvo sem dar baixa no estoque."""

    __tablename__ = "orcamentos"

    STATUS = ("aberto", "convertido", "cancelado")

    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(24), unique=True, nullable=False, index=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)

    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    desconto = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    validade = db.Column(db.Date, nullable=True)
    observacao = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="aberto")
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    cliente = db.relationship("Cliente")
    usuario = db.relationship("Usuario")
    itens = db.relationship("ItemOrcamento", back_populates="orcamento", cascade="all, delete-orphan")


class ItemOrcamento(db.Model):
    """Item pertencente a um orçamento."""

    __tablename__ = "itens_orcamento"

    id = db.Column(db.Integer, primary_key=True)
    orcamento_id = db.Column(db.Integer, db.ForeignKey("orcamentos.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False)
    nome_produto = db.Column(db.String(120), nullable=False)
    quantidade = db.Column(db.Numeric(10, 3), nullable=False)
    preco_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    desconto_item = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    orcamento = db.relationship("Orcamento", back_populates="itens")
    produto = db.relationship("Produto")
