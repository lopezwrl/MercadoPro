"""
Funções utilitárias usadas por mais de um módulo de rotas.

Mantidas em um único lugar para evitar duplicação e facilitar testes futuros.
"""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

from models import db
from models.caixa import Caixa
from models.venda import Venda


def para_decimal(valor, padrao="0.00"):
    """Converte qualquer entrada (str, int, float, None) em Decimal seguro,
    arredondado para 2 casas decimais. Nunca lança exceção: em caso de valor
    inválido, retorna o padrão informado.
    """
    if valor is None or valor == "":
        valor = padrao
    try:
        if isinstance(valor, str):
            valor = valor.strip()
            # Aceita tanto "1234.56" quanto o formato brasileiro "1.234,56".
            if "," in valor:
                valor = valor.replace(".", "").replace(",", ".")
        d = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        d = Decimal(padrao)
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def gerar_numero_venda():
    """Gera um número sequencial e legível para a venda, ex.: VD-20260918-0001."""
    hoje = datetime.utcnow().strftime("%Y%m%d")
    prefixo = f"VD-{hoje}-"
    ultima = (
        Venda.query.filter(Venda.numero.like(f"{prefixo}%"))
        .order_by(Venda.id.desc())
        .first()
    )
    if ultima:
        sequencial = int(ultima.numero.split("-")[-1]) + 1
    else:
        sequencial = 1
    return f"{prefixo}{sequencial:04d}"


def obter_caixa_aberto():
    """Retorna o caixa atualmente aberto, ou None se nenhum estiver aberto."""
    return Caixa.query.filter_by(status=Caixa.STATUS_ABERTO).first()
