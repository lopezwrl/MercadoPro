import csv
import io
from datetime import datetime, date

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, Response

from models import db
from models.configuracao import ConfiguracaoLoja
from models.estoque import MovimentacaoEstoque
from models.produto import Produto
from models.venda import Venda, ItemVenda
from models.caixa import MovimentacaoCaixa
from utils import para_decimal, gerar_numero_venda, obter_caixa_aberto

vendas_bp = Blueprint("vendas", __name__)


@vendas_bp.route("/pdv")
def pdv():
    caixa = obter_caixa_aberto()
    if not caixa:
        flash("Abra o caixa antes de iniciar as vendas.", "aviso")
        return redirect(url_for("caixa.index"))
    return render_template("pdv.html", caixa=caixa)


@vendas_bp.route("/pdv/finalizar", methods=["POST"])
def finalizar_venda():
    """Recebe o carrinho montado no navegador e recalcula TUDO no servidor
    antes de gravar. Nunca confia nos totais calculados no JavaScript.
    """
    caixa = obter_caixa_aberto()
    if not caixa:
        return jsonify({"erro": "Não há caixa aberto. Abra o caixa para registrar vendas."}), 400

    dados = request.get_json(silent=True) or {}
    itens_recebidos = dados.get("itens", [])
    forma_pagamento = (dados.get("forma_pagamento") or "").strip().lower()
    desconto = para_decimal(dados.get("desconto"))
    valor_recebido_bruto = dados.get("valor_recebido")

    if not itens_recebidos:
        return jsonify({"erro": "A venda precisa ter ao menos um item."}), 400

    if forma_pagamento not in Venda.FORMAS_PAGAMENTO:
        return jsonify({"erro": "Forma de pagamento inválida."}), 400

    # --- Valida e recalcula cada item a partir do banco de dados ---
    itens_para_gravar = []
    subtotal = para_decimal(0)

    cfg = ConfiguracaoLoja.obter_ou_criar()

    for item in itens_recebidos:
        produto_id = item.get("produto_id")
        try:
            quantidade = int(item.get("quantidade", 0))
        except (TypeError, ValueError):
            return jsonify({"erro": "Quantidade inválida em um dos itens."}), 400

        if quantidade <= 0:
            return jsonify({"erro": "A quantidade de cada item deve ser maior que zero."}), 400

        produto = Produto.query.get(produto_id)
        if not produto:
            return jsonify({"erro": "Produto não encontrado."}), 400
        if not produto.ativo:
            return jsonify({"erro": f"O produto '{produto.nome}' está inativo e não pode ser vendido."}), 400
        if not cfg.permitir_venda_sem_estoque and quantidade > produto.estoque:
            return jsonify({
                "erro": f"Estoque insuficiente para '{produto.nome}'. Disponível: {produto.estoque}."
            }), 400

        preco_unitario = produto.preco_venda
        subtotal_item = para_decimal(preco_unitario * quantidade)
        subtotal += subtotal_item

        itens_para_gravar.append({
            "produto": produto,
            "quantidade": quantidade,
            "preco_unitario": preco_unitario,
            "subtotal": subtotal_item,
        })

    if desconto < 0:
        return jsonify({"erro": "O desconto não pode ser negativo."}), 400
    if desconto > subtotal:
        return jsonify({"erro": "O desconto não pode ser maior que o subtotal."}), 400

    total = para_decimal(subtotal - desconto)

    valor_recebido = None
    troco = para_decimal(0)

    if forma_pagamento == "dinheiro":
        valor_recebido = para_decimal(valor_recebido_bruto)
        if valor_recebido < total:
            return jsonify({"erro": "Valor recebido insuficiente para cobrir o total da venda."}), 400
        troco = para_decimal(valor_recebido - total)
    else:
        # Pix e cartões: não há troco; se um valor foi informado, ele é ignorado.
        valor_recebido = total
        troco = para_decimal(0)

    # --- Grava a venda de forma atômica ---
    venda = Venda(
        numero=gerar_numero_venda(),
        subtotal=subtotal,
        desconto=desconto,
        total=total,
        forma_pagamento=forma_pagamento,
        valor_recebido=valor_recebido,
        troco=troco,
        status="concluida",
        caixa_id=caixa.id,
        data_hora=datetime.utcnow(),
    )
    db.session.add(venda)

    for item in itens_para_gravar:
        produto = item["produto"]
        saldo_anterior = produto.estoque
        produto.estoque = max(0, produto.estoque - item["quantidade"])
        db.session.add(ItemVenda(
            venda=venda,
            produto_id=produto.id,
            nome_produto=produto.nome,
            quantidade=item["quantidade"],
            preco_unitario=item["preco_unitario"],
            subtotal=item["subtotal"],
        ))
        db.session.add(MovimentacaoEstoque(
            produto_id=produto.id,
            tipo="venda",
            quantidade=item["quantidade"],
            saldo_anterior=saldo_anterior,
            saldo_novo=produto.estoque,
            observacao=f"Venda {venda.numero}",
        ))

    if forma_pagamento == "dinheiro":
        db.session.add(MovimentacaoCaixa(
            caixa_id=caixa.id,
            tipo="venda",
            descricao=f"Venda {venda.numero} (dinheiro)",
            valor=total,
        ))

    db.session.commit()

    return jsonify({
        "sucesso": True,
        "venda": venda.to_dict(detalhado=True),
    })


@vendas_bp.route("/vendas")
def listar():
    data_str = request.args.get("data", "")
    forma = request.args.get("forma_pagamento", "")

    query = Venda.query

    data_filtrada = None
    if data_str:
        try:
            data_filtrada = datetime.strptime(data_str, "%Y-%m-%d").date()
            inicio = datetime.combine(data_filtrada, datetime.min.time())
            fim = datetime.combine(data_filtrada, datetime.max.time())
            query = query.filter(Venda.data_hora.between(inicio, fim))
        except ValueError:
            data_filtrada = None

    if forma:
        query = query.filter(Venda.forma_pagamento == forma)

    vendas = query.order_by(Venda.data_hora.desc()).limit(300).all()

    return render_template(
        "vendas.html",
        vendas=vendas,
        data_filtrada=data_str,
        forma_selecionada=forma,
        hoje=date.today().isoformat(),
    )


@vendas_bp.route("/vendas/<int:venda_id>/detalhes")
def detalhes(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    return jsonify(venda.to_dict(detalhado=True))


@vendas_bp.route("/vendas/<int:venda_id>/cancelar", methods=["POST"])
def cancelar(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    if venda.status == "cancelada":
        flash(f"A venda {venda.numero} já está cancelada.", "info")
        return redirect(url_for("vendas.listar"))

    venda.status = "cancelada"
    for item in venda.itens:
        if item.produto:
            saldo_anterior = item.produto.estoque
            item.produto.estoque = saldo_anterior + item.quantidade
            db.session.add(
                MovimentacaoEstoque(
                    produto_id=item.produto.id,
                    tipo="estorno",
                    quantidade=item.quantidade,
                    saldo_anterior=saldo_anterior,
                    saldo_novo=item.produto.estoque,
                    observacao=f"Estorno venda {venda.numero}",
                )
            )

    if venda.forma_pagamento == "dinheiro":
        caixa = obter_caixa_aberto()
        if caixa and caixa.id == venda.caixa_id:
            db.session.add(
                MovimentacaoCaixa(
                    caixa_id=caixa.id,
                    tipo="saida",
                    descricao=f"Estorno venda {venda.numero} (dinheiro)",
                    valor=venda.total,
                )
            )

    db.session.commit()
    flash(f"Venda {venda.numero} cancelada e itens devolvidos ao estoque.", "sucesso")
    return redirect(url_for("vendas.listar"))


@vendas_bp.route("/vendas/exportar-csv")
def exportar_csv():
    vendas = Venda.query.order_by(Venda.data_hora.desc()).limit(1000).all()
    saida = io.StringIO()
    writer = csv.writer(saida, delimiter=";")
    writer.writerow(["Numero", "Data", "Itens", "Subtotal", "Desconto", "Total", "Pagamento", "Status"])
    for v in vendas:
        writer.writerow([
            v.numero, v.data_hora.strftime("%d/%m/%Y %H:%M:%S"), v.quantidade_itens,
            f"{v.subtotal:.2f}", f"{v.desconto:.2f}", f"{v.total:.2f}",
            v.forma_pagamento, v.status,
        ])
    return Response(
        saida.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=vendas.csv"},
    )
