"""
Configurações da aplicação.

Mantido separado do app.py para permitir, no futuro, múltiplos ambientes
(desenvolvimento, produção, testes) e troca facilitada de banco de dados
(ex.: migrar de SQLite para PostgreSQL sem alterar o restante do código).
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Configuração padrão (desenvolvimento)."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-troque-em-producao")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'database.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Nome do comércio, exibido no cabeçalho/dashboard.
    NOME_LOJA = os.environ.get("NOME_LOJA", "Mercadinho Bom Preço")

    # Quantidade de itens exibidos por página em listagens.
    ITENS_POR_PAGINA = 15


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
