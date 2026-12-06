import json
import os
import re
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file

from models import db
from models.aba_custom import AbaPersonalizada
from models.auditoria import AuditoriaLog
from models.configuracao import (
    ConfiguracaoLoja,
    CORES_SUGERIDAS,
    EXEMPLOS_DIVERSOS,
    FORMAS_PAGAMENTO_PADRAO,
    ROTULOS_PADRAO,
)
from models.produto import Produto
from models.usuario import Usuario
from utils import para_decimal, admin_requerido, registrar_auditoria, obter_usuario_atual

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
EXTENSOES_LOGO = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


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


def _slug_seguro(texto):
    s = re.sub(r"[^a-z0-9]+", "-", (texto or "").lower()).strip("-")
    return s[:50] or "aba"


@admin_bp.route("/configuracoes")
def configuracoes_entrada():
    atual = obter_usuario_atual()
    if atual and atual.eh_admin:
        return redirect(url_for("admin.index"))
    return render_template("minha_conta.html")


@admin_bp.route("/alterar-meu-pin", methods=["POST"])
def alterar_meu_pin():
    atual = obter_usuario_atual()
    if not atual:
        return redirect(url_for("auth.login"))
    pin_atual = request.form.get("pin_atual", "").strip()
    pin_novo = request.form.get("pin_novo", "").strip()
    if not atual.verificar_pin(pin_atual):
        flash("PIN atual incorreto.", "erro")
        return redirect(url_for("admin.configuracoes_entrada"))
    if len(pin_novo) < 4:
        flash("O novo PIN deve ter ao menos 4 caracteres.", "erro")
        return redirect(url_for("admin.configuracoes_entrada"))
    atual.definir_pin(pin_novo)
    registrar_auditoria("Alteração do próprio PIN", f"Usuário {atual.login}")
    db.session.commit()
    flash("Seu PIN foi atualizado.", "sucesso")
    return redirect(url_for("admin.configuracoes_entrada"))


@admin_bp.route("/")
@admin_requerido
def index():
    cfg = ConfiguracaoLoja.obter_ou_criar()
    total_produtos = Produto.query.count()
    abas_existentes = AbaPersonalizada.query.order_by(AbaPersonalizada.ordem.asc(), AbaPersonalizada.id.asc()).all()
    usuarios = Usuario.query.order_by(Usuario.perfil.asc(), Usuario.nome.asc()).all()
    logs_recentes = AuditoriaLog.query.order_by(AuditoriaLog.data_hora.desc()).limit(40).all()
    return render_template(
        "admin.html",
        cfg=cfg,
        cores_sugeridas=CORES_SUGERIDAS,
        rotulos_padrao=ROTULOS_PADRAO,
        abas_existentes=abas_existentes,
        usuarios=usuarios,
        logs_recentes=logs_recentes,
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

    cfg.slogan = request.form.get("slogan", "").strip()[:160] or "Sistema comercial"
    icone = request.form.get("emoji_logo", "").strip()[:16]
    if icone in ("cart", "bag", "tag", "store"):
        cfg.emoji_logo = icone

    if request.form.get("remover_logo") == "on":
        cfg.logo_url = ""
    else:
        arquivo = request.files.get("logo_arquivo")
        if arquivo and arquivo.filename:
            _, ext = os.path.splitext(arquivo.filename.lower())
            if ext in EXTENSOES_LOGO:
                os.makedirs(UPLOAD_DIR, exist_ok=True)
                nome_arq = f"logo_loja{ext}"
                arquivo.save(os.path.join(UPLOAD_DIR, nome_arq))
                cfg.logo_url = f"/static/uploads/{nome_arq}"
            else:
                flash("Formato de logo não suportado. Use PNG, JPG, WEBP ou SVG.", "erro")

    cor = request.form.get("cor_primaria", "").strip()
    if cor.startswith("#") and len(cor) in (4, 7):
        cfg.cor_primaria = cor
        cfg.tema_paleta = "custom"

    tema_escuro = request.form.get("tema_escuro", "claro")
    if tema_escuro in ("auto", "claro", "escuro"):
        cfg.tema_escuro = tema_escuro

    cfg.modo_acessivel = request.form.get("modo_acessivel") == "on"

    novos_rotulos = {}
    for chave in ROTULOS_PADRAO:
        val = request.form.get(f"rotulo_{chave}", "").strip()
        if val:
            novos_rotulos[chave] = val[:40]
    if novos_rotulos:
        cfg.rotulos_json = json.dumps(novos_rotulos, ensure_ascii=False)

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
    flash("Configurações salvas.", "sucesso")
    return redirect(url_for("admin.index"))


@admin_bp.route("/abas/nova", methods=["POST"])
@admin_requerido
def criar_aba():
    titulo = request.form.get("titulo", "").strip()
    layout = request.form.get("layout", "tabela").strip()
    icone = request.form.get("icone", "file").strip()
    descricao = request.form.get("descricao", "").strip()[:200]

    if not titulo:
        flash("Informe o título da nova aba.", "erro")
        return redirect(url_for("admin.index"))
    if layout not in AbaPersonalizada.LAYOUTS:
        layout = "tabela"

    base_slug = _slug_seguro(titulo)
    slug = base_slug
    n = 2
    while AbaPersonalizada.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{n}"
        n += 1

    conteudo = {}
    if layout == "atalhos":
        conteudo = {"atalhos": [{"label": "Abrir PDV", "url": "/pdv"}]}
    elif layout == "avisos":
        conteudo = {"texto": "Escreva aqui os procedimentos ou avisos desta aba."}

    aba = AbaPersonalizada(
        titulo=titulo[:60],
        slug=slug,
        icone=icone[:24] or "file",
        layout=layout,
        descricao=descricao,
        conteudo_json=json.dumps(conteudo, ensure_ascii=False),
        ativo=True,
    )
    db.session.add(aba)
    registrar_auditoria("Nova aba criada", f"{aba.titulo} ({aba.layout})")
    db.session.commit()
    flash(f"Aba '{aba.titulo}' criada no menu.", "sucesso")
    return redirect(url_for("admin.index"))


@admin_bp.route("/abas/<int:aba_id>/excluir", methods=["POST"])
@admin_requerido
def excluir_aba(aba_id):
    aba = AbaPersonalizada.query.get_or_404(aba_id)
    registrar_auditoria("Remoção de aba", aba.titulo)
    db.session.delete(aba)
    db.session.commit()
    flash(f"Aba '{aba.titulo}' removida.", "sucesso")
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
    caminho = os.path.join(BASE_DIR, "database.db")
    if not os.path.exists(caminho):
        flash("Arquivo de banco de dados ainda não foi gerado.", "erro")
        return redirect(url_for("admin.index"))
    return send_file(caminho, as_attachment=True, download_name="backup-loja.db")
