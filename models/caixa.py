from datetime import datetime
from decimal import Decimal

from . import db


class Caixa(db.Model):
    """Representa um período de caixa (abertura até fechamento)."""

    __tablename__ = "caixas"

    STATUS_ABERTO = "aberto"
    STATUS_FECHADO = "fechado"

    id = db.Column(db.Integer, primary_key=True)
    data_abertura = db.Column(db.DateTime, default=datetime.utcnow)
    data_fechamento = db.Column(db.DateTime, nullable=True)

    saldo_inicial = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    saldo_final = db.Column(db.Numeric(10, 2), nullable=True)
    saldo_contado = db.Column(db.Numeric(10, 2), nullable=True)
    diferenca = db.Column(db.Numeric(10, 2), nullable=True)
    observacao_fechamento = db.Column(db.String(255), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)

    status = db.Column(db.String(20), nullable=False, default=STATUS_ABERTO)

    movimentacoes = db.relationship(
        "MovimentacaoCaixa", back_populates="caixa", cascade="all, delete-orphan"
    )
    vendas = db.relationship("Venda", back_populates="caixa")
    usuario = db.relationship("Usuario")

    def _total_por_tipo(self, tipo):
        return sum(
            (m.valor for m in self.movimentacoes if m.tipo == tipo), Decimal("0.00")
        )

    @property
    def total_entradas(self):
        return self._total_por_tipo("entrada")

    @property
    def total_saidas(self):
        return self._total_por_tipo("saida")

    @property
    def total_vendas_dinheiro(self):
        return self._total_por_tipo("venda")

    @property
    def saldo_atual(self):
        """Saldo esperado em caixa neste momento (sem considerar cartão/pix)."""
        return (
            self.saldo_inicial
            + self.total_entradas
            + self.total_vendas_dinheiro
            - self.total_saidas
        )

    def to_dict(self):
        return {
            "id": self.id,
            "data_abertura": self.data_abertura.strftime("%d/%m/%Y %H:%M:%S"),
            "data_fechamento": (
                self.data_fechamento.strftime("%d/%m/%Y %H:%M:%S")
                if self.data_fechamento
                else None
            ),
            "saldo_inicial": float(self.saldo_inicial),
            "saldo_final": float(self.saldo_final) if self.saldo_final is not None else None,
            "status": self.status,
            "total_entradas": float(self.total_entradas),
            "total_saidas": float(self.total_saidas),
            "total_vendas_dinheiro": float(self.total_vendas_dinheiro),
            "saldo_atual": float(self.saldo_atual),
        }


class MovimentacaoCaixa(db.Model):
    """Lançamento manual (entrada/saída) ou automático (venda) no caixa."""

    __tablename__ = "movimentacoes_caixa"

    TIPOS = ("entrada", "saida", "venda")

    id = db.Column(db.Integer, primary_key=True)
    caixa_id = db.Column(db.Integer, db.ForeignKey("caixas.id"), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    descricao = db.Column(db.String(255), nullable=True)
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)

    caixa = db.relationship("Caixa", back_populates="movimentacoes")

    def to_dict(self):
        return {
            "id": self.id,
            "tipo": self.tipo,
            "descricao": self.descricao,
            "valor": float(self.valor),
            "data_hora": self.data_hora.strftime("%d/%m/%Y %H:%M:%S"),
        }
