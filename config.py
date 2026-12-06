"""
Configurações da aplicação.

Preparado para rodar em SQLite local ou migrar para PostgreSQL/MySQL via
variável de ambiente DATABASE_URL, sem alterar modelos ou rotas.
"""

import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _obter_secret_key():
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    secret_path = os.path.join(BASE_DIR, ".secret_key")
    if os.path.exists(secret_path):
        with open(secret_path, "r", encoding="utf-8") as arq:
            chave = arq.read().strip()
            if chave:
                return chave
    chave = secrets.token_hex(32)
    with open(secret_path, "w", encoding="utf-8") as arq:
        arq.write(chave)
    return chave


def _normalizar_db_uri():
    uri = os.environ.get("DATABASE_URL")
    if not uri:
        return f"sqlite:///{os.path.join(BASE_DIR, 'database.db')}"
    if uri.startswith("postgres://"):
        uri = uri.replace("postgres://", "postgresql://", 1)
    return uri


_DB_URI = _normalizar_db_uri()


class Config:
    """Configuração base."""

    SECRET_KEY = _obter_secret_key()

    SQLALCHEMY_DATABASE_URI = _DB_URI
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {}
        if _DB_URI.startswith("sqlite")
        else {"pool_pre_ping": True, "pool_recycle": 300}
    )

    # Segurança de cookies de sessão
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    NOME_LOJA = os.environ.get("NOME_LOJA", "Gestor PDV")
    ITENS_POR_PAGINA = 15


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
