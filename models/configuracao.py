import json
from datetime import datetime
from decimal import Decimal

from . import db

CORES_SUGERIDAS = [
    {"nome": "Verde Pinho", "hex": "#166534"},
    {"nome": "Azul Royal", "hex": "#1D4ED8"},
    {"nome": "Petróleo", "hex": "#0F766E"},
    {"nome": "Terracota", "hex": "#C2410C"},
    {"nome": "Carmim", "hex": "#BE123C"},
    {"nome": "Índigo", "hex": "#4338CA"},
    {"nome": "Âmbar", "hex": "#B45309"},
    {"nome": "Grafite", "hex": "#18181B"},
]

CATEGORIAS_PADRAO = [
    "Geral",
    "Alimentos",
    "Bebidas",
    "Utilidades",
    "Acessórios",
    "Higiene",
    "Papelaria",
    "Serviços",
    "Outros",
]

UNIDADES_PADRAO = ["UN", "KG", "G", "L", "ML", "M", "M2", "PCT", "CX", "PAR"]

EXEMPLOS_DIVERSOS = [
    ("PROD001", "Item Diverso Padrão", "Geral", "12.00", "24.90", 30, 5, "UN"),
    ("PROD002", "Kit Utilidades Domésticas", "Utilidades", "28.00", "49.90", 18, 4, "CX"),
    ("PROD003", "Bebida Gelada 500ml", "Bebidas", "3.20", "6.50", 48, 12, "UN"),
    ("PROD004", "Produto a Granel (kg)", "Alimentos", "14.00", "22.90", 20, 5, "KG"),
    ("PROD005", "Acessório Embalado", "Acessórios", "7.50", "15.00", 25, 5, "PCT"),
]

# Mantido apenas para compatibilidade caso o banco possua registros anteriores.
SEGMENTOS_PRESETS = {
    "geral": {
        "label": "Produtos Diversos",
        "icone": "store",
        "slogan": "Gestão comercial e ponto de venda",
        "categorias": CATEGORIAS_PADRAO,
        "unidades": UNIDADES_PADRAO,
        "exemplos": EXEMPLOS_DIVERSOS,
    },
}

FORMAS_PAGAMENTO_PADRAO = [
    {"id": "dinheiro", "label": "Dinheiro", "icone": "cash", "ativo": True},
    {"id": "pix", "label": "Pix", "icone": "pix", "ativo": True},
    {"id": "debito", "label": "Débito", "icone": "card", "ativo": True},
    {"id": "credito", "label": "Crédito", "icone": "credit", "ativo": True},
    {"id": "fiado", "label": "Fiado / Prazo", "icone": "user", "ativo": True},
]

ROTULOS_PADRAO = {
    "painel": "Painel",
    "pdv": "PDV",
    "orcamentos": "Orçamentos",
    "produtos": "Produtos",
    "clientes": "Clientes",
    "vendas": "Vendas",
    "caixa": "Caixa",
    "compras": "Compras",
    "despesas": "Despesas",
    "relatorios": "Relatórios",
    "configuracoes": "Configurações",
}


def _calcular_contraste(hex_cor):
    """Retorna texto escuro ou claro conforme a luminância da cor escolhida."""
    cor = (hex_cor or "#166534").lstrip("#")
    if len(cor) == 3:
        cor = "".join(c * 2 for c in cor)
    if len(cor) != 6:
        return "#FFFFFF"
    try:
        r, g, b = int(cor[0:2], 16), int(cor[2:4], 16), int(cor[4:6], 16)
    except ValueError:
        return "#FFFFFF"
    yiq = (r * 299 + g * 587 + b * 114) / 1000
    return "#09090B" if yiq >= 155 else "#FFFFFF"


class ConfiguracaoLoja(db.Model):
    """Configuração mutável da loja (registro único)."""

    __tablename__ = "configuracoes_loja"

    id = db.Column(db.Integer, primary_key=True)
    codigo_loja = db.Column(db.String(32), nullable=False, default="LOJA-01")
    nome_loja = db.Column(db.String(120), nullable=False, default="Gestor PDV")
    slogan = db.Column(db.String(160), nullable=False, default="Sistema comercial")
    emoji_logo = db.Column(db.String(16), nullable=False, default="store")
    logo_url = db.Column(db.String(255), nullable=True, default="")
    rotulos_json = db.Column(db.Text, nullable=False, default="{}")

    segmento = db.Column(db.String(40), nullable=False, default="geral")
    tema_paleta = db.Column(db.String(40), nullable=False, default="custom")
    cor_primaria = db.Column(db.String(20), nullable=False, default="#166534")
    tema_escuro = db.Column(db.String(16), nullable=False, default="claro")
    modo_acessivel = db.Column(db.Boolean, nullable=False, default=False)

    categorias_json = db.Column(db.Text, nullable=False, default="[]")
    unidades_json = db.Column(db.Text, nullable=False, default="[]")
    formas_pagamento_json = db.Column(db.Text, nullable=False, default="[]")

    estoque_minimo_padrao = db.Column(db.Integer, nullable=False, default=5)
    permitir_venda_sem_estoque = db.Column(db.Boolean, nullable=False, default=False)
    taxa_debito = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("1.99"))
    taxa_credito = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("3.99"))
    bipagem_automatica = db.Column(db.Boolean, nullable=False, default=True)
    exigir_login = db.Column(db.Boolean, nullable=False, default=True)

    documento = db.Column(db.String(40), nullable=True, default="")
    telefone = db.Column(db.String(40), nullable=True, default="")
    endereco = db.Column(db.String(200), nullable=True, default="")
    mensagem_cupom = db.Column(
        db.String(200), nullable=False, default="Obrigado pela preferência. Volte sempre."
    )

    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def rotulos(self):
        base = dict(ROTULOS_PADRAO)
        try:
            custom = json.loads(self.rotulos_json or "{}")
            if isinstance(custom, dict):
                for k, v in custom.items():
                    if k in base and str(v).strip():
                        base[k] = str(v).strip()[:40]
        except ValueError:
            pass
        return base

    @property
    def icone_chave(self):
        chaves_validas = {"cart", "bag", "tag", "store"}
        return self.emoji_logo if self.emoji_logo in chaves_validas else "store"

    @property
    def categorias(self):
        try:
            itens = json.loads(self.categorias_json or "[]")
            return itens if itens else CATEGORIAS_PADRAO
        except ValueError:
            return CATEGORIAS_PADRAO

    @property
    def unidades(self):
        try:
            itens = json.loads(self.unidades_json or "[]")
            return itens if itens else UNIDADES_PADRAO
        except ValueError:
            return UNIDADES_PADRAO

    @property
    def formas_pagamento(self):
        try:
            itens = json.loads(self.formas_pagamento_json or "[]")
            if not itens:
                return FORMAS_PAGAMENTO_PADRAO
            mapa_icones = {f["id"]: f["icone"] for f in FORMAS_PAGAMENTO_PADRAO}
            existentes = {item.get("id") for item in itens}
            for item in itens:
                item["icone"] = mapa_icones.get(item.get("id"), "cash")
            for padrao in FORMAS_PAGAMENTO_PADRAO:
                if padrao["id"] not in existentes:
                    itens.append(dict(padrao))
            return itens
        except ValueError:
            return FORMAS_PAGAMENTO_PADRAO

    @property
    def formas_pagamento_ativas(self):
        return [f for f in self.formas_pagamento if f.get("ativo", True)]

    @property
    def segmento_info(self):
        return SEGMENTOS_PRESETS["geral"]

    @property
    def cor_ativa(self):
        return self.cor_primaria or "#166534"

    @property
    def cor_contraste(self):
        return _calcular_contraste(self.cor_ativa)

    @classmethod
    def obter_ou_criar(cls, nome_padrao="Gestor PDV"):
        cfg = cls.query.first()
        if cfg:
            return cfg
        cfg = cls(
            nome_loja=nome_padrao,
            slogan="Sistema comercial",
            emoji_logo="store",
            segmento="geral",
            tema_paleta="custom",
            cor_primaria="#166534",
            tema_escuro="claro",
            categorias_json=json.dumps(CATEGORIAS_PADRAO, ensure_ascii=False),
            unidades_json=json.dumps(UNIDADES_PADRAO, ensure_ascii=False),
            formas_pagamento_json=json.dumps(FORMAS_PAGAMENTO_PADRAO, ensure_ascii=False),
        )
        db.session.add(cfg)
        db.session.commit()
        return cfg
