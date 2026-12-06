from datetime import datetime
from decimal import Decimal

from . import db


class Fornecedor(db.Model):
    """Fornecedor de mercadorias para compras e reposição em lote."""

    __tablename__ = "fornecedores"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False, index=True)
    documento = db.Column(db.String(40), nullable=True)
    telefone = db.Column(db.String(40), nullable=True)
    contato = db.Column(db.String(100), nullable=True)
    observacao = db.Column(db.String(255), nullable=True)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    compras = db.relationship("CompraLote", back_populates="fornecedor")


class CompraLote(db.Model):
    """Entrada de mercadoria em lote (nota / pedido de compra)."""

    __tablename__ = "compras_lote"

    id = db.Column(db.Integer, primary_key=True)
    fornecedor_id = db.Column(db.Integer, db.ForeignKey("fornecedores.id"), nullable=True)
    numero_nota = db.Column(db.String(60), nullable=True)
    total = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    observacao = db.Column(db.String(255), nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    fornecedor = db.relationship("Fornecedor", back_populates="compras")
    itens = db.relationship(
        "ItemCompra", back_populates="compra", cascade="all, delete-orphan"
    )


class ItemCompra(db.Model):
    """Item pertencente a uma entrada em lote."""

    __tablename__ = "itens_compra"

    id = db.Column(db.Integer, primary_key=True)
    compra_id = db.Column(db.Integer, db.ForeignKey("compras_lote.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False)
    nome_produto = db.Column(db.String(120), nullable=False)
    quantidade = db.Column(db.Numeric(10, 3), nullable=False)
    custo_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    compra = db.relationship("CompraLote", back_populates="itens")
    produto = db.relationship("Produto")
