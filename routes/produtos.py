import csv
import io

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, Response
from sqlalchemy import or_

from models import db
from models.estoque import MovimentacaoEstoque
from models.produto import Produto
from utils import para_decimal, para_quantidade, admin_requerido, registrar_auditoria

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
@admin_requerido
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
@admin_requerido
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
@admin_requerido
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
    preco_promocional = para_decimal(request.form.get("preco_promocional"))
    qtd_atacado = para_quantidade(request.form.get("qtd_atacado"))
    preco_atacado = para_decimal(request.form.get("preco_atacado"))

    estoque = para_quantidade(request.form.get("estoque"))
    estoque_minimo = para_quantidade(request.form.get("estoque_minimo"))

    if preco_venda < 0 or preco_custo < 0 or preco_atacado < 0 or preco_promocional < 0:
        return "Preços não podem ser negativos."
    if estoque < 0 or estoque_minimo < 0 or qtd_atacado < 0:
        return "Quantidades não podem ser negativas."

    # Garante que o código não colide com outro produto.
    conflito = Produto.query.filter(Produto.codigo == codigo)
    if produto:
        conflito = conflito.filter(Produto.id != produto.id)
    if conflito.first():
        return f"Já existe um produto cadastrado com o código '{codigo}'."

    eh_novo = produto is None
    if eh_novo:
        produto = Produto()
        db.session.add(produto)

    produto.codigo = codigo
    produto.nome = nome
    produto.descricao = descricao
    produto.categoria = categoria
    produto.preco_custo = preco_custo
    produto.preco_venda = preco_venda
    produto.preco_promocional = preco_promocional
    produto.qtd_atacado = qtd_atacado
    produto.preco_atacado = preco_atacado
    produto.estoque = estoque
    produto.estoque_minimo = estoque_minimo
    produto.unidade = unidade
    produto.ativo = True if produto.ativo is None else produto.ativo

    registrar_auditoria(
        "Cadastro de produto" if eh_novo else "Edição de produto",
        f"{codigo} - {nome} (Venda R$ {preco_venda:.2f})",
    )
    db.session.commit()
    return None


@produtos_bp.route("/<int:produto_id>/movimentar", methods=["POST"])
@admin_requerido
def movimentar_estoque(produto_id):
    produto = Produto.query.get_or_404(produto_id)
    tipo = request.form.get("tipo", "entrada").strip()
    observacao = request.form.get("observacao", "").strip()[:255]

    quantidade = para_quantidade(request.form.get("quantidade"))

    if quantidade <= 0 and tipo != "ajuste":
        flash("Informe uma quantidade maior que zero.", "erro")
        return redirect(url_for("produtos.listar"))

    saldo_anterior = para_quantidade(produto.estoque)
    if tipo == "entrada":
        produto.estoque = saldo_anterior + quantidade
    elif tipo == "saida":
        if quantidade > saldo_anterior:
            flash(f"Saída maior que o estoque disponível ({saldo_anterior} {produto.unidade}).", "erro")
            return redirect(url_for("produtos.listar"))
        produto.estoque = saldo_anterior - quantidade
    elif tipo == "ajuste":
        if quantidade < 0:
            flash("Estoque ajustado não pode ser negativo.", "erro")
            return redirect(url_for("produtos.listar"))
        produto.estoque = quantidade
    else:
        flash("Tipo de movimentação inválido.", "erro")
        return redirect(url_for("produtos.listar"))

    db.session.add(
        MovimentacaoEstoque(
            produto_id=produto.id,
            tipo=tipo,
            quantidade=quantidade,
            saldo_anterior=saldo_anterior,
            saldo_novo=produto.estoque,
            observacao=observacao or f"Ajuste manual ({tipo})",
        )
    )
    registrar_auditoria("Ajuste de estoque", f"{produto.nome}: {tipo} {quantidade} ({saldo_anterior} -> {produto.estoque})")
    db.session.commit()
    flash(f"Estoque de '{produto.nome}' atualizado para {produto.estoque} {produto.unidade}.", "sucesso")
    return redirect(url_for("produtos.listar"))


@produtos_bp.route("/etiquetas")
def etiquetas():
    categoria = request.args.get("categoria", "").strip()
    query = Produto.query.filter(Produto.ativo.is_(True))
    if categoria:
        query = query.filter(Produto.categoria == categoria)
    produtos = query.order_by(Produto.nome.asc()).all()
    categorias = [
        c[0] for c in db.session.query(Produto.categoria)
        .filter(Produto.categoria.isnot(None))
        .distinct()
        .order_by(Produto.categoria)
        .all()
    ]
    return render_template(
        "etiquetas.html",
        produtos=produtos,
        categorias=categorias,
        categoria_selecionada=categoria,
    )


@produtos_bp.route("/exportar-csv")
def exportar_csv():
    produtos = Produto.query.order_by(Produto.nome.asc()).all()
    saida = io.StringIO()
    writer = csv.writer(saida, delimiter=";")
    writer.writerow(["Codigo", "Nome", "Categoria", "Unidade", "Preco Custo", "Preco Venda", "Estoque", "Minimo", "Ativo"])
    for p in produtos:
        writer.writerow([
            p.codigo, p.nome, p.categoria or "", p.unidade,
            f"{p.preco_custo:.2f}", f"{p.preco_venda:.2f}",
            p.estoque, p.estoque_minimo, "Sim" if p.ativo else "Nao",
        ])
    return Response(
        saida.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=produtos.csv"},
    )


# ---------------------------------------------------------------------------
# API interna (JSON) — usada pela busca instantânea e grade do PDV.
# ---------------------------------------------------------------------------

@produtos_bp.route("/api/buscar")
def api_buscar():
    termo = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "").strip()

    query = Produto.query.filter(Produto.ativo.is_(True))
    if categoria:
        query = query.filter(Produto.categoria == categoria)
    if termo:
        like = f"%{termo}%"
        query = query.filter(or_(Produto.nome.ilike(like), Produto.codigo.ilike(like)))

    produtos = query.order_by(Produto.nome.asc()).limit(32).all()
    return jsonify([p.to_dict() for p in produtos])
