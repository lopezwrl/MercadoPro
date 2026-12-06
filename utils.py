"""
Funções utilitárias usadas por mais de um módulo de rotas.

Mantidas em um único lugar para evitar duplicação e facilitar testes futuros.
"""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from functools import wraps
import hmac
import secrets

from flask import session, redirect, url_for, flash, request, jsonify

from models import db
from models.caixa import Caixa
from models.venda import Venda


def para_decimal(valor, padrao="0.00"):
    """Converte qualquer entrada (str, int, float, None) em Decimal seguro,
    arredondado para 2 casas decimais. Nunca lança exceção: em caso de valor
    inválido, retorna o padrão informado.
    """
    if valor is None or valor == "":
        valor = padrao
    try:
        if isinstance(valor, str):
            valor = valor.strip()
            # Aceita tanto "1234.56" quanto o formato brasileiro "1.234,56".
            if "," in valor:
                valor = valor.replace(".", "").replace(",", ".")
        d = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        d = Decimal(padrao)
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def para_quantidade(valor, padrao="0.000"):
    """Converte entrada numérica em Decimal seguro com até 3 casas decimais."""
    if valor is None or valor == "":
        valor = padrao
    try:
        if isinstance(valor, str):
            valor = valor.strip()
            if "," in valor:
                valor = valor.replace(".", "").replace(",", ".")
        d = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        d = Decimal(padrao)
    return d.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def gerar_numero_orcamento():
    """Gera um número sequencial legível para orçamento, ex.: ORC-20261205-0001."""
    from models.orcamento import Orcamento

    hoje = datetime.utcnow().strftime("%Y%m%d")
    prefixo = f"ORC-{hoje}-"
    ultimo = (
        Orcamento.query.filter(Orcamento.numero.like(f"{prefixo}%"))
        .order_by(Orcamento.id.desc())
        .first()
    )
    sequencial = int(ultimo.numero.split("-")[-1]) + 1 if ultimo else 1
    return f"{prefixo}{sequencial:04d}"


def gerar_numero_venda():
    """Gera um número sequencial e legível para a venda, ex.: VD-20260918-0001."""
    hoje = datetime.utcnow().strftime("%Y%m%d")
    prefixo = f"VD-{hoje}-"
    ultima = (
        Venda.query.filter(Venda.numero.like(f"{prefixo}%"))
        .order_by(Venda.id.desc())
        .first()
    )
    if ultima:
        sequencial = int(ultima.numero.split("-")[-1]) + 1
    else:
        sequencial = 1
    return f"{prefixo}{sequencial:04d}"


def obter_caixa_aberto():
    """Retorna o caixa atualmente aberto, ou None se nenhum estiver aberto."""
    return Caixa.query.filter_by(status=Caixa.STATUS_ABERTO).first()


def obter_usuario_atual():
    """Retorna o usuário autenticado na sessão ou None."""
    from models.usuario import Usuario
    from models.configuracao import ConfiguracaoLoja

    uid = session.get("usuario_id")
    if uid:
        usuario = Usuario.query.get(uid)
        if usuario and usuario.ativo:
            return usuario
    cfg = ConfiguracaoLoja.obter_ou_criar()
    if not cfg.exigir_login:
        return Usuario.query.filter(
            Usuario.perfil.in_([Usuario.PERFIL_TI, Usuario.PERFIL_DONO, "admin"]),
            Usuario.ativo.is_(True),
        ).first()
    return None


def obter_csrf_token():
    """Gera ou retorna o token CSRF único armazenado na sessão."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validar_csrf_token(recebido):
    """Compara o token CSRF enviado com o da sessão em tempo constante."""
    esperado = session.get("_csrf_token")
    if not esperado or not recebido:
        return False
    return hmac.compare_digest(str(esperado), str(recebido))


def admin_requerido(fn):
    """Restringe a rota a usuários com perfil TI ou Dono/Admin."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        usuario = obter_usuario_atual()
        if not usuario or not usuario.eh_admin:
            if request.is_json or request.path.startswith("/pdv/"):
                return jsonify({"erro": "Acesso restrito à administração."}), 403
            flash("Acesso restrito à administração.", "erro")
            return redirect(url_for("dashboard.index"))
        return fn(*args, **kwargs)

    return wrapper


def ti_requerido(fn):
    """Restringe a rota exclusivamente ao perfil Admin TI."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        usuario = obter_usuario_atual()
        if not usuario or not usuario.eh_ti:
            if request.is_json:
                return jsonify({"erro": "Acesso exclusivo do perfil TI."}), 403
            flash("Acesso exclusivo do perfil Admin TI.", "erro")
            return redirect(url_for("admin.index"))
        return fn(*args, **kwargs)

    return wrapper


def registrar_auditoria(acao, detalhes=""):
    """Registra um evento de auditoria com o usuário autenticado atual."""
    from models.auditoria import AuditoriaLog

    usuario = obter_usuario_atual()
    db.session.add(
        AuditoriaLog(
            usuario_id=usuario.id if usuario else None,
            usuario_nome=usuario.nome if usuario else "Sistema",
            acao=acao[:80],
            detalhes=(detalhes or "")[:300],
        )
    )
