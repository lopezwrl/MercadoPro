from datetime import datetime
from decimal import Decimal

from . import db


class Cliente(db.Model):
    """Cliente cadastrado para identificação no PDV e controle de crediário/fiado."""

    __tablename__ = "clientes"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False, index=True)
    telefone = db.Column(db.String(40), nullable=True)
    documento = db.Column(db.String(40), nullable=True)
    limite_credito = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    saldo_devedor = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    credito_loja = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    observacao = db.Column(db.String(255), nullable=True)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    movimentacoes = db.relationship(
        "MovimentacaoFiado", back_populates="cliente", cascade="all, delete-orphan"
    )

    @property
    def limite_disponivel(self):
        if self.limite_credito <= 0:
            return None  # Sem limite definido
        return max(Decimal("0.00"), self.limite_credito - self.saldo_devedor)

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "telefone": self.telefone or "",
            "documento": self.documento or "",
            "limite_credito": float(self.limite_credito),
            "saldo_devedor": float(self.saldo_devedor),
            "credito_loja": float(self.credito_loja or 0),
            "ativo": self.ativo,
        }


class MovimentacaoFiado(db.Model):
    """Lançamento de débito (venda a prazo) ou pagamento na conta do cliente."""

    __tablename__ = "movimentacoes_fiado"

    id = db.Column(db.Integer, primary_key=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=False, index=True)
    venda_id = db.Column(db.Integer, db.ForeignKey("vendas.id"), nullable=True)
    tipo = db.Column(db.String(20), nullable=False)  # debito | pagamento | estorno
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    forma_pagamento = db.Column(db.String(20), nullable=True)
    descricao = db.Column(db.String(255), nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    cliente = db.relationship("Cliente", back_populates="movimentacoes")
