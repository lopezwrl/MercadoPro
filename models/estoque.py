from datetime import datetime

from . import db


class MovimentacaoEstoque(db.Model):
    """Histórico de entradas, saídas, ajustes manuais, vendas e estornos de estoque."""

    __tablename__ = "movimentacoes_estoque"

    TIPOS = ("entrada", "saida", "ajuste", "venda", "estorno")

    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False, index=True)
    tipo = db.Column(db.String(20), nullable=False)
    quantidade = db.Column(db.Numeric(10, 3), nullable=False)
    saldo_anterior = db.Column(db.Numeric(10, 3), nullable=False)
    saldo_novo = db.Column(db.Numeric(10, 3), nullable=False)
    observacao = db.Column(db.String(255), nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    produto = db.relationship("Produto", backref=db.backref("movimentacoes_estoque", lazy="dynamic"))
