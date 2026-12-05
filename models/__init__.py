"""
Pacote de modelos.

A instância `db` é criada aqui (padrão de fábrica de aplicação) e importada
pelos módulos de modelo e pelo app.py. Isso evita importações circulares.
"""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Importa os modelos para que fiquem registrados no metadata do SQLAlchemy
# assim que o pacote `models` for importado (necessário para o db.create_all()).
from .produto import Produto  # noqa: E402,F401
from .venda import Venda, ItemVenda  # noqa: E402,F401
from .caixa import Caixa, MovimentacaoCaixa  # noqa: E402,F401
from .configuracao import ConfiguracaoLoja  # noqa: E402,F401
from .estoque import MovimentacaoEstoque  # noqa: E402,F401
from .usuario import Usuario  # noqa: E402,F401
from .cliente import Cliente, MovimentacaoFiado  # noqa: E402,F401
from .fornecedor import Fornecedor, CompraLote, ItemCompra  # noqa: E402,F401
