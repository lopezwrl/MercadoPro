"""
Script opcional para popular o banco de dados com produtos de exemplo.
Útil para testar o sistema rapidamente sem precisar cadastrar tudo manualmente.

Uso:
    python seed.py
"""

from decimal import Decimal

from app import create_app
from models import db
from models.produto import Produto

PRODUTOS_EXEMPLO = [
    ("7891000100103", "Arroz Branco 5kg", "Mercearia", "10.50", "24.90", 40, 10, "UN"),
    ("7891000200104", "Feijão Carioca 1kg", "Mercearia", "5.20", "8.90", 35, 10, "UN"),
    ("7891000300105", "Açúcar Refinado 1kg", "Mercearia", "3.10", "5.49", 50, 10, "UN"),
    ("7891000400106", "Óleo de Soja 900ml", "Mercearia", "5.80", "8.99", 30, 8, "UN"),
    ("7891000500107", "Café Torrado 500g", "Mercearia", "9.00", "14.90", 25, 6, "UN"),
    ("7891000600108", "Leite Integral 1L", "Laticínios", "3.40", "5.49", 60, 15, "UN"),
    ("7891000700109", "Refrigerante Cola 2L", "Bebidas", "5.10", "8.50", 20, 6, "UN"),
    ("7891000800110", "Água Mineral 500ml", "Bebidas", "0.90", "2.50", 4, 12, "UN"),
    ("7891000900111", "Sabão em Pó 1kg", "Limpeza", "7.20", "12.90", 18, 5, "UN"),
    ("7891001000112", "Detergente Líquido 500ml", "Limpeza", "1.80", "3.29", 3, 10, "UN"),
    ("7891001100113", "Papel Higiênico 4 rolos", "Higiene", "6.50", "10.90", 22, 8, "UN"),
    ("7891001200114", "Banana Prata", "Hortifruti", "2.50", "4.99", 15, 5, "KG"),
]


def popular():
    app = create_app()
    with app.app_context():
        criados = 0
        for codigo, nome, categoria, custo, venda, estoque, minimo, unidade in PRODUTOS_EXEMPLO:
            if Produto.query.filter_by(codigo=codigo).first():
                continue
            db.session.add(Produto(
                codigo=codigo,
                nome=nome,
                categoria=categoria,
                preco_custo=Decimal(custo),
                preco_venda=Decimal(venda),
                estoque=estoque,
                estoque_minimo=minimo,
                unidade=unidade,
                ativo=True,
            ))
            criados += 1
        db.session.commit()
        print(f"{criados} produto(s) de exemplo cadastrado(s).")


if __name__ == "__main__":
    popular()
