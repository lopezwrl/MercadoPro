from flask import Blueprint, render_template, request

from models.auditoria import AuditoriaLog
from utils import admin_requerido

auditoria_bp = Blueprint("auditoria", __name__, url_prefix="/auditoria")


@auditoria_bp.route("/")
@admin_requerido
def listar():
    termo = request.args.get("q", "").strip()
    query = AuditoriaLog.query
    if termo:
        like = f"%{termo}%"
        query = query.filter(
            (AuditoriaLog.acao.ilike(like))
            | (AuditoriaLog.detalhes.ilike(like))
            | (AuditoriaLog.usuario_nome.ilike(like))
        )
    logs = query.order_by(AuditoriaLog.data_hora.desc()).limit(250).all()
    return render_template("auditoria.html", logs=logs, termo=termo)
