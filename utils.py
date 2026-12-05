"""
Funções utilitárias usadas por mais de um módulo de rotas.

Mantidas em um único lugar para evitar duplicação e facilitar testes futuros.
"""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from functools import wraps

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
        return Usuario.query.filter_by(perfil=Usuario.PERFIL_ADMIN, ativo=True).first()
    return None


def admin_requerido(fn):
    """Restringe a rota a usuários com perfil administrador."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        usuario = obter_usuario_atual()
        if not usuario or not usuario.eh_admin:
            if request.is_json or request.path.startswith("/pdv/"):
                return jsonify({"erro": "Acesso restrito ao administrador."}), 403
            flash("Acesso restrito ao perfil Administrador.", "erro")
            return redirect(url_for("dashboard.index"))
        return fn(*args, **kwargs)

    return wrapper
