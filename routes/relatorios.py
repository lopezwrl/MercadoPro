from datetime import datetime, date, timedelta
from decimal import Decimal

from flask import Blueprint, render_template, request

from models.despesa import Despesa
from models.produto import Produto
from models.venda import Venda
from utils import para_decimal, admin_requerido

relatorios_bp = Blueprint("relatorios", __name__, url_prefix="/relatorios")


@relatorios_bp.route("/")
@admin_requerido
def index():
    hoje = date.today()
    periodo = request.args.get("periodo", "7d")
    inicio_str = request.args.get("inicio", "")
    fim_str = request.args.get("fim", "")

    if inicio_str and fim_str:
        try:
            data_ini = datetime.strptime(inicio_str, "%Y-%m-%d").date()
            data_fim = datetime.strptime(fim_str, "%Y-%m-%d").date()
            periodo = "custom"
        except ValueError:
            data_ini, data_fim = hoje - timedelta(days=6), hoje
    elif periodo == "hoje":
        data_ini, data_fim = hoje, hoje
    elif periodo == "30d":
        data_ini, data_fim = hoje - timedelta(days=29), hoje
    else:
        periodo = "7d"
        data_ini, data_fim = hoje - timedelta(days=6), hoje

    dt_ini = datetime.combine(data_ini, datetime.min.time())
    dt_fim = datetime.combine(data_fim, datetime.max.time())

    vendas = (
        Venda.query.filter(Venda.data_hora.between(dt_ini, dt_fim), Venda.status == "concluida")
        .order_by(Venda.data_hora.desc())
        .all()
    )

    faturamento = para_decimal(sum((v.total for v in vendas), Decimal("0.00")))
    descontos = para_decimal(sum((v.desconto for v in vendas), Decimal("0.00")))
    taxas = para_decimal(sum((v.taxa_cartao or Decimal("0.00") for v in vendas), Decimal("0.00")))

    custo_mercadorias = para_decimal(0)
    ranking = {}

    for v in vendas:
        for item in v.itens:
            custo_unit = item.produto.preco_custo if (item.produto and item.produto.preco_custo) else Decimal("0.00")
            custo_mercadorias += para_decimal(custo_unit * item.quantidade)

            chave = item.produto_id
            if chave not in ranking:
                ranking[chave] = {
                    "nome": item.nome_produto,
                    "qtd": 0,
                    "receita": Decimal("0.00"),
                }
            ranking[chave]["qtd"] += item.quantidade
            ranking[chave]["receita"] += item.subtotal

    lucro_liquido = para_decimal(faturamento - custo_mercadorias - taxas)

    despesas_pagas = Despesa.query.filter(
        Despesa.pago.is_(True),
        Despesa.data_pagamento.between(dt_ini, dt_fim),
    ).all()
    total_despesas = para_decimal(sum((d.valor for d in despesas_pagas), Decimal("0.00")))
    resultado_dre = para_decimal(lucro_liquido - total_despesas)

    # Curva ABC ordenada por receita
    curva_abc = sorted(ranking.values(), key=lambda x: x["receita"], reverse=True)
    acumulado = Decimal("0.00")
    for row in curva_abc:
        pct = float((row["receita"] / faturamento) * 100) if faturamento > 0 else 0.0
        acumulado += row["receita"]
        pct_acum = float((acumulado / faturamento) * 100) if faturamento > 0 else 0.0
        row["percentual"] = round(pct, 1)
        row["acumulado"] = round(pct_acum, 1)
        row["classe"] = "A" if pct_acum <= 80 else ("B" if pct_acum <= 95 else "C")

    vendidos_ids = set(ranking.keys())
    produtos_parados = (
        Produto.query.filter(Produto.ativo.is_(True), Produto.estoque > 0)
        .order_by(Produto.estoque.desc())
        .all()
    )
    produtos_parados = [p for p in produtos_parados if p.id not in vendidos_ids][:15]

    return render_template(
        "relatorios.html",
        periodo=periodo,
        inicio=data_ini.isoformat(),
        fim=data_fim.isoformat(),
        qtd_vendas=len(vendas),
        faturamento=faturamento,
        descontos=descontos,
        taxas=taxas,
        custo_mercadorias=custo_mercadorias,
        lucro_liquido=lucro_liquido,
        total_despesas=total_despesas,
        resultado_dre=resultado_dre,
        curva_abc=curva_abc[:25],
        produtos_parados=produtos_parados,
    )
