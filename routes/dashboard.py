from datetime import datetime, date, timedelta

from flask import Blueprint, render_template, current_app

from models.produto import Produto
from models.venda import Venda
from utils import obter_caixa_aberto, para_decimal

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    hoje = date.today()
    inicio_hoje = datetime.combine(hoje, datetime.min.time())
    fim_hoje = datetime.combine(hoje, datetime.max.time())

    vendas_hoje = (
        Venda.query.filter(
            Venda.data_hora.between(inicio_hoje, fim_hoje),
            Venda.status == "concluida",
        )
        .order_by(Venda.data_hora.desc())
        .all()
    )

    faturamento_hoje = para_decimal(sum((v.total for v in vendas_hoje), para_decimal(0)))
    qtd_vendas_hoje = len(vendas_hoje)
    ticket_medio = para_decimal(faturamento_hoje / qtd_vendas_hoje) if qtd_vendas_hoje else para_decimal(0)

    custo_hoje = para_decimal(0)
    for venda in vendas_hoje:
        for item in venda.itens:
            if item.produto and item.produto.preco_custo:
                custo_hoje += para_decimal(item.produto.preco_custo * item.quantidade)
    lucro_estimado_hoje = para_decimal(faturamento_hoje - custo_hoje)

    produtos_ativos = Produto.query.filter_by(ativo=True).all()
    total_produtos = len(produtos_ativos)
    produtos_estoque_baixo = [p for p in produtos_ativos if p.estoque_baixo]
    valor_estoque = para_decimal(
        sum((para_decimal(p.preco_custo * p.estoque) for p in produtos_ativos), para_decimal(0))
    )

    caixa = obter_caixa_aberto()

    ultimas_vendas = (
        Venda.query.filter_by(status="concluida")
        .order_by(Venda.data_hora.desc())
        .limit(8)
        .all()
    )

    totais_pagamento = {}
    for v in vendas_hoje:
        totais_pagamento[v.forma_pagamento] = (
            totais_pagamento.get(v.forma_pagamento, para_decimal(0)) + v.total
        )

    pagamentos_hoje = []
    for forma, total_forma in sorted(totais_pagamento.items(), key=lambda x: x[1], reverse=True):
        pct = float((total_forma / faturamento_hoje) * 100) if faturamento_hoje > 0 else 0.0
        pagamentos_hoje.append(
            {"forma": forma, "total": para_decimal(total_forma), "percentual": round(pct, 1)}
        )

    # Série dos últimos 7 dias para o gráfico de barras
    inicio_7d = datetime.combine(hoje - timedelta(days=6), datetime.min.time())
    vendas_7d = Venda.query.filter(
        Venda.data_hora.between(inicio_7d, fim_hoje),
        Venda.status == "concluida",
    ).all()
    por_dia = {}
    for v in vendas_7d:
        chave = v.data_hora.date()
        por_dia[chave] = por_dia.get(chave, para_decimal(0)) + v.total

    dias_semana = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
    serie_bruta = []
    max_7d = para_decimal(0)
    for offset in range(6, -1, -1):
        d = hoje - timedelta(days=offset)
        val = para_decimal(por_dia.get(d, para_decimal(0)))
        if val > max_7d:
            max_7d = val
        serie_bruta.append((d, val))

    faturamento_7_dias = []
    for d, val in serie_bruta:
        altura = round(float((val / max_7d) * 100), 1) if max_7d > 0 else 0.0
        faturamento_7_dias.append({
            "dia": dias_semana[d.weekday()],
            "data": d.strftime("%d/%m"),
            "total": val,
            "altura": max(altura, 4.0) if val > 0 else 0.0,
            "hoje": d == hoje,
        })

    return render_template(
        "dashboard.html",
        nome_loja=current_app.config.get("NOME_LOJA"),
        faturamento_hoje=faturamento_hoje,
        lucro_estimado_hoje=lucro_estimado_hoje,
        qtd_vendas_hoje=qtd_vendas_hoje,
        ticket_medio=ticket_medio,
        total_produtos=total_produtos,
        valor_estoque=valor_estoque,
        produtos_estoque_baixo=produtos_estoque_baixo,
        caixa=caixa,
        ultimas_vendas=ultimas_vendas,
        pagamentos_hoje=pagamentos_hoje,
        faturamento_7_dias=faturamento_7_dias,
    )
