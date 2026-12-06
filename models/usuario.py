from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

from . import db


class Usuario(db.Model):
    """Usuário do sistema com hierarquia: ti > dono > operador."""

    __tablename__ = "usuarios"

    PERFIL_TI = "ti"
    PERFIL_DONO = "dono"
    PERFIL_OPERADOR = "operador"
    PERFIS = (PERFIL_TI, PERFIL_DONO, PERFIL_OPERADOR)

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
    def eh_ti(self):
        return self.perfil == self.PERFIL_TI

    @property
    def eh_admin(self):
        return self.perfil in (self.PERFIL_TI, self.PERFIL_DONO, "admin")

    @property
    def rotulo_perfil(self):
        return {
            self.PERFIL_TI: "Admin TI",
            self.PERFIL_DONO: "Dono / Admin",
            "admin": "Dono / Admin",
            self.PERFIL_OPERADOR: "Operador de Caixa",
        }.get(self.perfil, self.perfil)

    @classmethod
    def garantir_padrao(cls):
        """Garante os perfis iniciais: TI (ti/9999), Dono (admin/1234) e Caixa (caixa/0000)."""
        alterou = False
        if not cls.query.filter_by(perfil=cls.PERFIL_TI).first():
            ti = cls(nome="Suporte TI", login="ti", perfil=cls.PERFIL_TI, ativo=True)
            ti.definir_pin("9999")
            db.session.add(ti)
            alterou = True

        # Converte eventual perfil legado "admin" para "dono"
        legados = cls.query.filter_by(perfil="admin").all()
        for u in legados:
            u.perfil = cls.PERFIL_DONO
            alterou = True

        if not cls.query.filter_by(perfil=cls.PERFIL_DONO).first():
            dono = cls(nome="Dono da Loja", login="admin", perfil=cls.PERFIL_DONO, ativo=True)
            dono.definir_pin("1234")
            db.session.add(dono)
            alterou = True

        if not cls.query.filter_by(perfil=cls.PERFIL_OPERADOR).first():
            op = cls(nome="Caixa 01", login="caixa", perfil=cls.PERFIL_OPERADOR, ativo=True)
            op.definir_pin("0000")
            db.session.add(op)
            alterou = True

        if alterou:
            db.session.commit()
