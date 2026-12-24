import os
from decimal import Decimal

from flask import Flask, request, redirect, url_for, abort, jsonify, Response
from sqlalchemy import inspect, text

from config import config_by_name
from models import db


def formatar_moeda(valor):
    """Filtro Jinja para exibir valores monetários no padrão brasileiro: R$ 1.234,56."""
    if valor is None:
        valor = Decimal("0.00")
    valor = Decimal(valor)
    negativo = valor < 0
    valor = abs(valor)
    inteiro, centavos = f"{valor:.2f}".split(".")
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


def _garantir_colunas_compatibilidade():
    """Adiciona novas colunas em tabelas já existentes de forma portável."""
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
            ("codigo_loja", "VARCHAR(32) DEFAULT 'LOJA-01'"),
            ("logo_url", "VARCHAR(255) DEFAULT ''"),
            ("rotulos_json", "TEXT DEFAULT '{}'"),
            ("taxa_debito", "NUMERIC(5, 2) DEFAULT 1.99"),
            ("taxa_credito", "NUMERIC(5, 2) DEFAULT 3.99"),
            ("bipagem_automatica", "BOOLEAN DEFAULT 1"),
            ("exigir_login", "BOOLEAN DEFAULT 1"),
        ],
        "produtos": [
            ("preco_promocional", "NUMERIC(10, 2) DEFAULT 0.00"),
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

    insp = inspect(db.engine)
    dialect = db.engine.dialect.name
    for tabela, colunas in migracoes.items():
        if not insp.has_table(tabela):
            continue
        existentes = {col["name"] for col in insp.get_columns(tabela)}
        for nome_col, definicao in colunas:
            if nome_col not in existentes:
                if dialect == "postgresql":
                    definicao = definicao.replace("BOOLEAN DEFAULT 1", "BOOLEAN DEFAULT TRUE")
                db.session.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {nome_col} {definicao}"))
    db.session.commit()


def create_app(env=None):
    env = env or os.environ.get("FLASK_ENV", "development")
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(env, config_by_name["development"]))

    db_env = os.environ.get("DATABASE_URL")
    if db_env:
        if db_env.startswith("postgres://"):
            db_env = db_env.replace("postgres://", "postgresql://", 1)
        app.config["SQLALCHEMY_DATABASE_URI"] = db_env
        if db_env.startswith("sqlite"):
            app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}

    db.init_app(app)

    app.jinja_env.filters["moeda"] = formatar_moeda
    app.jinja_env.filters["qtd"] = formatar_qtd

    @app.context_processor
    def injetar_globais():
        from models.configuracao import ConfiguracaoLoja
        from models.aba_custom import AbaPersonalizada
        from utils import obter_caixa_aberto, obter_usuario_atual, obter_csrf_token

        cfg = ConfiguracaoLoja.obter_ou_criar(
            nome_padrao=app.config.get("NOME_LOJA", "Gestor PDV")
        )
        abas_custom = AbaPersonalizada.query.filter_by(ativo=True).order_by(AbaPersonalizada.ordem.asc(), AbaPersonalizada.id.asc()).all()
        return {
            "nome_loja": cfg.nome_loja,
            "config_loja": cfg,
            "rotulos": cfg.rotulos,
            "abas_custom": abas_custom,
            "caixa_global": obter_caixa_aberto(),
            "usuario_atual": obter_usuario_atual(),
            "csrf_token": obter_csrf_token(),
        }

    with app.app_context():
        db.create_all()
        _garantir_colunas_compatibilidade()
        from models.usuario import Usuario
        from models.configuracao import ConfiguracaoLoja
        Usuario.garantir_padrao()
        cfg_ini = ConfiguracaoLoja.obter_ou_criar()
        if cfg_ini.nome_loja in ("Mercadinho Bom Preço", "Minha Loja"):
            cfg_ini.nome_loja = "Gestor PDV"
            if cfg_ini.slogan == "Gestão comercial e ponto de venda":
                cfg_ini.slogan = "Sistema comercial"
            db.session.commit()

    @app.before_request
    def protecao_requisicao():
        if request.endpoint == "static":
            return None

        from utils import validar_csrf_token, obter_usuario_atual

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            token = request.headers.get("X-CSRF-Token") or request.form.get("_csrf_token")
            if not validar_csrf_token(token):
                if request.is_json:
                    return jsonify({"erro": "Token de segurança inválido ou expirado. Recarregue a página."}), 403
                abort(403)

        if request.endpoint in ("auth.login", "auth.logout", "favicon_dinamico"):
            return None

        from models.configuracao import ConfiguracaoLoja
        cfg = ConfiguracaoLoja.obter_ou_criar()
        if cfg.exigir_login and not obter_usuario_atual():
            if request.is_json:
                return jsonify({"erro": "Sessão expirada. Faça login novamente."}), 401
            return redirect(url_for("auth.login"))
        return None

    @app.route("/favicon.svg")
    @app.route("/favicon.ico")
    def favicon_dinamico():
        import re
        from models.configuracao import ConfiguracaoLoja

        cfg = ConfiguracaoLoja.obter_ou_criar()
        bg = cfg.cor_ativa if re.fullmatch(r"#[0-9a-fA-F]{3,6}", cfg.cor_ativa or "") else "#166534"
        fg = cfg.cor_contraste if re.fullmatch(r"#[0-9a-fA-F]{3,6}", cfg.cor_contraste or "") else "#ffffff"
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
            f'<rect width="512" height="512" rx="96" fill="{bg}"/>'
            f'<g fill="none" stroke="{fg}" stroke-width="28" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M112 192l28-88h232l28 88"/>'
            '<path d="M112 192a48 48 0 0 0 96 0 48 48 0 0 0 96 0 48 48 0 0 0 96 0"/>'
            '<path d="M144 240v160h224V240"/>'
            '<path d="M216 400v-96h80v96"/>'
            "</g></svg>"
        )
        return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "no-cache"})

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
    from routes.modulos import modulos_bp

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
    app.register_blueprint(modulos_bp)

    return app


app = create_app()

if __name__ == "__main__":
    debug_ativo = os.environ.get("FLASK_DEBUG", "1") == "1"
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    app.run(debug=debug_ativo, host=host, port=5000)
