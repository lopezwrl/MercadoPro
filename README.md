# Sistema de Gestão para Comércio de Bairro — Fase 1

Sistema de PDV (Ponto de Venda) e gestão básica para pequenos comércios,
construído com Python, Flask, SQLAlchemy, SQLite, Jinja2 e JavaScript puro.

## Funcionalidades desta fase

- Cadastro, edição, busca e ativação/desativação de produtos
- Controle de estoque com alerta de estoque baixo
- PDV completo: busca instantânea, carrinho, desconto, 4 formas de
  pagamento, cálculo automático de troco, atalhos de teclado (F2/F4/ESC)
- Baixa automática de estoque a cada venda, com validação no servidor
- Controle de caixa: abertura, entradas/saídas manuais, fechamento
- Histórico de vendas com filtros e detalhamento de cada venda
- Dashboard com indicadores do dia

## Como executar

```bash
# 1. Crie um ambiente virtual (recomendado)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Instale as dependências
pip install -r requirements.txt

# 3. (Opcional) Popule o banco com produtos de exemplo
python seed.py

# 4. Rode a aplicação
python app.py
```

Acesse **http://localhost:5000** no navegador.

O banco de dados SQLite (`database.db`) é criado automaticamente na
primeira execução — não é necessário nenhum passo manual de migração.

## Fluxo básico de uso

1. Cadastre alguns produtos em **Produtos → Novo produto** (ou rode `seed.py`).
2. Abra o caixa em **Caixa → Abrir caixa**, informando o valor em dinheiro
   disponível na gaveta.
3. Vá ao **PDV**, busque produtos (tecla `F2`), adicione ao carrinho, escolha
   a forma de pagamento e finalize a venda (`F4`).
4. Acompanhe tudo pelo **Dashboard**, pelo **Histórico de vendas** e pelo
   **Caixa**.

## Estrutura do projeto

```
app.py              → cria e configura a aplicação (application factory)
config.py           → configurações (chave secreta, banco de dados, etc.)
utils.py            → funções compartilhadas (conversão monetária, numeração de venda...)
seed.py             → popula o banco com produtos de exemplo

models/
  produto.py        → modelo Produto
  venda.py          → modelos Venda e ItemVenda
  caixa.py          → modelos Caixa e MovimentacaoCaixa

routes/
  dashboard.py       → tela inicial com indicadores
  produtos.py         → CRUD de produtos + API de busca (usada pelo PDV)
  vendas.py           → PDV, finalização de venda e histórico
  caixa.py            → abertura, movimentações e fechamento de caixa

templates/           → HTML (Jinja2), um arquivo por tela
static/css/style.css  → toda a identidade visual do sistema
static/js/app.js      → comportamentos comuns (relógio, alertas, modais)
static/js/pdv.js       → toda a lógica da tela de venda
```

## Decisões técnicas importantes

- **Dinheiro sempre em `Decimal`**: todos os valores monetários usam
  `db.Numeric(10, 2)` no banco e `Decimal` no Python, evitando os erros de
  arredondamento comuns com `float`.
- **O servidor nunca confia no navegador**: a tela de PDV calcula tudo em
  JavaScript para dar retorno instantâneo ao operador, mas o backend
  (`routes/vendas.py`) recalcula subtotal, desconto, total e troco a partir
  dos dados atuais do banco antes de gravar qualquer venda.
- **Estoque protegido por transação**: a baixa de estoque e o registro da
  venda acontecem na mesma transação do banco; a venda só é confirmada se
  todos os itens tiverem estoque suficiente.
- **Histórico de vendas independente do cadastro atual**: cada item de
  venda guarda o nome e o preço do produto no momento da venda, então
  alterações futuras no cadastro não reescrevem o histórico.

## Preparado para o futuro

A estrutura atual já comporta, sem redesenho:

- **Login e níveis de acesso**: basta adicionar um modelo `Usuario` e
  decorators de autenticação nas blueprints existentes.
- **Código de barras**: o campo `Produto.codigo` já é livre para
  receber EAN-13 e a busca do PDV já funciona por código exato ou parcial.
- **Impressão de cupom / emissão fiscal**: o método `Venda.to_dict()` já
  entrega todos os dados necessários para gerar um cupom ou integrar com
  um serviço de emissão fiscal.
- **Clientes e fornecedores**: novos modelos podem se relacionar com
  `Venda` (cliente) e `Produto` (fornecedor) sem alterar o que já existe.
- **Relatórios e gráficos**: o dashboard já isola as consultas de
  indicadores em `routes/dashboard.py`, prontas para crescer.
- **PostgreSQL / múltiplos usuários**: a troca de banco é feita apenas
  ajustando `SQLALCHEMY_DATABASE_URI` em `config.py`, sem tocar nos modelos.

## Segurança e validações implementadas

- Preços, estoque e quantidades nunca podem ser negativos.
- Não é possível vender produto inativo, inexistente ou acima do estoque
  disponível.
- Não é possível finalizar uma venda sem itens ou sem caixa aberto.
- Pagamento em dinheiro exige valor recebido igual ou maior que o total.
- Desconto não pode ser maior que o subtotal.
- Movimentações de saída de caixa não podem exceder o saldo disponível.
