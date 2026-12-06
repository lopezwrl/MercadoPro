from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db
from models.caixa import Caixa, MovimentacaoCaixa
from utils import para_decimal, obter_caixa_aberto, obter_usuario_atual, registrar_auditoria

caixa_bp = Blueprint("caixa", __name__, url_prefix="/caixa")


@caixa_bp.route("/")
def index():
    caixa = obter_caixa_aberto()
    ultimos_caixas = (
        Caixa.query.filter(Caixa.status == Caixa.STATUS_FECHADO)
        .order_by(Caixa.data_fechamento.desc())
        .limit(10)
        .all()
    )
    return render_template("caixa.html", caixa=caixa, ultimos_caixas=ultimos_caixas)


@caixa_bp.route("/abrir", methods=["POST"])
def abrir():
    if obter_caixa_aberto():
        flash("Já existe um caixa aberto.", "aviso")
        return redirect(url_for("caixa.index"))

    saldo_inicial = para_decimal(request.form.get("saldo_inicial"))
    if saldo_inicial < 0:
        flash("O saldo inicial não pode ser negativo.", "erro")
        return redirect(url_for("caixa.index"))

    usuario = obter_usuario_atual()
    novo_caixa = Caixa(
        data_abertura=datetime.utcnow(),
        saldo_inicial=saldo_inicial,
        status=Caixa.STATUS_ABERTO,
        usuario_id=usuario.id if usuario else None,
    )
    db.session.add(novo_caixa)
    db.session.commit()
    flash("Caixa aberto com sucesso.", "sucesso")
    return redirect(url_for("caixa.index"))


@caixa_bp.route("/fechar", methods=["POST"])
def fechar():
    caixa = obter_caixa_aberto()
    if not caixa:
        flash("Não há caixa aberto para fechar.", "erro")
        return redirect(url_for("caixa.index"))

    saldo_esperado = caixa.saldo_atual
    contado_raw = request.form.get("saldo_contado", "").strip()
    saldo_contado = para_decimal(contado_raw) if contado_raw else saldo_esperado
    diferenca = para_decimal(saldo_contado - saldo_esperado)
    observacao = request.form.get("observacao_fechamento", "").strip()[:255]

    caixa.saldo_final = saldo_esperado
    caixa.saldo_contado = saldo_contado
    caixa.diferenca = diferenca
    caixa.observacao_fechamento = observacao
    caixa.data_fechamento = datetime.utcnow()
    caixa.status = Caixa.STATUS_FECHADO
    registrar_auditoria(
        "Fechamento de caixa",
        f"Esperado R$ {saldo_esperado:.2f} · Contado R$ {saldo_contado:.2f} · Dif R$ {diferenca:.2f}",
    )
    db.session.commit()
    flash(
        f"Caixa fechado. Esperado: R$ {saldo_esperado:.2f} · Contado: R$ {saldo_contado:.2f} · Diferença: R$ {diferenca:.2f}".replace(".", ","),
        "sucesso",
    )
    return redirect(url_for("caixa.index"))


@caixa_bp.route("/movimentacao", methods=["POST"])
def movimentacao():
    caixa = obter_caixa_aberto()
    if not caixa:
        flash("Não há caixa aberto.", "erro")
        return redirect(url_for("caixa.index"))

    tipo = request.form.get("tipo")
    descricao = request.form.get("descricao", "").strip()
    valor = para_decimal(request.form.get("valor"))

    if tipo not in ("entrada", "saida"):
        flash("Tipo de movimentação inválido.", "erro")
        return redirect(url_for("caixa.index"))

    if valor <= 0:
        flash("O valor da movimentação deve ser maior que zero.", "erro")
        return redirect(url_for("caixa.index"))

    if tipo == "saida" and valor > caixa.saldo_atual:
        flash("Saldo insuficiente em caixa para esta saída.", "erro")
        return redirect(url_for("caixa.index"))

    db.session.add(MovimentacaoCaixa(
        caixa_id=caixa.id,
        tipo=tipo,
        descricao=descricao or ("Entrada manual" if tipo == "entrada" else "Saída manual"),
        valor=valor,
    ))
    db.session.commit()
    flash("Movimentação registrada.", "sucesso")
    return redirect(url_for("caixa.index"))
