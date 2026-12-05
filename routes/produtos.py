from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from sqlalchemy import or_

from models import db
from models.produto import Produto
from utils import para_decimal

produtos_bp = Blueprint("produtos", __name__, url_prefix="/produtos")


@produtos_bp.route("/")
def listar():
    termo = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "").strip()
    status = request.args.get("status", "ativos")  # ativos | inativos | todos

    query = Produto.query

    if termo:
        like = f"%{termo}%"
        query = query.filter(or_(Produto.nome.ilike(like), Produto.codigo.ilike(like)))

    if categoria:
        query = query.filter(Produto.categoria == categoria)

    if status == "ativos":
        query = query.filter(Produto.ativo.is_(True))
    elif status == "inativos":
        query = query.filter(Produto.ativo.is_(False))

    produtos = query.order_by(Produto.nome.asc()).all()

    categorias = [
        c[0] for c in db.session.query(Produto.categoria)
        .filter(Produto.categoria.isnot(None))
        .distinct()
        .order_by(Produto.categoria)
        .all()
    ]

    total_estoque_baixo = sum(1 for p in Produto.query.filter_by(ativo=True).all() if p.estoque_baixo)

    return render_template(
        "produtos.html",
        produtos=produtos,
        termo=termo,
        categoria_selecionada=categoria,
        status_selecionado=status,
        categorias=categorias,
        total_estoque_baixo=total_estoque_baixo,
    )


@produtos_bp.route("/novo", methods=["GET", "POST"])
def novo():
    if request.method == "POST":
        erro = _salvar_produto(None)
        if erro:
            flash(erro, "erro")
            return render_template("produto_form.html", produto=None, form=request.form)
        flash("Produto cadastrado com sucesso.", "sucesso")
        return redirect(url_for("produtos.listar"))

    return render_template("produto_form.html", produto=None, form=None)


@produtos_bp.route("/<int:produto_id>/editar", methods=["GET", "POST"])
def editar(produto_id):
    produto = Produto.query.get_or_404(produto_id)

    if request.method == "POST":
        erro = _salvar_produto(produto)
        if erro:
            flash(erro, "erro")
            return render_template("produto_form.html", produto=produto, form=request.form)
        flash("Produto atualizado com sucesso.", "sucesso")
        return redirect(url_for("produtos.listar"))

    return render_template("produto_form.html", produto=produto, form=None)


@produtos_bp.route("/<int:produto_id>/alternar-status", methods=["POST"])
def alternar_status(produto_id):
    produto = Produto.query.get_or_404(produto_id)
    produto.ativo = not produto.ativo
    db.session.commit()
    estado = "ativado" if produto.ativo else "desativado"
    flash(f"Produto '{produto.nome}' {estado}.", "sucesso")
    return redirect(url_for("produtos.listar"))


def _salvar_produto(produto):
    """Valida e grava os dados do formulário. Retorna uma mensagem de erro
    (string) em caso de falha, ou None em caso de sucesso.
    """
    codigo = request.form.get("codigo", "").strip()
    nome = request.form.get("nome", "").strip()
    descricao = request.form.get("descricao", "").strip()
    categoria = request.form.get("categoria", "").strip() or None
    unidade = request.form.get("unidade", "UN").strip().upper() or "UN"

    if not codigo or not nome:
        return "Código e nome são obrigatórios."

    preco_custo = para_decimal(request.form.get("preco_custo"))
    preco_venda = para_decimal(request.form.get("preco_venda"))

    try:
        estoque = int(request.form.get("estoque") or 0)
        estoque_minimo = int(request.form.get("estoque_minimo") or 0)
    except ValueError:
        return "Estoque e estoque mínimo devem ser números inteiros."

    if preco_venda < 0 or preco_custo < 0:
        return "Preços não podem ser negativos."
    if estoque < 0 or estoque_minimo < 0:
        return "Estoque não pode ser negativo."

    # Garante que o código não colide com outro produto.
    conflito = Produto.query.filter(Produto.codigo == codigo)
    if produto:
        conflito = conflito.filter(Produto.id != produto.id)
    if conflito.first():
        return f"Já existe um produto cadastrado com o código '{codigo}'."

    if produto is None:
        produto = Produto()
        db.session.add(produto)

    produto.codigo = codigo
    produto.nome = nome
    produto.descricao = descricao
    produto.categoria = categoria
    produto.preco_custo = preco_custo
    produto.preco_venda = preco_venda
    produto.estoque = estoque
    produto.estoque_minimo = estoque_minimo
    produto.unidade = unidade
    produto.ativo = True if produto.ativo is None else produto.ativo

    db.session.commit()
    return None


# ---------------------------------------------------------------------------
# API interna (JSON) — usada pela busca instantânea do PDV.
# ---------------------------------------------------------------------------

@produtos_bp.route("/api/buscar")
def api_buscar():
    termo = request.args.get("q", "").strip()
    if len(termo) < 1:
        return jsonify([])

    like = f"%{termo}%"
    produtos = (
        Produto.query.filter(Produto.ativo.is_(True))
        .filter(or_(Produto.nome.ilike(like), Produto.codigo.ilike(like)))
        .order_by(Produto.nome.asc())
        .limit(20)
        .all()
    )
    return jsonify([p.to_dict() for p in produtos])
