from datetime import datetime
from decimal import Decimal

from . import db


class TrocaDevolucao(db.Model):
    """Devolução parcial de itens de uma venda, gerando vale-troca ou reembolso."""

    __tablename__ = "trocas_devolucoes"

    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey("vendas.id"), nullable=False, index=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)

    valor_total = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    tipo_destino = db.Column(db.String(30), nullable=False, default="vale_troca")  # vale_troca | reembolso_dinheiro
    observacao = db.Column(db.String(255), nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    venda = db.relationship("Venda")
    cliente = db.relationship("Cliente")
    itens = db.relationship("ItemTroca", back_populates="troca", cascade="all, delete-orphan")


class ItemTroca(db.Model):
    """Item devolvido em uma troca parcial."""

    __tablename__ = "itens_troca"

    id = db.Column(db.Integer, primary_key=True)
    troca_id = db.Column(db.Integer, db.ForeignKey("trocas_devolucoes.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False)
    nome_produto = db.Column(db.String(120), nullable=False)
    quantidade = db.Column(db.Numeric(10, 3), nullable=False)
    valor_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    troca = db.relationship("TrocaDevolucao", back_populates="itens")
    produto = db.relationship("Produto")
