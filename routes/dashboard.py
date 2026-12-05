from datetime import datetime, date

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
        Venda.query.filter(Venda.data_hora.between(inicio_hoje, fim_hoje))
        .order_by(Venda.data_hora.desc())
        .all()
    )

    faturamento_hoje = para_decimal(sum((v.total for v in vendas_hoje), para_decimal(0)))
    qtd_vendas_hoje = len(vendas_hoje)
    ticket_medio = para_decimal(faturamento_hoje / qtd_vendas_hoje) if qtd_vendas_hoje else para_decimal(0)

    total_produtos = Produto.query.filter_by(ativo=True).count()
    produtos_estoque_baixo = [p for p in Produto.query.filter_by(ativo=True).all() if p.estoque_baixo]

    caixa = obter_caixa_aberto()

    ultimas_vendas = Venda.query.order_by(Venda.data_hora.desc()).limit(8).all()

    return render_template(
        "dashboard.html",
        nome_loja=current_app.config.get("NOME_LOJA"),
        faturamento_hoje=faturamento_hoje,
        qtd_vendas_hoje=qtd_vendas_hoje,
        ticket_medio=ticket_medio,
        total_produtos=total_produtos,
        produtos_estoque_baixo=produtos_estoque_baixo,
        caixa=caixa,
        ultimas_vendas=ultimas_vendas,
    )
