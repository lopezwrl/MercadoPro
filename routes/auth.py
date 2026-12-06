from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from models import db
from models.usuario import Usuario
from utils import admin_requerido, obter_usuario_atual, registrar_auditoria

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identificador = request.form.get("login", "").strip().lower()
        pin = request.form.get("pin", "").strip()

        usuario = Usuario.query.filter_by(login=identificador, ativo=True).first()
        if not usuario or not usuario.verificar_pin(pin):
            flash("Usuário ou PIN inválido.", "erro")
            return render_template(
                "login.html",
                usuarios=Usuario.query.filter_by(ativo=True).order_by(Usuario.perfil.asc(), Usuario.nome.asc()).all(),
                mostrar_dica_padrao=_admin_com_pin_padrao(),
            )

        session["usuario_id"] = usuario.id
        flash(f"Bem-vindo, {usuario.nome}.", "sucesso")
        return redirect(url_for("dashboard.index"))

    return render_template(
        "login.html",
        usuarios=Usuario.query.filter_by(ativo=True).order_by(Usuario.perfil.asc(), Usuario.nome.asc()).all(),
        mostrar_dica_padrao=_admin_com_pin_padrao(),
    )


def _admin_com_pin_padrao():
    admin = Usuario.query.filter_by(login="admin").first()
    return bool(admin and admin.verificar_pin("1234"))


@auth_bp.route("/logout")
def logout():
    session.pop("usuario_id", None)
    flash("Sessão encerrada.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/usuarios")
@admin_requerido
def listar_usuarios():
    usuarios = Usuario.query.order_by(Usuario.perfil.asc(), Usuario.nome.asc()).all()
    return render_template("usuarios.html", usuarios=usuarios)


@auth_bp.route("/usuarios/novo", methods=["POST"])
@admin_requerido
def criar_usuario():
    nome = request.form.get("nome", "").strip()
    login_str = request.form.get("login", "").strip().lower()
    pin = request.form.get("pin", "").strip()
    perfil = request.form.get("perfil", Usuario.PERFIL_OPERADOR)

    if not nome or not login_str or len(pin) < 4:
        flash("Preencha nome, login e um PIN com ao menos 4 caracteres.", "erro")
        return redirect(url_for("auth.listar_usuarios"))

    if perfil not in Usuario.PERFIS:
        perfil = Usuario.PERFIL_OPERADOR

    if Usuario.query.filter_by(login=login_str).first():
        flash(f"Já existe um usuário com o login '{login_str}'.", "erro")
        return redirect(url_for("auth.listar_usuarios"))

    u = Usuario(nome=nome, login=login_str, perfil=perfil, ativo=True)
    u.definir_pin(pin)
    db.session.add(u)
    registrar_auditoria("Criação de usuário", f"{u.login} ({u.perfil})")
    db.session.commit()
    flash(f"Usuário '{u.nome}' criado.", "sucesso")
    return redirect(url_for("auth.listar_usuarios"))


@auth_bp.route("/usuarios/<int:usuario_id>/alterar-pin", methods=["POST"])
@admin_requerido
def alterar_pin(usuario_id):
    u = Usuario.query.get_or_404(usuario_id)
    novo_pin = request.form.get("pin", "").strip()
    if len(novo_pin) < 4:
        flash("O PIN deve ter ao menos 4 caracteres.", "erro")
        return redirect(url_for("auth.listar_usuarios"))
    u.definir_pin(novo_pin)
    registrar_auditoria("Alteração de PIN", f"Usuário {u.login}")
    db.session.commit()
    flash(f"PIN de '{u.nome}' atualizado.", "sucesso")
    return redirect(url_for("auth.listar_usuarios"))


@auth_bp.route("/usuarios/<int:usuario_id>/alternar", methods=["POST"])
@admin_requerido
def alternar_usuario(usuario_id):
    u = Usuario.query.get_or_404(usuario_id)
    atual = obter_usuario_atual()
    if atual and atual.id == u.id:
        flash("Não é possível desativar o próprio usuário em uso.", "erro")
        return redirect(url_for("auth.listar_usuarios"))
    u.ativo = not u.ativo
    db.session.commit()
    flash(f"Usuário '{u.nome}' {'ativado' if u.ativo else 'desativado'}.", "sucesso")
    return redirect(url_for("auth.listar_usuarios"))
