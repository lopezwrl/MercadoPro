from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

from . import db


class Usuario(db.Model):
    """Operador de caixa ou administrador da loja."""

    __tablename__ = "usuarios"

    PERFIL_ADMIN = "admin"
    PERFIL_OPERADOR = "operador"
    PERFIS = (PERFIL_ADMIN, PERFIL_OPERADOR)

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    login = db.Column(db.String(40), unique=True, nullable=False, index=True)
    pin_hash = db.Column(db.String(255), nullable=False)
    perfil = db.Column(db.String(20), nullable=False, default=PERFIL_OPERADOR)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    def definir_pin(self, pin_texto):
        self.pin_hash = generate_password_hash(str(pin_texto).strip())

    def verificar_pin(self, pin_texto):
        return check_password_hash(self.pin_hash, str(pin_texto).strip())

    @property
    def eh_admin(self):
        return self.perfil == self.PERFIL_ADMIN

    @classmethod
    def garantir_padrao(cls):
        """Garante ao menos um usuário administrador inicial (login: admin, PIN: 1234)."""
        if cls.query.count() > 0:
            return
        admin = cls(nome="Administrador", login="admin", perfil=cls.PERFIL_ADMIN, ativo=True)
        admin.definir_pin("1234")
        operador = cls(nome="Caixa 01", login="caixa", perfil=cls.PERFIL_OPERADOR, ativo=True)
        operador.definir_pin("0000")
        db.session.add(admin)
        db.session.add(operador)
        db.session.commit()
