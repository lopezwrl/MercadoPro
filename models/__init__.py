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
from .orcamento import Orcamento, ItemOrcamento  # noqa: E402,F401
from .despesa import Despesa  # noqa: E402,F401
from .auditoria import AuditoriaLog  # noqa: E402,F401
from .troca import TrocaDevolucao, ItemTroca  # noqa: E402,F401
from .aba_custom import AbaPersonalizada, RegistroAba  # noqa: E402,F401
