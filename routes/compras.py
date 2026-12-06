from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify

from models import db
from models.estoque import MovimentacaoEstoque
from models.fornecedor import Fornecedor, CompraLote, ItemCompra
from models.produto import Produto
from utils import para_decimal, para_quantidade, admin_requerido, registrar_auditoria

compras_bp = Blueprint("compras", __name__, url_prefix="/compras")


@compras_bp.route("/")
@admin_requerido
def index():
    fornecedores = Fornecedor.query.order_by(Fornecedor.nome.asc()).all()
    produtos = Produto.query.filter_by(ativo=True).order_by(Produto.nome.asc()).all()
    compras = CompraLote.query.order_by(CompraLote.data_hora.desc()).limit(30).all()
    return render_template(
        "compras.html",
        fornecedores=fornecedores,
        produtos=produtos,
        compras=compras,
    )


@compras_bp.route("/fornecedores/novo", methods=["POST"])
@admin_requerido
def criar_fornecedor():
    nome = request.form.get("nome", "").strip()
    if not nome:
        flash("Nome do fornecedor é obrigatório.", "erro")
        return redirect(url_for("compras.index"))

    f = Fornecedor(
        nome=nome[:120],
        documento=request.form.get("documento", "").strip()[:40],
        telefone=request.form.get("telefone", "").strip()[:40],
        contato=request.form.get("contato", "").strip()[:100],
        ativo=True,
    )
    db.session.add(f)
    db.session.commit()
    flash(f"Fornecedor '{f.nome}' cadastrado.", "sucesso")
    return redirect(url_for("compras.index"))


@compras_bp.route("/registrar", methods=["POST"])
@admin_requerido
def registrar_lote():
    dados = request.get_json(silent=True) or {}
    fornecedor_id = dados.get("fornecedor_id")
    numero_nota = (dados.get("numero_nota") or "").strip()[:60]
    observacao = (dados.get("observacao") or "").strip()[:255]
    atualizar_custo = bool(dados.get("atualizar_custo", True))
    itens = dados.get("itens") or []

    if not itens:
        return jsonify({"erro": "Adicione ao menos um item na nota de entrada."}), 400

    fornecedor = Fornecedor.query.get(fornecedor_id) if fornecedor_id else None
    compra = CompraLote(
        fornecedor_id=fornecedor.id if fornecedor else None,
        numero_nota=numero_nota,
        observacao=observacao,
        total=Decimal("0.00"),
    )
    db.session.add(compra)
    db.session.flush()

    total = Decimal("0.00")
    for item in itens:
        produto = Produto.query.get(item.get("produto_id"))
        if not produto:
            db.session.rollback()
            return jsonify({"erro": "Produto inválido na lista."}), 400
        qtd = para_quantidade(item.get("quantidade"))
        custo = para_decimal(item.get("custo_unitario"))
        if qtd <= 0 or custo < 0:
            db.session.rollback()
            return jsonify({"erro": f"Quantidade e custo inválidos para '{produto.nome}'."}), 400

        sub = para_decimal(custo * qtd)
        total += sub
        saldo_ant = para_quantidade(produto.estoque)
        produto.estoque = saldo_ant + qtd
        if atualizar_custo and custo > 0:
            produto.preco_custo = custo

        db.session.add(
            ItemCompra(
                compra_id=compra.id,
                produto_id=produto.id,
                nome_produto=produto.nome,
                quantidade=qtd,
                custo_unitario=custo,
                subtotal=sub,
            )
        )
        db.session.add(
            MovimentacaoEstoque(
                produto_id=produto.id,
                tipo="entrada",
                quantidade=qtd,
                saldo_anterior=saldo_ant,
                saldo_novo=produto.estoque,
                observacao=f"Compra lote {numero_nota or '#' + str(compra.id)}",
            )
        )

    compra.total = para_decimal(total)
    registrar_auditoria("Compra em lote", f"Nota {numero_nota or compra.id} - Total R$ {compra.total:.2f}")
    db.session.commit()
    return jsonify({"sucesso": True, "compra_id": compra.id, "total": float(compra.total)})
