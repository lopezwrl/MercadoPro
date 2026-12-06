import csv
import io
import json
from datetime import datetime, date
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, Response

from models import db
from models.configuracao import ConfiguracaoLoja
from models.cliente import Cliente, MovimentacaoFiado
from models.estoque import MovimentacaoEstoque
from models.orcamento import Orcamento
from models.produto import Produto
from models.troca import TrocaDevolucao, ItemTroca
from models.venda import Venda, ItemVenda
from models.caixa import MovimentacaoCaixa
from utils import (
    para_decimal,
    para_quantidade,
    gerar_numero_venda,
    obter_caixa_aberto,
    obter_usuario_atual,
    admin_requerido,
    registrar_auditoria,
)

vendas_bp = Blueprint("vendas", __name__)


@vendas_bp.route("/pdv")
def pdv():
    caixa = obter_caixa_aberto()
    if not caixa:
        flash("Abra o caixa antes de iniciar as vendas.", "aviso")
        return redirect(url_for("caixa.index"))

    clientes = Cliente.query.filter_by(ativo=True).order_by(Cliente.nome.asc()).all()

    orcamento_inicial = None
    orc_id = request.args.get("orcamento", type=int)
    if orc_id:
        orc = Orcamento.query.get(orc_id)
        if orc and orc.status == "aberto":
            orcamento_inicial = {
                "orcamento_id": orc.id,
                "numero": orc.numero,
                "cliente_id": orc.cliente_id,
                "desconto": float(orc.desconto or 0),
                "itens": [
                    {
                        "produto_id": it.produto_id,
                        "codigo": it.produto.codigo if it.produto else "",
                        "nome": it.nome_produto,
                        "unidade": it.produto.unidade if it.produto else "UN",
                        "preco_venda": float(it.produto.preco_venda) if it.produto else float(it.preco_unitario),
                        "qtd_atacado": float(it.produto.qtd_atacado or 0) if it.produto else 0,
                        "preco_atacado": float(it.produto.preco_atacado or 0) if it.produto else 0,
                        "estoque": float(it.produto.estoque or 0) if it.produto else 0,
                        "quantidade": float(it.quantidade),
                        "desconto_item": float(it.desconto_item or 0),
                    }
                    for it in orc.itens
                ],
            }

    return render_template(
        "pdv.html",
        caixa=caixa,
        clientes=clientes,
        orcamento_inicial=orcamento_inicial,
    )


@vendas_bp.route("/pdv/finalizar", methods=["POST"])
def finalizar_venda():
    """Recebe o carrinho e recalcula tudo no servidor: fracionados, atacado,
    desconto por item, vale-troca, fiado, pagamento misto e taxas.
    """
    caixa = obter_caixa_aberto()
    if not caixa:
        return jsonify({"erro": "Não há caixa aberto. Abra o caixa para registrar vendas."}), 400

    dados = request.get_json(silent=True) or {}
    itens_recebidos = dados.get("itens", [])
    forma_pagamento = (dados.get("forma_pagamento") or "").strip().lower()
    pagamentos_misto = dados.get("pagamentos") or []
    desconto = para_decimal(dados.get("desconto"))
    valor_recebido_bruto = dados.get("valor_recebido")
    cliente_id = dados.get("cliente_id")
    orcamento_id = dados.get("orcamento_id")

    if not itens_recebidos:
        return jsonify({"erro": "A venda precisa ter ao menos um item."}), 400

    if forma_pagamento not in Venda.FORMAS_PAGAMENTO:
        return jsonify({"erro": "Forma de pagamento inválida."}), 400

    cliente = None
    if cliente_id:
        cliente = Cliente.query.get(cliente_id)
        if not cliente or not cliente.ativo:
            return jsonify({"erro": "Cliente selecionado não encontrado ou inativo."}), 400

    itens_para_gravar = []
    subtotal = para_decimal(0)
    cfg = ConfiguracaoLoja.obter_ou_criar()

    for item in itens_recebidos:
        produto_id = item.get("produto_id")
        quantidade = para_quantidade(item.get("quantidade"))
        if quantidade <= 0:
            return jsonify({"erro": "A quantidade de cada item deve ser maior que zero."}), 400

        produto = Produto.query.get(produto_id)
        if not produto:
            return jsonify({"erro": "Produto não encontrado."}), 400
        if not produto.ativo:
            return jsonify({"erro": f"O produto '{produto.nome}' está inativo e não pode ser vendido."}), 400
        if not cfg.permitir_venda_sem_estoque and quantidade > para_quantidade(produto.estoque):
            return jsonify({
                "erro": f"Estoque insuficiente para '{produto.nome}'. Disponível: {produto.estoque}."
            }), 400

        preco_unitario = produto.preco_para_quantidade(quantidade)
        bruto_item = para_decimal(preco_unitario * quantidade)
        desc_item = para_decimal(item.get("desconto_item"))
        if desc_item < 0 or desc_item > bruto_item:
            return jsonify({"erro": f"Desconto inválido no item '{produto.nome}'."}), 400

        subtotal_item = para_decimal(bruto_item - desc_item)
        subtotal += subtotal_item
        itens_para_gravar.append({
            "produto": produto,
            "quantidade": quantidade,
            "preco_unitario": preco_unitario,
            "desconto_item": desc_item,
            "subtotal": subtotal_item,
        })

    if desconto < 0:
        return jsonify({"erro": "O desconto não pode ser negativo."}), 400
    if desconto > subtotal:
        return jsonify({"erro": "O desconto não pode ser maior que o subtotal."}), 400

    total = para_decimal(subtotal - desconto)

    pagamentos_finais = []
    if forma_pagamento == "misto":
        if not isinstance(pagamentos_misto, list) or len(pagamentos_misto) < 2:
            return jsonify({"erro": "No pagamento misto, informe ao menos 2 formas de pagamento."}), 400
        for p in pagamentos_misto:
            f_id = (p.get("forma") or "").strip().lower()
            v_p = para_decimal(p.get("valor"))
            if f_id not in ("dinheiro", "pix", "debito", "credito", "fiado", "vale_troca"):
                return jsonify({"erro": f"Forma inválida no pagamento misto: {f_id}."}), 400
            if v_p <= 0:
                return jsonify({"erro": "Todos os valores no pagamento misto devem ser maiores que zero."}), 400
            pagamentos_finais.append({"forma": f_id, "valor": v_p})
    else:
        val_simples = para_decimal(valor_recebido_bruto) if forma_pagamento == "dinheiro" else total
        pagamentos_finais.append({"forma": forma_pagamento, "valor": val_simples})

    soma_paga = para_decimal(sum((p["valor"] for p in pagamentos_finais), Decimal("0.00")))
    if soma_paga < total:
        return jsonify({"erro": "Valor total informado nos pagamentos é menor que o total da venda."}), 400

    valor_dinheiro_entregue = para_decimal(
        sum((p["valor"] for p in pagamentos_finais if p["forma"] == "dinheiro"), Decimal("0.00"))
    )
    troco = para_decimal(soma_paga - total)
    if troco > valor_dinheiro_entregue:
        return jsonify({"erro": "Troco só pode existir sobre a parcela paga em dinheiro."}), 400

    valor_dinheiro_liquido = para_decimal(valor_dinheiro_entregue - troco)
    valor_fiado = para_decimal(
        sum((p["valor"] for p in pagamentos_finais if p["forma"] == "fiado"), Decimal("0.00"))
    )
    valor_vale = para_decimal(
        sum((p["valor"] for p in pagamentos_finais if p["forma"] == "vale_troca"), Decimal("0.00"))
    )

    if valor_fiado > 0:
        if not cliente:
            return jsonify({"erro": "Selecione um cliente para lançar pagamento no Fiado."}), 400
        if cliente.limite_credito > 0 and (cliente.saldo_devedor + valor_fiado) > cliente.limite_credito:
            return jsonify({
                "erro": f"Limite de crédito excedido para {cliente.nome}. Disponível: R$ {cliente.limite_disponivel:.2f}."
            }), 400

    if valor_vale > 0:
        if not cliente:
            return jsonify({"erro": "Selecione o cliente para usar Vale-troca."}), 400
        if valor_vale > para_decimal(cliente.credito_loja):
            return jsonify({
                "erro": f"Crédito em vale-troca insuficiente para {cliente.nome}. Saldo: R$ {cliente.credito_loja:.2f}."
            }), 400

    taxa_cartao = para_decimal(0)
    for p in pagamentos_finais:
        if p["forma"] == "debito":
            taxa_cartao += para_decimal(p["valor"] * (cfg.taxa_debito / Decimal("100")))
        elif p["forma"] == "credito":
            taxa_cartao += para_decimal(p["valor"] * (cfg.taxa_credito / Decimal("100")))

    pagamentos_registrados = []
    troco_restante = troco
    for p in pagamentos_finais:
        val_liq = p["valor"]
        if p["forma"] == "dinheiro" and troco_restante > 0:
            abat = min(val_liq, troco_restante)
            val_liq = para_decimal(val_liq - abat)
            troco_restante = para_decimal(troco_restante - abat)
        pagamentos_registrados.append({"forma": p["forma"], "valor": float(val_liq)})

    usuario_atual = obter_usuario_atual()
    venda = Venda(
        numero=gerar_numero_venda(),
        subtotal=subtotal,
        desconto=desconto,
        total=total,
        forma_pagamento=forma_pagamento,
        pagamentos_json=json.dumps(pagamentos_registrados, ensure_ascii=False),
        taxa_cartao=taxa_cartao,
        valor_recebido=soma_paga if valor_dinheiro_entregue > 0 else total,
        troco=troco,
        status="concluida",
        caixa_id=caixa.id,
        cliente_id=cliente.id if cliente else None,
        usuario_id=usuario_atual.id if usuario_atual else None,
        data_hora=datetime.utcnow(),
    )
    db.session.add(venda)
    db.session.flush()

    for item in itens_para_gravar:
        produto = item["produto"]
        saldo_anterior = para_quantidade(produto.estoque)
        produto.estoque = max(Decimal("0.000"), saldo_anterior - item["quantidade"])
        db.session.add(ItemVenda(
            venda=venda,
            produto_id=produto.id,
            nome_produto=produto.nome,
            quantidade=item["quantidade"],
            preco_unitario=item["preco_unitario"],
            desconto_item=item["desconto_item"],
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

    if valor_dinheiro_liquido > 0:
        db.session.add(MovimentacaoCaixa(
            caixa_id=caixa.id,
            tipo="venda",
            descricao=f"Venda {venda.numero} (dinheiro)",
            valor=valor_dinheiro_liquido,
        ))

    if valor_fiado > 0 and cliente:
        cliente.saldo_devedor = para_decimal(cliente.saldo_devedor + valor_fiado)
        db.session.add(MovimentacaoFiado(
            cliente_id=cliente.id,
            venda_id=venda.id,
            tipo="debito",
            valor=valor_fiado,
            forma_pagamento="fiado",
            descricao=f"Compra {venda.numero}",
        ))

    if valor_vale > 0 and cliente:
        cliente.credito_loja = max(Decimal("0.00"), para_decimal(cliente.credito_loja - valor_vale))

    if orcamento_id:
        orc = Orcamento.query.get(orcamento_id)
        if orc and orc.status == "aberto":
            orc.status = "convertido"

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
    if data_str:
        try:
            data_filtrada = datetime.strptime(data_str, "%Y-%m-%d").date()
            inicio = datetime.combine(data_filtrada, datetime.min.time())
            fim = datetime.combine(data_filtrada, datetime.max.time())
            query = query.filter(Venda.data_hora.between(inicio, fim))
        except ValueError:
            pass

    if forma:
        query = query.filter(Venda.forma_pagamento == forma)

    vendas = query.order_by(Venda.data_hora.desc()).limit(300).all()
    clientes = Cliente.query.filter_by(ativo=True).order_by(Cliente.nome.asc()).all()

    return render_template(
        "vendas.html",
        vendas=vendas,
        clientes=clientes,
        data_filtrada=data_str,
        forma_selecionada=forma,
        hoje=date.today().isoformat(),
    )


@vendas_bp.route("/vendas/<int:venda_id>/detalhes")
def detalhes(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    return jsonify(venda.to_dict(detalhado=True))


@vendas_bp.route("/vendas/<int:venda_id>/cancelar", methods=["POST"])
@admin_requerido
def cancelar(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    if venda.status == "cancelada":
        flash(f"A venda {venda.numero} já está cancelada.", "info")
        return redirect(url_for("vendas.listar"))

    venda.status = "cancelada"
    for item in venda.itens:
        if item.produto:
            saldo_anterior = para_quantidade(item.produto.estoque)
            item.produto.estoque = saldo_anterior + para_quantidade(item.quantidade)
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

    valor_dinheiro = para_decimal(
        sum((para_decimal(p["valor"]) for p in venda.pagamentos if p.get("forma") == "dinheiro"), Decimal("0.00"))
    )
    if valor_dinheiro > 0:
        caixa = obter_caixa_aberto()
        if caixa and caixa.id == venda.caixa_id:
            db.session.add(
                MovimentacaoCaixa(
                    caixa_id=caixa.id,
                    tipo="saida",
                    descricao=f"Estorno venda {venda.numero} (dinheiro)",
                    valor=valor_dinheiro,
                )
            )

    valor_fiado = para_decimal(
        sum((para_decimal(p["valor"]) for p in venda.pagamentos if p.get("forma") == "fiado"), Decimal("0.00"))
    )
    if valor_fiado > 0 and venda.cliente:
        venda.cliente.saldo_devedor = max(Decimal("0.00"), para_decimal(venda.cliente.saldo_devedor - valor_fiado))
        db.session.add(
            MovimentacaoFiado(
                cliente_id=venda.cliente.id,
                venda_id=venda.id,
                tipo="estorno",
                valor=valor_fiado,
                descricao=f"Estorno venda {venda.numero}",
            )
        )

    valor_vale = para_decimal(
        sum((para_decimal(p["valor"]) for p in venda.pagamentos if p.get("forma") == "vale_troca"), Decimal("0.00"))
    )
    if valor_vale > 0 and venda.cliente:
        venda.cliente.credito_loja = para_decimal((venda.cliente.credito_loja or Decimal("0.00")) + valor_vale)

    registrar_auditoria("Estorno de venda", f"Venda {venda.numero} (R$ {venda.total:.2f})")
    db.session.commit()
    flash(f"Venda {venda.numero} cancelada e estornada.", "sucesso")
    return redirect(url_for("vendas.listar"))


@vendas_bp.route("/vendas/<int:venda_id>/trocar", methods=["POST"])
@admin_requerido
def trocar_parcial(venda_id):
    venda = Venda.query.get_or_404(venda_id)
    if venda.status != "concluida":
        return jsonify({"erro": "Somente vendas concluídas aceitam troca parcial."}), 400

    dados = request.get_json(silent=True) or {}
    itens_dev = dados.get("itens") or []
    tipo_destino = dados.get("tipo_destino", "vale_troca")
    cliente_id = dados.get("cliente_id") or venda.cliente_id
    observacao = (dados.get("observacao") or "").strip()[:255]

    if not itens_dev:
        return jsonify({"erro": "Selecione ao menos 1 item para devolução/troca."}), 400

    cliente = Cliente.query.get(cliente_id) if cliente_id else None
    if tipo_destino == "vale_troca" and not cliente:
        return jsonify({"erro": "Selecione um cliente para gerar o vale-troca."}), 400

    mapa_itens = {it.id: it for it in venda.itens}
    valor_total_troca = Decimal("0.00")
    itens_para_troca = []

    for req_it in itens_dev:
        item_venda = mapa_itens.get(req_it.get("item_id"))
        if not item_venda:
            return jsonify({"erro": "Item não pertence a esta venda."}), 400
        qtd_dev = para_quantidade(req_it.get("quantidade"))
        if qtd_dev <= 0 or qtd_dev > para_quantidade(item_venda.quantidade):
            return jsonify({"erro": f"Quantidade inválida para devolver '{item_venda.nome_produto}'."}), 400

        valor_unit_efetivo = para_decimal(item_venda.subtotal / item_venda.quantidade)
        sub_dev = para_decimal(valor_unit_efetivo * qtd_dev)
        valor_total_troca += sub_dev
        itens_para_troca.append((item_venda, qtd_dev, valor_unit_efetivo, sub_dev))

    usuario = obter_usuario_atual()
    troca = TrocaDevolucao(
        venda_id=venda.id,
        cliente_id=cliente.id if cliente else None,
        usuario_id=usuario.id if usuario else None,
        valor_total=valor_total_troca,
        tipo_destino=tipo_destino,
        observacao=observacao,
    )
    db.session.add(troca)
    db.session.flush()

    for item_venda, qtd_dev, val_unit, sub_dev in itens_para_troca:
        if item_venda.produto:
            saldo_ant = para_quantidade(item_venda.produto.estoque)
            item_venda.produto.estoque = saldo_ant + qtd_dev
            db.session.add(
                MovimentacaoEstoque(
                    produto_id=item_venda.produto.id,
                    tipo="estorno",
                    quantidade=qtd_dev,
                    saldo_anterior=saldo_ant,
                    saldo_novo=item_venda.produto.estoque,
                    observacao=f"Troca parcial venda {venda.numero}",
                )
            )
        db.session.add(
            ItemTroca(
                troca_id=troca.id,
                produto_id=item_venda.produto_id,
                nome_produto=item_venda.nome_produto,
                quantidade=qtd_dev,
                valor_unitario=val_unit,
                subtotal=sub_dev,
            )
        )

    if tipo_destino == "vale_troca" and cliente:
        cliente.credito_loja = para_decimal((cliente.credito_loja or Decimal("0.00")) + valor_total_troca)
    elif tipo_destino == "reembolso_dinheiro":
        caixa = obter_caixa_aberto()
        if not caixa or valor_total_troca > caixa.saldo_atual:
            db.session.rollback()
            return jsonify({"erro": "Caixa fechado ou sem saldo suficiente para reembolso em dinheiro."}), 400
        db.session.add(
            MovimentacaoCaixa(
                caixa_id=caixa.id,
                tipo="saida",
                descricao=f"Reembolso troca venda {venda.numero}",
                valor=valor_total_troca,
            )
        )

    registrar_auditoria("Troca parcial", f"Venda {venda.numero} · {tipo_destino} R$ {valor_total_troca:.2f}")
    db.session.commit()
    return jsonify({"sucesso": True, "valor_total": float(valor_total_troca)})


@vendas_bp.route("/vendas/exportar-csv")
def exportar_csv():
    vendas = Venda.query.order_by(Venda.data_hora.desc()).limit(1000).all()
    saida = io.StringIO()
    writer = csv.writer(saida, delimiter=";")
    writer.writerow(["Numero", "Data", "Itens", "Subtotal", "Desconto", "Total", "Taxa Cartao", "Pagamento", "Cliente", "Status"])
    for v in vendas:
        writer.writerow([
            v.numero, v.data_hora.strftime("%d/%m/%Y %H:%M:%S"), float(v.quantidade_itens),
            f"{v.subtotal:.2f}", f"{v.desconto:.2f}", f"{v.total:.2f}",
            f"{(v.taxa_cartao or 0):.2f}", v.forma_pagamento,
            v.cliente.nome if v.cliente else "", v.status,
        ])
    return Response(
        saida.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=vendas.csv"},
    )
