import json
from datetime import datetime

from . import db

SEGMENTOS_PRESETS = {
    "mercadinho": {
        "label": "Mercadinho / Mercearia",
        "icone": "cart",
        "slogan": "Atendimento de balcão e estoque",
        "paleta": "pinho",
        "categorias": [
            "Alimentos",
            "Bebidas",
            "Limpeza",
            "Higiene",
            "Padaria",
            "Hortifruti",
            "Frios",
            "Diversos",
        ],
        "unidades": ["UN", "KG", "G", "L", "ML", "PCT", "CX", "FD"],
        "exemplos": [
            ("7891000100103", "Arroz Tipo 1 5kg", "Alimentos", "19.90", "27.90", 25, 5, "PCT"),
            ("7891000200201", "Feijão Carioca 1kg", "Alimentos", "5.80", "8.50", 30, 8, "PCT"),
            ("7891000300309", "Refrigerante Cola 2L", "Bebidas", "6.20", "9.90", 40, 10, "UN"),
            ("7891000400407", "Detergente Neutro 500ml", "Limpeza", "1.65", "2.89", 45, 12, "UN"),
            ("7891000500505", "Pão Francês (kg)", "Padaria", "9.00", "15.90", 12, 3, "KG"),
        ],
    },
    "petshop": {
        "label": "Petshop & Agro",
        "icone": "pet",
        "slogan": "Produtos, rações e atendimento",
        "paleta": "marinho",
        "categorias": [
            "Rações",
            "Petiscos",
            "Brinquedos",
            "Higiene Pet",
            "Medicamentos",
            "Acessórios",
            "Areias & Tapetes",
            "Serviços",
        ],
        "unidades": ["UN", "KG", "G", "PCT", "CX", "L", "ML", "SC"],
        "exemplos": [
            ("PET001", "Ração Cães Adultos 15kg", "Rações", "98.00", "149.90", 14, 3, "SC"),
            ("PET002", "Ração Gatos Castrados 3kg", "Rações", "42.00", "68.90", 18, 4, "PCT"),
            ("PET003", "Areia Sanitária 4kg", "Areias & Tapetes", "11.50", "19.90", 24, 6, "PCT"),
            ("PET004", "Shampoo Neutro Pet 500ml", "Higiene Pet", "14.00", "26.50", 15, 4, "UN"),
            ("PET005", "Mordedor Borracha Maciça", "Brinquedos", "8.50", "18.90", 20, 5, "UN"),
        ],
    },
    "construcao": {
        "label": "Casa de Construção",
        "icone": "obra",
        "slogan": "Materiais, ferragens e hidráulica",
        "paleta": "ferro",
        "categorias": [
            "Cimento & Argamassa",
            "Ferramentas",
            "Elétrica",
            "Hidráulica",
            "Tintas",
            "Madeiras",
            "Parafusos & Fixação",
            "Acabamento",
        ],
        "unidades": ["UN", "SC", "M", "M2", "KG", "L", "CX", "PCT", "PAR"],
        "exemplos": [
            ("OBR001", "Cimento CP-II 50kg", "Cimento & Argamassa", "26.00", "36.90", 60, 15, "SC"),
            ("OBR002", "Tinta Acrílica Fosca 18L", "Tintas", "165.00", "249.00", 10, 3, "UN"),
            ("OBR003", "Fio Flexível 2,5mm (metro)", "Elétrica", "1.90", "3.40", 200, 40, "M"),
            ("OBR004", "Registro Gaveta 3/4", "Hidráulica", "28.00", "45.90", 16, 4, "UN"),
            ("OBR005", "Martelo Unha Cabo Fibra", "Ferramentas", "24.00", "42.00", 12, 3, "UN"),
        ],
    },
    "personalizado": {
        "label": "Comércio Geral",
        "icone": "store",
        "slogan": "Operação de vendas e estoque",
        "paleta": "vinho",
        "categorias": ["Geral", "Destaques", "Promoções", "Acessórios", "Serviços"],
        "unidades": ["UN", "KG", "PCT", "CX", "L", "M"],
        "exemplos": [
            ("GEN001", "Produto Padrão A", "Geral", "10.00", "19.90", 25, 5, "UN"),
            ("GEN002", "Kit Promocional B", "Promoções", "22.00", "39.90", 15, 3, "CX"),
        ],
    },
}

PALETAS = {
    "pinho": {
        "nome": "Verde Pinho & Grafite",
        "primaria": "#166534",
        "primaria_hover": "#14532D",
        "primaria_soft": "#DCFCE7",
        "secundaria": "#0F766E",
    },
    "marinho": {
        "nome": "Azul Marinho & Ardósia",
        "primaria": "#1E3A8A",
        "primaria_hover": "#172554",
        "primaria_soft": "#DBEAFE",
        "secundaria": "#0F766E",
    },
    "ferro": {
        "nome": "Ocre & Ferro Industrial",
        "primaria": "#9A3412",
        "primaria_hover": "#7C2D12",
        "primaria_soft": "#FFEDD5",
        "secundaria": "#166534",
    },
    "vinho": {
        "nome": "Bordô & Carvão",
        "primaria": "#881337",
        "primaria_hover": "#6B0F2B",
        "primaria_soft": "#FFE4E6",
        "secundaria": "#166534",
    },
}

FORMAS_PAGAMENTO_PADRAO = [
    {"id": "dinheiro", "label": "Dinheiro", "icone": "cash", "ativo": True},
    {"id": "pix", "label": "Pix", "icone": "pix", "ativo": True},
    {"id": "debito", "label": "Débito", "icone": "card", "ativo": True},
    {"id": "credito", "label": "Crédito", "icone": "credit", "ativo": True},
]


class ConfiguracaoLoja(db.Model):
    """Configuração white-label mutável da loja (registro único)."""

    __tablename__ = "configuracoes_loja"

    id = db.Column(db.Integer, primary_key=True)
    nome_loja = db.Column(db.String(120), nullable=False, default="Comércio Local")
    slogan = db.Column(db.String(160), nullable=False, default="Atendimento de balcão e estoque")
    emoji_logo = db.Column(db.String(16), nullable=False, default="cart")

    segmento = db.Column(db.String(40), nullable=False, default="mercadinho")
    tema_paleta = db.Column(db.String(40), nullable=False, default="pinho")
    cor_primaria = db.Column(db.String(20), nullable=False, default="#166534")
    tema_escuro = db.Column(db.String(16), nullable=False, default="claro")  # claro | escuro | auto
    modo_acessivel = db.Column(db.Boolean, nullable=False, default=False)

    categorias_json = db.Column(db.Text, nullable=False, default="[]")
    unidades_json = db.Column(db.Text, nullable=False, default="[]")
    formas_pagamento_json = db.Column(db.Text, nullable=False, default="[]")

    estoque_minimo_padrao = db.Column(db.Integer, nullable=False, default=5)
    permitir_venda_sem_estoque = db.Column(db.Boolean, nullable=False, default=False)

    documento = db.Column(db.String(40), nullable=True, default="")
    telefone = db.Column(db.String(40), nullable=True, default="")
    endereco = db.Column(db.String(200), nullable=True, default="")
    mensagem_cupom = db.Column(
        db.String(200), nullable=False, default="Obrigado pela preferência. Volte sempre."
    )

    atualizado_em = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def icone_chave(self):
        chaves_validas = {"cart", "pet", "obra", "store"}
        if self.emoji_logo in chaves_validas:
            return self.emoji_logo
        return self.segmento_info.get("icone", "store")

    @property
    def categorias(self):
        try:
            itens = json.loads(self.categorias_json or "[]")
            return itens if itens else SEGMENTOS_PRESETS["mercadinho"]["categorias"]
        except ValueError:
            return SEGMENTOS_PRESETS["mercadinho"]["categorias"]

    @property
    def unidades(self):
        try:
            itens = json.loads(self.unidades_json or "[]")
            return itens if itens else SEGMENTOS_PRESETS["mercadinho"]["unidades"]
        except ValueError:
            return SEGMENTOS_PRESETS["mercadinho"]["unidades"]

    @property
    def formas_pagamento(self):
        try:
            itens = json.loads(self.formas_pagamento_json or "[]")
            if not itens:
                return FORMAS_PAGAMENTO_PADRAO
            mapa_icones = {f["id"]: f["icone"] for f in FORMAS_PAGAMENTO_PADRAO}
            for item in itens:
                item["icone"] = mapa_icones.get(item.get("id"), "cash")
            return itens
        except ValueError:
            return FORMAS_PAGAMENTO_PADRAO

    @property
    def formas_pagamento_ativas(self):
        return [f for f in self.formas_pagamento if f.get("ativo", True)]

    @property
    def segmento_info(self):
        return SEGMENTOS_PRESETS.get(self.segmento, SEGMENTOS_PRESETS["personalizado"])

    @property
    def paleta_ativa(self):
        if self.tema_paleta == "custom":
            cor = self.cor_primaria or "#166534"
            return {
                "nome": "Personalizada",
                "primaria": cor,
                "primaria_hover": cor,
                "primaria_soft": "#E4E4E7",
                "secundaria": "#0F766E",
            }
        # Compatibilidade com chaves antigas se já estiverem no database.db
        aliases = {
            "terracota": "pinho",
            "pet": "marinho",
            "construcao": "ferro",
            "roxo": "vinho",
        }
        chave = aliases.get(self.tema_paleta, self.tema_paleta)
        return PALETAS.get(chave, PALETAS["pinho"])

    @classmethod
    def obter_ou_criar(cls, nome_padrao="Comércio Local"):
        cfg = cls.query.first()
        if cfg:
            return cfg
        preset = SEGMENTOS_PRESETS["mercadinho"]
        cfg = cls(
            nome_loja=nome_padrao,
            slogan=preset["slogan"],
            emoji_logo=preset["icone"],
            segmento="mercadinho",
            tema_paleta=preset["paleta"],
            cor_primaria=PALETAS[preset["paleta"]]["primaria"],
            tema_escuro="claro",
            categorias_json=json.dumps(preset["categorias"], ensure_ascii=False),
            unidades_json=json.dumps(preset["unidades"], ensure_ascii=False),
            formas_pagamento_json=json.dumps(FORMAS_PAGAMENTO_PADRAO, ensure_ascii=False),
        )
        db.session.add(cfg)
        db.session.commit()
        return cfg
