import json
import os
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, current_app

from models import db
from models.configuracao import (
    ConfiguracaoLoja,
    SEGMENTOS_PRESETS,
    PALETAS,
    FORMAS_PAGAMENTO_PADRAO,
)
from models.produto import Produto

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
def index():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    total_produtos = Produto.query.count()
    return render_template(
        "admin.html",
        cfg=cfg,
        segmentos=SEGMENTOS_PRESETS,
        paletas=PALETAS,
        total_produtos=total_produtos,
    )


@admin_bp.route("/salvar", methods=["POST"])
def salvar():
    cfg = ConfiguracaoLoja.obter_ou_criar()

    nome = request.form.get("nome_loja", "").strip()
    if nome:
        cfg.nome_loja = nome[:120]

    cfg.slogan = request.form.get("slogan", "").strip()[:160] or "Operação de vendas e estoque"
    icone = request.form.get("emoji_logo", "").strip()[:16]
    if icone in ("cart", "pet", "obra", "store"):
        cfg.emoji_logo = icone

    segmento = request.form.get("segmento", cfg.segmento)
    if segmento in SEGMENTOS_PRESETS:
        cfg.segmento = segmento

    paleta = request.form.get("tema_paleta", cfg.tema_paleta)
    if paleta in PALETAS or paleta == "custom":
        cfg.tema_paleta = paleta

    cor = request.form.get("cor_primaria", "").strip()
    if cor.startswith("#") and len(cor) in (4, 7):
        cfg.cor_primaria = cor

    tema_escuro = request.form.get("tema_escuro", "auto")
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
        # Mantém dinheiro sempre ativo se nenhuma opção for marcada para evitar PDV travado.
        copia["ativo"] = (f["id"] in formas_ativas) if formas_ativas else (f["id"] == "dinheiro")
        novas_formas.append(copia)
    cfg.formas_pagamento_json = json.dumps(novas_formas, ensure_ascii=False)

    try:
        est_min = max(0, int(request.form.get("estoque_minimo_padrao", 5)))
    except ValueError:
        est_min = 5
    cfg.estoque_minimo_padrao = est_min
    cfg.permitir_venda_sem_estoque = request.form.get("permitir_venda_sem_estoque") == "on"

    cfg.documento = request.form.get("documento", "").strip()[:40]
    cfg.telefone = request.form.get("telefone", "").strip()[:40]
    cfg.endereco = request.form.get("endereco", "").strip()[:200]
    cfg.mensagem_cupom = (
        request.form.get("mensagem_cupom", "").strip()[:200]
        or "Obrigado pela preferência! Volte sempre."
    )

    db.session.commit()
    flash("Configurações da loja atualizadas com sucesso!", "sucesso")
    return redirect(url_for("admin.index"))


@admin_bp.route("/aplicar-segmento", methods=["POST"])
def aplicar_segmento():
    segmento = request.form.get("segmento", "mercadinho")
    if segmento not in SEGMENTOS_PRESETS:
        flash("Segmento inválido.", "erro")
        return redirect(url_for("admin.index"))

    preset = SEGMENTOS_PRESETS[segmento]
    cfg = ConfiguracaoLoja.obter_ou_criar()
    cfg.segmento = segmento
    cfg.emoji_logo = preset["icone"]
    cfg.slogan = preset["slogan"]
    cfg.tema_paleta = preset["paleta"]
    cfg.cor_primaria = PALETAS[preset["paleta"]]["primaria"]
    cfg.categorias_json = json.dumps(preset["categorias"], ensure_ascii=False)
    cfg.unidades_json = json.dumps(preset["unidades"], ensure_ascii=False)

    db.session.commit()
    flash(f"Perfil '{preset['label']}' aplicado! Cores, categorias e unidades atualizadas.", "sucesso")
    return redirect(url_for("admin.index"))


@admin_bp.route("/popular-exemplos", methods=["POST"])
def popular_exemplos():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    preset = SEGMENTOS_PRESETS.get(cfg.segmento, SEGMENTOS_PRESETS["mercadinho"])
    criados = 0

    for codigo, nome, categoria, custo, venda, estoque, minimo, unidade in preset["exemplos"]:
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

    db.session.commit()
    if criados:
        flash(f"{criados} produtos de exemplo ({preset['label']}) adicionados ao catálogo!", "sucesso")
    else:
        flash("Os produtos de exemplo deste segmento já estão cadastrados.", "info")
    return redirect(url_for("admin.index"))


@admin_bp.route("/alternar-preferencia", methods=["POST"])
def alternar_preferencia():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    dados = request.get_json(silent=True) or {}

    if "tema_escuro" in dados and dados["tema_escuro"] in ("auto", "claro", "escuro"):
        cfg.tema_escuro = dados["tema_escuro"]
    if "modo_acessivel" in dados:
        cfg.modo_acessivel = bool(dados["modo_acessivel"])

    db.session.commit()
    return jsonify(
        {
            "ok": True,
            "tema_escuro": cfg.tema_escuro,
            "modo_acessivel": cfg.modo_acessivel,
        }
    )


@admin_bp.route("/backup-banco")
def backup_banco():
    caminho = os.path.join(os.path.abspath(os.path.dirname(os.path.dirname(__file__))), "database.db")
    if not os.path.exists(caminho):
        flash("Arquivo de banco de dados ainda não foi gerado.", "erro")
        return redirect(url_for("admin.index"))
    return send_file(caminho, as_attachment=True, download_name="backup-loja.db")
