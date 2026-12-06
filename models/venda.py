import json
from datetime import datetime
from decimal import Decimal

from . import db


class Venda(db.Model):
    """Cabeçalho de uma venda realizada no PDV."""

    __tablename__ = "vendas"

    FORMAS_PAGAMENTO = ("dinheiro", "pix", "debito", "credito", "fiado", "vale_troca", "misto")
    STATUS = ("concluida", "cancelada")

    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False, index=True)

    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    desconto = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    forma_pagamento = db.Column(db.String(20), nullable=False)
    pagamentos_json = db.Column(db.Text, nullable=True, default="[]")
    taxa_cartao = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    valor_recebido = db.Column(db.Numeric(10, 2), nullable=True)
    troco = db.Column(db.Numeric(10, 2), nullable=True, default=Decimal("0.00"))

    status = db.Column(db.String(20), nullable=False, default="concluida")

    caixa_id = db.Column(db.Integer, db.ForeignKey("caixas.id"), nullable=True)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)

    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    itens = db.relationship(
        "ItemVenda", back_populates="venda", cascade="all, delete-orphan"
    )
    caixa = db.relationship("Caixa", back_populates="vendas")
    cliente = db.relationship("Cliente")
    usuario = db.relationship("Usuario")

    @property
    def pagamentos(self):
        try:
            lista = json.loads(self.pagamentos_json or "[]")
            if lista:
                return lista
        except ValueError:
            pass
        return [{"forma": self.forma_pagamento, "valor": float(self.total)}]

    @property
    def quantidade_itens(self):
        return sum(item.quantidade for item in self.itens)

    def to_dict(self, detalhado=False):
        data = {
            "id": self.id,
            "numero": self.numero,
            "subtotal": float(self.subtotal),
            "desconto": float(self.desconto),
            "total": float(self.total),
            "forma_pagamento": self.forma_pagamento,
            "pagamentos": self.pagamentos,
            "taxa_cartao": float(self.taxa_cartao or 0),
            "cliente_nome": self.cliente.nome if self.cliente else None,
            "cliente_telefone": self.cliente.telefone if self.cliente else None,
            "operador_nome": self.usuario.nome if self.usuario else None,
            "valor_recebido": float(self.valor_recebido) if self.valor_recebido is not None else None,
            "troco": float(self.troco) if self.troco is not None else None,
            "status": self.status,
            "data_hora": self.data_hora.strftime("%d/%m/%Y %H:%M:%S"),
            "quantidade_itens": self.quantidade_itens,
        }
        if detalhado:
            data["itens"] = [item.to_dict() for item in self.itens]
        return data

    def __repr__(self):
        return f"<Venda {self.numero} - R$ {self.total}>"


class ItemVenda(db.Model):
    """Item (linha) de uma venda, referenciando o produto vendido."""

    __tablename__ = "itens_venda"

    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey("vendas.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False)

    # Guardamos nome e preço no momento da venda: se o produto for
    # renomeado ou tiver o preço alterado depois, o histórico não muda.
    nome_produto = db.Column(db.String(120), nullable=False)
    quantidade = db.Column(db.Numeric(10, 3), nullable=False)
    preco_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    desconto_item = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    venda = db.relationship("Venda", back_populates="itens")
    produto = db.relationship("Produto", back_populates="itens_venda")

    def to_dict(self):
        return {
            "id": self.id,
            "produto_id": self.produto_id,
            "nome_produto": self.nome_produto,
            "quantidade": float(self.quantidade),
            "preco_unitario": float(self.preco_unitario),
            "desconto_item": float(self.desconto_item or 0),
            "subtotal": float(self.subtotal),
        }
