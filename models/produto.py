from datetime import datetime
from decimal import Decimal

from . import db


class Produto(db.Model):
    """Representa um produto do estoque da loja.

    `codigo` é único e pode futuramente ser usado como código de barras
    (EAN-13, por exemplo) sem necessidade de alterar a estrutura da tabela.
    """

    __tablename__ = "produtos"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False, index=True)
    nome = db.Column(db.String(120), nullable=False, index=True)
    descricao = db.Column(db.String(255), nullable=True)
    categoria = db.Column(db.String(60), nullable=True, index=True)

    # Numeric com precisão fixa evita erros de arredondamento de ponto flutuante.
    preco_custo = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    preco_venda = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    estoque = db.Column(db.Integer, nullable=False, default=0)
    estoque_minimo = db.Column(db.Integer, nullable=False, default=0)
    unidade = db.Column(db.String(10), nullable=False, default="UN")  # UN, KG, CX, PCT...

    ativo = db.Column(db.Boolean, nullable=False, default=True)

    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    itens_venda = db.relationship("ItemVenda", back_populates="produto")

    @property
    def estoque_baixo(self):
        return self.estoque <= self.estoque_minimo

    @property
    def margem(self):
        """Margem de lucro percentual sobre o preço de custo."""
        if not self.preco_custo:
            return None
        return (self.preco_venda - self.preco_custo) / self.preco_custo * 100

    def to_dict(self):
        return {
            "id": self.id,
            "codigo": self.codigo,
            "nome": self.nome,
            "descricao": self.descricao,
            "categoria": self.categoria,
            "preco_custo": float(self.preco_custo),
            "preco_venda": float(self.preco_venda),
            "estoque": self.estoque,
            "estoque_minimo": self.estoque_minimo,
            "unidade": self.unidade,
            "ativo": self.ativo,
            "estoque_baixo": self.estoque_baixo,
        }

    def __repr__(self):
        return f"<Produto {self.codigo} - {self.nome}>"
