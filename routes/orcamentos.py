from datetime import datetime, date, timedelta
from decimal import Decimal

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify

from models import db
from models.cliente import Cliente
from models.orcamento import Orcamento, ItemOrcamento
from models.produto import Produto
from utils import para_decimal, para_quantidade, gerar_numero_orcamento, obter_usuario_atual

orcamentos_bp = Blueprint("orcamentos", __name__, url_prefix="/orcamentos")


@orcamentos_bp.route("/")
def listar():
    status = request.args.get("status", "aberto")
    query = Orcamento.query
    if status in Orcamento.STATUS:
        query = query.filter(Orcamento.status == status)
    orcamentos = query.order_by(Orcamento.criado_em.desc()).limit(200).all()
    return render_template("orcamentos.html", orcamentos=orcamentos, status_selecionado=status)


@orcamentos_bp.route("/salvar", methods=["POST"])
def salvar():
    dados = request.get_json(silent=True) or {}
    itens_recebidos = dados.get("itens") or []
    desconto = para_decimal(dados.get("desconto"))
    cliente_id = dados.get("cliente_id")
    observacao = (dados.get("observacao") or "").strip()[:255]

    if not itens_recebidos:
        return jsonify({"erro": "Adicione ao menos um item para salvar o orçamento."}), 400

    cliente = Cliente.query.get(cliente_id) if cliente_id else None
    subtotal = Decimal("0.00")
    itens_gravar = []

    for item in itens_recebidos:
        produto = Produto.query.get(item.get("produto_id"))
        if not produto or not produto.ativo:
            return jsonify({"erro": "Produto inválido ou inativo no orçamento."}), 400
        qtd = para_quantidade(item.get("quantidade"))
        if qtd <= 0:
            return jsonify({"erro": f"Quantidade inválida para '{produto.nome}'."}), 400
        preco_unit = produto.preco_para_quantidade(qtd)
        bruto_item = para_decimal(preco_unit * qtd)
        desc_item = max(Decimal("0.00"), min(bruto_item, para_decimal(item.get("desconto_item"))))
        sub_item = para_decimal(bruto_item - desc_item)
        subtotal += sub_item
        itens_gravar.append({
            "produto": produto,
            "qtd": qtd,
            "preco_unit": preco_unit,
            "desc_item": desc_item,
            "sub_item": sub_item,
        })

    if desconto < 0 or desconto > subtotal:
        return jsonify({"erro": "Desconto geral inválido para o orçamento."}), 400

    total = para_decimal(subtotal - desconto)
    usuario = obter_usuario_atual()
    orc = Orcamento(
        numero=gerar_numero_orcamento(),
        cliente_id=cliente.id if cliente else None,
        usuario_id=usuario.id if usuario else None,
        subtotal=subtotal,
        desconto=desconto,
        total=total,
        validade=date.today() + timedelta(days=7),
        observacao=observacao,
        status="aberto",
        criado_em=datetime.utcnow(),
    )
    db.session.add(orc)
    db.session.flush()

    for it in itens_gravar:
        db.session.add(
            ItemOrcamento(
                orcamento_id=orc.id,
                produto_id=it["produto"].id,
                nome_produto=it["produto"].nome,
                quantidade=it["qtd"],
                preco_unitario=it["preco_unit"],
                desconto_item=it["desc_item"],
                subtotal=it["sub_item"],
            )
        )

    db.session.commit()
    return jsonify({"sucesso": True, "id": orc.id, "numero": orc.numero, "total": float(orc.total)})


@orcamentos_bp.route("/<int:orc_id>/detalhes")
def detalhes(orc_id):
    orc = Orcamento.query.get_or_404(orc_id)
    return jsonify({
        "id": orc.id,
        "numero": orc.numero,
        "data": orc.criado_em.strftime("%d/%m/%Y %H:%M"),
        "validade": orc.validade.strftime("%d/%m/%Y") if orc.validade else "",
        "cliente_nome": orc.cliente.nome if orc.cliente else None,
        "cliente_telefone": orc.cliente.telefone if orc.cliente else None,
        "subtotal": float(orc.subtotal),
        "desconto": float(orc.desconto),
        "total": float(orc.total),
        "status": orc.status,
        "itens": [
            {
                "produto_id": i.produto_id,
                "nome_produto": i.nome_produto,
                "quantidade": float(i.quantidade),
                "preco_unitario": float(i.preco_unitario),
                "desconto_item": float(i.desconto_item or 0),
                "subtotal": float(i.subtotal),
            }
            for i in orc.itens
        ],
    })


@orcamentos_bp.route("/<int:orc_id>/cancelar", methods=["POST"])
def cancelar(orc_id):
    orc = Orcamento.query.get_or_404(orc_id)
    if orc.status == "aberto":
        orc.status = "cancelado"
        db.session.commit()
        flash(f"Orçamento {orc.numero} cancelado.", "sucesso")
    return redirect(url_for("orcamentos.listar"))
