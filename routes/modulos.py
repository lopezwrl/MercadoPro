import json
from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db
from models.aba_custom import AbaPersonalizada, RegistroAba
from utils import para_decimal, admin_requerido

modulos_bp = Blueprint("modulos", __name__, url_prefix="/modulo")


@modulos_bp.route("/<slug>")
def exibir(slug):
    aba = AbaPersonalizada.query.filter_by(slug=slug, ativo=True).first_or_404()
    termo = request.args.get("q", "").strip()
    registros = []
    if aba.layout == "tabela":
        query = RegistroAba.query.filter_by(aba_id=aba.id)
        if termo:
            like = f"%{termo}%"
            query = query.filter(
                (RegistroAba.titulo.ilike(like)) | (RegistroAba.detalhe.ilike(like))
            )
        registros = query.order_by(RegistroAba.criado_em.desc()).limit(200).all()

    return render_template("modulo_custom.html", aba=aba, registros=registros, termo=termo)


@modulos_bp.route("/<slug>/registro/novo", methods=["POST"])
def novo_registro(slug):
    aba = AbaPersonalizada.query.filter_by(slug=slug, ativo=True).first_or_404()
    titulo = request.form.get("titulo", "").strip()
    if not titulo:
        flash("Informe um título para o registro.", "erro")
        return redirect(url_for("modulos.exibir", slug=slug))

    reg = RegistroAba(
        aba_id=aba.id,
        titulo=titulo[:160],
        detalhe=request.form.get("detalhe", "").strip()[:255],
        valor=para_decimal(request.form.get("valor")),
        status=request.form.get("status", "Ativo").strip()[:40] or "Ativo",
    )
    db.session.add(reg)
    db.session.commit()
    flash("Registro adicionado.", "sucesso")
    return redirect(url_for("modulos.exibir", slug=slug))


@modulos_bp.route("/<slug>/registro/<int:reg_id>/excluir", methods=["POST"])
def excluir_registro(slug, reg_id):
    aba = AbaPersonalizada.query.filter_by(slug=slug, ativo=True).first_or_404()
    reg = RegistroAba.query.filter_by(id=reg_id, aba_id=aba.id).first_or_404()
    db.session.delete(reg)
    db.session.commit()
    flash("Registro removido.", "sucesso")
    return redirect(url_for("modulos.exibir", slug=slug))


@modulos_bp.route("/<slug>/conteudo", methods=["POST"])
@admin_requerido
def atualizar_conteudo(slug):
    aba = AbaPersonalizada.query.filter_by(slug=slug, ativo=True).first_or_404()
    if aba.layout == "avisos":
        texto = request.form.get("texto", "").strip()
        aba.conteudo_json = json.dumps({"texto": texto}, ensure_ascii=False)
    elif aba.layout == "atalhos":
        linhas = []
        for raw in (request.form.get("atalhos_texto", "") or "").splitlines():
            partes = [p.strip() for p in raw.split("|")]
            if len(partes) >= 2 and partes[0] and partes[1]:
                linhas.append({"label": partes[0], "url": partes[1]})
        aba.conteudo_json = json.dumps({"atalhos": linhas}, ensure_ascii=False)
    db.session.commit()
    flash("Conteúdo da aba atualizado.", "sucesso")
    return redirect(url_for("modulos.exibir", slug=slug))
