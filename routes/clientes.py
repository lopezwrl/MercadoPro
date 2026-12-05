from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from sqlalchemy import or_

from models import db
from models.caixa import MovimentacaoCaixa
from models.cliente import Cliente, MovimentacaoFiado
from utils import para_decimal, obter_caixa_aberto

clientes_bp = Blueprint("clientes", __name__, url_prefix="/clientes")


@clientes_bp.route("/")
def listar():
    termo = request.args.get("q", "").strip()
    filtro = request.args.get("filtro", "todos")  # todos | devedores

    query = Cliente.query
    if termo:
        like = f"%{termo}%"
        query = query.filter(or_(Cliente.nome.ilike(like), Cliente.telefone.ilike(like), Cliente.documento.ilike(like)))
    if filtro == "devedores":
        query = query.filter(Cliente.saldo_devedor > 0)

    clientes = query.order_by(Cliente.saldo_devedor.desc(), Cliente.nome.asc()).all()
    total_a_receber = para_decimal(sum((c.saldo_devedor for c in Cliente.query.all()), para_decimal(0)))
    qtd_devedores = Cliente.query.filter(Cliente.saldo_devedor > 0).count()

    return render_template(
        "clientes.html",
        clientes=clientes,
        termo=termo,
        filtro=filtro,
        total_a_receber=total_a_receber,
        qtd_devedores=qtd_devedores,
    )


@clientes_bp.route("/novo", methods=["POST"])
def criar():
    nome = request.form.get("nome", "").strip()
    if not nome:
        flash("O nome do cliente é obrigatório.", "erro")
        return redirect(url_for("clientes.listar"))

    limite = para_decimal(request.form.get("limite_credito"))
    if limite < 0:
        limite = para_decimal(0)

    c = Cliente(
        nome=nome[:120],
        telefone=request.form.get("telefone", "").strip()[:40],
        documento=request.form.get("documento", "").strip()[:40],
        limite_credito=limite,
        observacao=request.form.get("observacao", "").strip()[:255],
        ativo=True,
    )
    db.session.add(c)
    db.session.commit()
    flash(f"Cliente '{c.nome}' cadastrado.", "sucesso")
    return redirect(url_for("clientes.listar"))


@clientes_bp.route("/<int:cliente_id>/editar", methods=["POST"])
def editar(cliente_id):
    c = Cliente.query.get_or_404(cliente_id)
    nome = request.form.get("nome", "").strip()
    if not nome:
        flash("Nome do cliente é obrigatório.", "erro")
        return redirect(url_for("clientes.listar"))

    limite = para_decimal(request.form.get("limite_credito"))
    c.nome = nome[:120]
    c.telefone = request.form.get("telefone", "").strip()[:40]
    c.documento = request.form.get("documento", "").strip()[:40]
    c.limite_credito = max(para_decimal(0), limite)
    c.observacao = request.form.get("observacao", "").strip()[:255]
    db.session.commit()
    flash(f"Cadastro de '{c.nome}' atualizado.", "sucesso")
    return redirect(url_for("clientes.listar"))


@clientes_bp.route("/<int:cliente_id>/pagar", methods=["POST"])
def registrar_pagamento(cliente_id):
    c = Cliente.query.get_or_404(cliente_id)
    valor = para_decimal(request.form.get("valor"))
    forma = request.form.get("forma_pagamento", "dinheiro").strip().lower()
    observacao = request.form.get("observacao", "").strip()[:200]

    if valor <= 0:
        flash("Informe um valor de pagamento maior que zero.", "erro")
        return redirect(url_for("clientes.listar"))

    if valor > c.saldo_devedor:
        flash(f"Valor excede o saldo devedor atual (R$ {c.saldo_devedor:.2f}).", "erro")
        return redirect(url_for("clientes.listar"))

    c.saldo_devedor = para_decimal(c.saldo_devedor - valor)
    db.session.add(
        MovimentacaoFiado(
            cliente_id=c.id,
            tipo="pagamento",
            valor=valor,
            forma_pagamento=forma,
            descricao=observacao or f"Pagamento de fiado ({forma})",
        )
    )

    if forma == "dinheiro":
        caixa = obter_caixa_aberto()
        if caixa:
            db.session.add(
                MovimentacaoCaixa(
                    caixa_id=caixa.id,
                    tipo="entrada",
                    descricao=f"Recebimento fiado - {c.nome}",
                    valor=valor,
                )
            )

    db.session.commit()
    flash(f"Recebimento de R$ {valor:.2f} registrado para '{c.nome}'.", "sucesso")
    return redirect(url_for("clientes.listar"))


@clientes_bp.route("/<int:cliente_id>/extrato")
def extrato(cliente_id):
    c = Cliente.query.get_or_404(cliente_id)
    movs = (
        MovimentacaoFiado.query.filter_by(cliente_id=c.id)
        .order_by(MovimentacaoFiado.data_hora.desc())
        .limit(50)
        .all()
    )
    return jsonify({
        "cliente": c.to_dict(),
        "movimentacoes": [
            {
                "tipo": m.tipo,
                "valor": float(m.valor),
                "forma_pagamento": m.forma_pagamento or "",
                "descricao": m.descricao or "",
                "data_hora": m.data_hora.strftime("%d/%m/%Y %H:%M"),
            }
            for m in movs
        ],
    })


@clientes_bp.route("/api/buscar")
def api_buscar():
    termo = request.args.get("q", "").strip()
    query = Cliente.query.filter(Cliente.ativo.is_(True))
    if termo:
        like = f"%{termo}%"
        query = query.filter(or_(Cliente.nome.ilike(like), Cliente.telefone.ilike(like)))
    clientes = query.order_by(Cliente.nome.asc()).limit(20).all()
    return jsonify([c.to_dict() for c in clientes])
