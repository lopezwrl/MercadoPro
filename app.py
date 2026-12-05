import os
from decimal import Decimal

from flask import Flask

from config import config_by_name
from models import db


def formatar_moeda(valor):
    """Filtro Jinja para exibir valores monetários no padrão brasileiro:
    R$ 1.234,56
    """
    if valor is None:
        valor = Decimal("0.00")
    valor = Decimal(valor)
    negativo = valor < 0
    valor = abs(valor)
    inteiro, centavos = f"{valor:.2f}".split(".")
    # Insere separador de milhar.
    inteiro_formatado = f"{int(inteiro):,}".replace(",", ".")
    texto = f"R$ {inteiro_formatado},{centavos}"
    return f"-{texto}" if negativo else texto


def create_app(env=None):
    env = env or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(env, config_by_name["development"]))

    db.init_app(app)

    # Filtros e globais disponíveis em todos os templates Jinja2.
    app.jinja_env.filters["moeda"] = formatar_moeda

    @app.context_processor
    def injetar_globais():
        from models.configuracao import ConfiguracaoLoja
        from utils import obter_caixa_aberto

        cfg = ConfiguracaoLoja.obter_ou_criar(
            nome_padrao=app.config.get("NOME_LOJA", "Comércio Local")
        )
        return {
            "nome_loja": cfg.nome_loja,
            "config_loja": cfg,
            "caixa_global": obter_caixa_aberto(),
        }

    # Registro dos blueprints (mantém as rotas organizadas por módulo/tela).
    from routes.dashboard import dashboard_bp
    from routes.produtos import produtos_bp
    from routes.vendas import vendas_bp
    from routes.caixa import caixa_bp
    from routes.admin import admin_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(produtos_bp)
    app.register_blueprint(vendas_bp)
    app.register_blueprint(caixa_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
