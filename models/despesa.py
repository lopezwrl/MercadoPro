from datetime import datetime
from decimal import Decimal

from . import db


class Despesa(db.Model):
    """Contas a pagar e despesas operacionais da loja (aluguel, luz, boletos)."""

    __tablename__ = "despesas"

    CATEGORIAS = (
        "Aluguel",
        "Energia / Água",
        "Internet / Telefone",
        "Fornecedor / Mercadoria",
        "Salários",
        "Impostos / Taxas",
        "Manutenção",
        "Outros",
    )

    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(160), nullable=False)
    categoria = db.Column(db.String(60), nullable=False, default="Outros")
    valor = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    vencimento = db.Column(db.Date, nullable=False, index=True)
    pago = db.Column(db.Boolean, nullable=False, default=False)
    data_pagamento = db.Column(db.DateTime, nullable=True)
    saiu_do_caixa = db.Column(db.Boolean, nullable=False, default=False)
    observacao = db.Column(db.String(255), nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
