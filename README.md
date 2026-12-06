# MercadoPro (Gestor PDV)

Sistema web de PDV (Ponto de Venda) e gestao comercial multi-segmento construido com Python, Flask, SQLAlchemy, SQLite (compativel com PostgreSQL/MySQL via `DATABASE_URL`), Jinja2, CSS3 e JavaScript puro.

## Principais funcionalidades

- **PDV e vendas:** busca instantanea por nome ou codigo de barras (leitor USB ou camera via `BarcodeDetector`), tela cheia retratil, atalhos (`F2`, `F4`, `ESC`), calculo automatico de troco, desconto por item/total, preco promocional, atacado por quantidade e venda fracionada por quilo/gramas (ex.: `300 g` -> `0,300 KG`).
- **Pagamentos:** dinheiro, Pix, debito, credito, pagamento misto (duas formas na mesma venda), crediario (fiado) e vale/credito em loja.
- **Orcamentos e pre-vendas:** salvamento sem baixar estoque, visualizacao detalhada, cancelamento e conversao direta para o PDV.
- **Produtos, estoque e compras:** cadastro completo, movimentacoes auditadas, entrada por lote com fornecedores, alertas de estoque minimo e geracao de etiquetas de preco.
- **Clientes e financeiro:** cadastro com saldo devedor e credito em loja, recebimento de fiado, controle de caixa (abertura, sangria/suprimento e fechamento com conferencia), despesas e relatorios com curva ABC.
- **Hierarquia e seguranca:** tres niveis de acesso (`ti`, `dono` e `operador`), autenticacao por PIN com rate-limit, protecao CSRF em formularios e `fetch`, trilha de auditoria e sessoes configuraveis.
- **Personalizacao e layout:** cor da marca ao vivo, logotipo/icone, tema claro/escuro/automatico, Modo Facil (fonte ampliada), renomeacao de titulos e abas dinamicas customizaveis.
- **Interface e PWA:** visual responsivo com suporte offline basico (`manifest.json` + Service Worker), busca global (`Ctrl+K`), selects customizados animados e respeito a `prefers-reduced-motion`.

## Como executar

```bash
# 1. Crie e ative um ambiente virtual
python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate

# 2. Instale as dependencias
pip install -r requirements.txt

# 3. (Opcional) Popule produtos de exemplo
python seed.py

# 4. Inicie a aplicacao
python app.py
```

Acesse **http://127.0.0.1:5000** no navegador. O banco SQLite (`database.db`) e os usuarios iniciais sao criados automaticamente na primeira execucao.

### Acesso inicial padrao

- **Dono (`admin`):** PIN `1234`
- **TI (`ti`):** PIN `9999`
- **Operador (`caixa`):** PIN `0000`

Altere os PINs apos o primeiro login em **Configuracoes -> Usuarios**.

## Estrutura do projeto

```text
app.py              Application factory, filtros Jinja e migracoes automaticas
config.py           Configuracoes de ambiente, SECRET_KEY e DATABASE_URL
utils.py            Helpers monetarios, autenticacao, RBAC e auditoria
seed.py             Script opcional para popular produtos de exemplo
models/             Modelos SQLAlchemy (produtos, vendas, caixa, usuarios, orcamentos, etc.)
routes/             Blueprints Flask por modulo (auth, dashboard, pdv/vendas, admin, etc.)
templates/          Templates Jinja2 e icones SVG inline (_icons.html)
static/css/         Folha de estilos responsiva e temas (style.css)
static/js/          Comportamentos globais, selects, ripple (app.js) e logica do PDV (pdv.js)
```

## Variaveis de ambiente opcionais

- `DATABASE_URL`: URI de conexao para PostgreSQL ou MySQL (padrao: `sqlite:///database.db`).
- `SECRET_KEY`: chave secreta da sessao Flask (padrao: gerada automaticamente em `.secret_key`).
- `FLASK_ENV`: ambiente da aplicacao (`development`, `production`, etc.).
