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
    preco_promocional = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    qtd_atacado = db.Column(db.Numeric(10, 3), nullable=False, default=Decimal("0.000"))
    preco_atacado = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    estoque = db.Column(db.Numeric(10, 3), nullable=False, default=Decimal("0.000"))
    estoque_minimo = db.Column(db.Numeric(10, 3), nullable=False, default=Decimal("0.000"))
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

    @property
    def em_promocao(self):
        return bool(self.preco_promocional and self.preco_promocional > 0 and self.preco_promocional < self.preco_venda)

    def preco_para_quantidade(self, quantidade):
        """Retorna o menor preço aplicável (promocional ou atacado se atingir quantidade)."""
        candidatos = [self.preco_venda]
        if self.em_promocao:
            candidatos.append(self.preco_promocional)
        if (
            self.qtd_atacado
            and self.preco_atacado
            and self.qtd_atacado > 0
            and self.preco_atacado > 0
            and Decimal(str(quantidade)) >= Decimal(str(self.qtd_atacado))
        ):
            candidatos.append(self.preco_atacado)
        return min(candidatos)

    def to_dict(self):
        return {
            "id": self.id,
            "codigo": self.codigo,
            "nome": self.nome,
            "descricao": self.descricao,
            "categoria": self.categoria,
            "preco_custo": float(self.preco_custo),
            "preco_venda": float(self.preco_venda),
            "preco_promocional": float(self.preco_promocional or 0),
            "em_promocao": self.em_promocao,
            "qtd_atacado": float(self.qtd_atacado or 0),
            "preco_atacado": float(self.preco_atacado or 0),
            "estoque": float(self.estoque or 0),
            "estoque_minimo": float(self.estoque_minimo or 0),
            "unidade": self.unidade,
            "ativo": self.ativo,
            "estoque_baixo": self.estoque_baixo,
        }

    def __repr__(self):
        return f"<Produto {self.codigo} - {self.nome}>"
