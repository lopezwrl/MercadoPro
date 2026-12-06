from datetime import datetime

from . import db


class AuditoriaLog(db.Model):
    """Registro de ações sensíveis realizadas pelos usuários no sistema."""

    __tablename__ = "auditoria_logs"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, nullable=True)
    usuario_nome = db.Column(db.String(100), nullable=False, default="Sistema")
    acao = db.Column(db.String(80), nullable=False, index=True)
    detalhes = db.Column(db.String(300), nullable=True)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow, index=True)
