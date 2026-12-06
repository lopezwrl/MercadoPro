import os
from decimal import Decimal

from flask import Flask, request, redirect, url_for
from sqlalchemy import text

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


def formatar_qtd(valor):
    """Formata quantidades inteiras sem casas decimais e fracionadas com vírgula."""
    if valor is None:
        return "0"
    d = Decimal(str(valor)).normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _garantir_colunas_sqlite():
    """Adiciona novas colunas em tabelas já existentes no SQLite sem perda de dados."""
    migracoes = {
        "vendas": [
            ("cliente_id", "INTEGER"),
            ("usuario_id", "INTEGER"),
            ("pagamentos_json", "TEXT DEFAULT '[]'"),
            ("taxa_cartao", "NUMERIC(10, 2) DEFAULT 0.00"),
        ],
        "caixas": [
            ("usuario_id", "INTEGER"),
            ("saldo_contado", "NUMERIC(10, 2)"),
            ("diferenca", "NUMERIC(10, 2)"),
            ("observacao_fechamento", "VARCHAR(255)"),
        ],
        "configuracoes_loja": [
            ("taxa_debito", "NUMERIC(5, 2) DEFAULT 1.99"),
            ("taxa_credito", "NUMERIC(5, 2) DEFAULT 3.99"),
            ("bipagem_automatica", "BOOLEAN DEFAULT 1"),
            ("exigir_login", "BOOLEAN DEFAULT 1"),
        ],
        "produtos": [
            ("qtd_atacado", "NUMERIC(10, 3) DEFAULT 0.000"),
            ("preco_atacado", "NUMERIC(10, 2) DEFAULT 0.00"),
        ],
        "itens_venda": [
            ("desconto_item", "NUMERIC(10, 2) DEFAULT 0.00"),
        ],
        "clientes": [
            ("credito_loja", "NUMERIC(10, 2) DEFAULT 0.00"),
        ],
    }
    for tabela, colunas in migracoes.items():
        existentes = {
            row[1]
            for row in db.session.execute(text(f"PRAGMA table_info({tabela})")).fetchall()
        }
        for nome_col, definicao in colunas:
            if nome_col not in existentes:
                db.session.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {nome_col} {definicao}"))
    db.session.commit()


def create_app(env=None):
    env = env or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(env, config_by_name["development"]))

    db.init_app(app)

    # Filtros e globais disponíveis em todos os templates Jinja2.
    app.jinja_env.filters["moeda"] = formatar_moeda
    app.jinja_env.filters["qtd"] = formatar_qtd

    @app.context_processor
    def injetar_globais():
        from models.configuracao import ConfiguracaoLoja
        from utils import obter_caixa_aberto, obter_usuario_atual

        cfg = ConfiguracaoLoja.obter_ou_criar(
            nome_padrao=app.config.get("NOME_LOJA", "Minha Loja")
        )
        return {
            "nome_loja": cfg.nome_loja,
            "config_loja": cfg,
            "caixa_global": obter_caixa_aberto(),
            "usuario_atual": obter_usuario_atual(),
        }

    with app.app_context():
        db.create_all()
        _garantir_colunas_sqlite()
        from models.usuario import Usuario
        Usuario.garantir_padrao()

    @app.before_request
    def exigir_autenticacao():
        if request.endpoint in ("static", "auth.login", "auth.logout"):
            return None
        from models.configuracao import ConfiguracaoLoja
        from utils import obter_usuario_atual

        cfg = ConfiguracaoLoja.obter_ou_criar()
        if cfg.exigir_login and not obter_usuario_atual():
            return redirect(url_for("auth.login"))
        return None

    # Registro dos blueprints (mantém as rotas organizadas por módulo/tela).
    from routes.dashboard import dashboard_bp
    from routes.produtos import produtos_bp
    from routes.vendas import vendas_bp
    from routes.caixa import caixa_bp
    from routes.admin import admin_bp
    from routes.auth import auth_bp
    from routes.clientes import clientes_bp
    from routes.relatorios import relatorios_bp
    from routes.compras import compras_bp
    from routes.orcamentos import orcamentos_bp
    from routes.despesas import despesas_bp
    from routes.auditoria import auditoria_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(produtos_bp)
    app.register_blueprint(vendas_bp)
    app.register_blueprint(caixa_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(clientes_bp)
    app.register_blueprint(relatorios_bp)
    app.register_blueprint(compras_bp)
    app.register_blueprint(orcamentos_bp)
    app.register_blueprint(despesas_bp)
    app.register_blueprint(auditoria_bp)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
