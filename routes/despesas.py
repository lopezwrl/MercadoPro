from datetime import datetime, date
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db
from models.caixa import MovimentacaoCaixa
from models.despesa import Despesa
from utils import para_decimal, obter_caixa_aberto, admin_requerido, registrar_auditoria

despesas_bp = Blueprint("despesas", __name__, url_prefix="/despesas")


@despesas_bp.route("/")
@admin_requerido
def listar():
    filtro = request.args.get("filtro", "pendentes")
    query = Despesa.query
    if filtro == "pendentes":
        query = query.filter(Despesa.pago.is_(False))
    elif filtro == "pagas":
        query = query.filter(Despesa.pago.is_(True))

    despesas = query.order_by(Despesa.vencimento.asc()).limit(200).all()
    total_pendente = para_decimal(
        sum((d.valor for d in Despesa.query.filter_by(pago=False).all()), Decimal("0.00"))
    )
    total_pago_mes = para_decimal(
        sum(
            (
                d.valor
                for d in Despesa.query.filter_by(pago=True).all()
                if d.data_pagamento and d.data_pagamento.month == date.today().month and d.data_pagamento.year == date.today().year
            ),
            Decimal("0.00"),
        )
    )

    return render_template(
        "despesas.html",
        despesas=despesas,
        categorias=Despesa.CATEGORIAS,
        filtro=filtro,
        hoje=date.today(),
        total_pendente=total_pendente,
        total_pago_mes=total_pago_mes,
    )


@despesas_bp.route("/nova", methods=["POST"])
@admin_requerido
def criar():
    descricao = request.form.get("descricao", "").strip()
    categoria = request.form.get("categoria", "Outros").strip()
    valor = para_decimal(request.form.get("valor"))
    vencimento_str = request.form.get("vencimento", "")
    observacao = request.form.get("observacao", "").strip()[:255]

    if not descricao or valor <= 0:
        flash("Informe descrição e valor maior que zero.", "erro")
        return redirect(url_for("despesas.listar"))

    try:
        vencimento = datetime.strptime(vencimento_str, "%Y-%m-%d").date()
    except ValueError:
        vencimento = date.today()

    d = Despesa(
        descricao=descricao[:160],
        categoria=categoria,
        valor=valor,
        vencimento=vencimento,
        pago=False,
        observacao=observacao,
    )
    db.session.add(d)
    registrar_auditoria("Cadastro de despesa", f"{descricao} (R$ {valor:.2f})")
    db.session.commit()
    flash("Conta a pagar cadastrada.", "sucesso")
    return redirect(url_for("despesas.listar"))


@despesas_bp.route("/<int:despesa_id>/pagar", methods=["POST"])
@admin_requerido
def pagar(despesa_id):
    d = Despesa.query.get_or_404(despesa_id)
    if d.pago:
        return redirect(url_for("despesas.listar"))

    usar_caixa = request.form.get("saiu_do_caixa") == "on"
    if usar_caixa:
        caixa = obter_caixa_aberto()
        if not caixa:
            flash("Não há caixa aberto para retirar o pagamento da gaveta.", "erro")
            return redirect(url_for("despesas.listar"))
        if d.valor > caixa.saldo_atual:
            flash("Saldo insuficiente em caixa para pagar esta conta.", "erro")
            return redirect(url_for("despesas.listar"))
        db.session.add(
            MovimentacaoCaixa(
                caixa_id=caixa.id,
                tipo="saida",
                descricao=f"Despesa: {d.descricao}",
                valor=d.valor,
            )
        )
        d.saiu_do_caixa = True

    d.pago = True
    d.data_pagamento = datetime.utcnow()
    registrar_auditoria("Pagamento de despesa", f"{d.descricao} (R$ {d.valor:.2f})")
    db.session.commit()
    flash(f"Despesa '{d.descricao}' marcada como paga.", "sucesso")
    return redirect(url_for("despesas.listar"))


@despesas_bp.route("/<int:despesa_id>/excluir", methods=["POST"])
@admin_requerido
def excluir(despesa_id):
    d = Despesa.query.get_or_404(despesa_id)
    registrar_auditoria("Exclusão de despesa", f"{d.descricao} (R$ {d.valor:.2f})")
    db.session.delete(d)
    db.session.commit()
    flash("Despesa removida.", "sucesso")
    return redirect(url_for("despesas.listar"))
