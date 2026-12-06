import json
import os
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file

from models import db
from models.configuracao import (
    ConfiguracaoLoja,
    CORES_SUGERIDAS,
    EXEMPLOS_DIVERSOS,
    FORMAS_PAGAMENTO_PADRAO,
)
from models.produto import Produto
from utils import para_decimal, admin_requerido, registrar_auditoria, obter_usuario_atual

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _limpar_lista(texto, maiusculo=False):
    itens = []
    vistos = set()
    for parte in (texto or "").split(","):
        item = parte.strip()
        if maiusculo:
            item = item.upper()
        if item and item.lower() not in vistos:
            vistos.add(item.lower())
            itens.append(item)
    return itens


@admin_bp.route("/")
@admin_requerido
def index():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    total_produtos = Produto.query.count()
    return render_template(
        "admin.html",
        cfg=cfg,
        cores_sugeridas=CORES_SUGERIDAS,
        total_produtos=total_produtos,
        db_dialect=db.engine.dialect.name,
    )


@admin_bp.route("/salvar", methods=["POST"])
@admin_requerido
def salvar():
    cfg = ConfiguracaoLoja.obter_ou_criar()

    nome = request.form.get("nome_loja", "").strip()
    if nome:
        cfg.nome_loja = nome[:120]

    cfg.slogan = request.form.get("slogan", "").strip()[:160] or "Gestão comercial e ponto de venda"
    icone = request.form.get("emoji_logo", "").strip()[:16]
    if icone in ("cart", "bag", "tag", "store"):
        cfg.emoji_logo = icone

    cor = request.form.get("cor_primaria", "").strip()
    if cor.startswith("#") and len(cor) in (4, 7):
        cfg.cor_primaria = cor
        cfg.tema_paleta = "custom"

    tema_escuro = request.form.get("tema_escuro", "claro")
    if tema_escuro in ("auto", "claro", "escuro"):
        cfg.tema_escuro = tema_escuro

    cfg.modo_acessivel = request.form.get("modo_acessivel") == "on"

    categorias = _limpar_lista(request.form.get("categorias", ""))
    if categorias:
        cfg.categorias_json = json.dumps(categorias, ensure_ascii=False)

    unidades = _limpar_lista(request.form.get("unidades", ""), maiusculo=True)
    if unidades:
        cfg.unidades_json = json.dumps(unidades, ensure_ascii=False)

    formas_ativas = set(request.form.getlist("formas_pagamento"))
    novas_formas = []
    for f in FORMAS_PAGAMENTO_PADRAO:
        copia = dict(f)
        copia["ativo"] = (f["id"] in formas_ativas) if formas_ativas else (f["id"] == "dinheiro")
        novas_formas.append(copia)
    cfg.formas_pagamento_json = json.dumps(novas_formas, ensure_ascii=False)

    try:
        est_min = max(0, int(request.form.get("estoque_minimo_padrao", 5)))
    except ValueError:
        est_min = 5
    atual = obter_usuario_atual()
    cfg.estoque_minimo_padrao = est_min
    cfg.permitir_venda_sem_estoque = request.form.get("permitir_venda_sem_estoque") == "on"
    cfg.bipagem_automatica = request.form.get("bipagem_automatica") == "on"
    if atual and atual.eh_ti:
        cfg.exigir_login = request.form.get("exigir_login") == "on"
        cod_loja = request.form.get("codigo_loja", "").strip().upper()[:32]
        if cod_loja:
            cfg.codigo_loja = cod_loja
    cfg.taxa_debito = max(Decimal("0.00"), para_decimal(request.form.get("taxa_debito")))
    cfg.taxa_credito = max(Decimal("0.00"), para_decimal(request.form.get("taxa_credito")))

    cfg.documento = request.form.get("documento", "").strip()[:40]
    cfg.telefone = request.form.get("telefone", "").strip()[:40]
    cfg.endereco = request.form.get("endereco", "").strip()[:200]
    cfg.mensagem_cupom = (
        request.form.get("mensagem_cupom", "").strip()[:200]
        or "Obrigado pela preferência. Volte sempre."
    )

    registrar_auditoria("Alteração de configurações", f"Loja: {cfg.nome_loja} · Cor: {cfg.cor_primaria}")
    db.session.commit()
    flash("Configurações da loja salvas.", "sucesso")
    return redirect(url_for("admin.index"))


@admin_bp.route("/popular-exemplos", methods=["POST"])
@admin_requerido
def popular_exemplos():
    criados = 0
    for codigo, nome, categoria, custo, venda, estoque, minimo, unidade in EXEMPLOS_DIVERSOS:
        if Produto.query.filter_by(codigo=codigo).first():
            continue
        produto = Produto(
            codigo=codigo,
            nome=nome,
            categoria=categoria,
            preco_custo=Decimal(custo),
            preco_venda=Decimal(venda),
            estoque=estoque,
            estoque_minimo=minimo,
            unidade=unidade,
            ativo=True,
        )
        db.session.add(produto)
        criados += 1

    registrar_auditoria("Alteração de configurações", f"Loja: {cfg.nome_loja} · Cor: {cfg.cor_primaria}")
    db.session.commit()
    if criados:
        flash(f"{criados} produtos de exemplo adicionados ao catálogo.", "sucesso")
    else:
        flash("Os produtos de exemplo já estão cadastrados.", "info")
    return redirect(url_for("admin.index"))


@admin_bp.route("/alternar-preferencia", methods=["POST"])
@admin_requerido
def alternar_preferencia():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    dados = request.get_json(silent=True) or {}

    if "tema_escuro" in dados and dados["tema_escuro"] in ("auto", "claro", "escuro"):
        cfg.tema_escuro = dados["tema_escuro"]
    if "modo_acessivel" in dados:
        cfg.modo_acessivel = bool(dados["modo_acessivel"])
    if "cor_primaria" in dados:
        cor = str(dados["cor_primaria"]).strip()
        if cor.startswith("#") and len(cor) in (4, 7):
            cfg.cor_primaria = cor
            cfg.tema_paleta = "custom"

    registrar_auditoria("Alteração de configurações", f"Loja: {cfg.nome_loja} · Cor: {cfg.cor_primaria}")
    db.session.commit()
    return jsonify(
        {
            "ok": True,
            "tema_escuro": cfg.tema_escuro,
            "modo_acessivel": cfg.modo_acessivel,
            "cor_primaria": cfg.cor_ativa,
            "cor_contraste": cfg.cor_contraste,
        }
    )


@admin_bp.route("/backup-banco")
@admin_requerido
def backup_banco():
    caminho = os.path.join(os.path.abspath(os.path.dirname(os.path.dirname(__file__))), "database.db")
    if not os.path.exists(caminho):
        flash("Arquivo de banco de dados ainda não foi gerado.", "erro")
        return redirect(url_for("admin.index"))
    return send_file(caminho, as_attachment=True, download_name="backup-loja.db")
