/**
 * pdv.js
 * Ponto de Venda: busca, bipagem contínua, catálogo rápido por categoria,
 * quantidade fracionada (kg/m/l), preço atacado automático, desconto por item,
 * orçamento, pagamento simples/misto/fiado/vale-troca, cupom e WhatsApp.
 */
(function () {
  "use strict";

  const formatarMoeda = window.Loja.formatarMoeda;
  const debounce = window.Loja.debounce;

  const pdvApp = document.getElementById("pdv-app");
  if (!pdvApp) return;

  const permitirSemEstoque = pdvApp.dataset.semEstoque === "true";
  const bipagemAutomatica = pdvApp.dataset.bipagem === "true";
  const lojaMeta = {
    nome: pdvApp.dataset.lojaNome || "Loja",
    doc: pdvApp.dataset.lojaDoc || "",
    tel: pdvApp.dataset.lojaTel || "",
    end: pdvApp.dataset.lojaEnd || "",
    msg: pdvApp.dataset.lojaMsg || "Obrigado pela preferência.",
  };

  const carrinho = [];
  let orcamentoIdAtivo = null;
  const primeiroPgto = document.querySelector(".payment-method.is-active");
  let formaPagamento = primeiroPgto ? primeiroPgto.getAttribute("data-forma") : "dinheiro";
  let modoMisto = false;
  let indiceSelecionadoBusca = -1;
  let resultadosBusca = [];

  const campoBusca = document.getElementById("campo-busca-produto");
  const listaResultados = document.getElementById("resultados-busca");
  const listaCarrinhoEl = document.getElementById("lista-carrinho");
  const carrinhoVazioEl = document.getElementById("carrinho-vazio");
  const contadorItensEl = document.getElementById("contador-itens");
  const selectCliente = document.getElementById("pdv-cliente");
  const badgeVale = document.getElementById("badge-vale-cliente");

  const campoDesconto = document.getElementById("campo-desconto");
  const elSubtotal = document.getElementById("valor-subtotal");
  const elTotal = document.getElementById("valor-total-destaque");

  const botoesPagamento = document.querySelectorAll(".payment-method");
  const blocoSimples = document.getElementById("bloco-pgto-simples");
  const blocoDinheiro = document.getElementById("bloco-dinheiro");
  const campoRecebido = document.getElementById("campo-valor-recebido");
  const btnToggleMisto = document.getElementById("btn-toggle-misto");
  const blocoMisto = document.getElementById("bloco-pgto-misto");
  const mistoForma1 = document.getElementById("misto-forma-1");
  const mistoValor1 = document.getElementById("misto-valor-1");
  const mistoForma2 = document.getElementById("misto-forma-2");
  const mistoValor2 = document.getElementById("misto-valor-2");

  const trocoBox = document.getElementById("troco-box");
  const trocoLabel = document.getElementById("troco-label");
  const trocoValor = document.getElementById("troco-valor");

  const btnFinalizar = document.getElementById("btn-finalizar-venda");
  const btnSalvarOrc = document.getElementById("btn-salvar-orcamento");
  const modalRecibo = document.getElementById("modal-recibo");
  const reciboConteudo = document.getElementById("recibo-conteudo");
  const btnNovaVenda = document.getElementById("btn-nova-venda");
  const btnImprimirRecibo = document.getElementById("btn-imprimir-recibo");
  const btnWhatsapp = document.getElementById("btn-whatsapp-recibo");
  const gradeTiles = document.getElementById("pdv-tiles");
  const abasCategoria = document.querySelectorAll(".pdv-cat-tab");
  const btnPdvFull = document.getElementById("btn-pdv-fullscreen");
  const visorTag = document.getElementById("visor-tag");
  const visorNome = document.getElementById("visor-nome");
  const visorDetalhe = document.getElementById("visor-detalhe");
  const visorDe = document.getElementById("visor-de");
  const visorValor = document.getElementById("visor-valor");

  if (btnPdvFull) {
    btnPdvFull.addEventListener("click", () => {
      const ativo = document.documentElement.getAttribute("data-pdv-full") === "true";
      if (ativo) {
        document.documentElement.removeAttribute("data-pdv-full");
        btnPdvFull.setAttribute("aria-pressed", "false");
        btnPdvFull.classList.remove("is-on");
      } else {
        document.documentElement.setAttribute("data-pdv-full", "true");
        btnPdvFull.setAttribute("aria-pressed", "true");
        btnPdvFull.classList.add("is-on");
      }
    });
  }

  function atualizarVisor(item) {
    if (!visorNome || !visorValor) return;
    if (!item) {
      visorTag.textContent = "CAIXA LIVRE";
      visorTag.className = "pdv-visor__tag";
      visorNome.textContent = "Bipe ou selecione um produto para iniciar";
      visorDetalhe.textContent = "Aceita peso em gramas (ex.: 300g), leitor USB e câmera";
      visorDe.textContent = "";
      visorValor.textContent = "R$ 0,00";
      return;
    }
    const preco = precoEfetivo(item);
    const emPromo = item.em_promocao && preco === item.preco_promocional;
    const emAtacado = item.qtd_atacado > 0 && item.preco_atacado > 0 && item.quantidade >= item.qtd_atacado && preco === item.preco_atacado;
    visorTag.textContent = emPromo ? "PROMOÇÃO" : (emAtacado ? "ATACADO" : "ITEM ATIVO");
    visorTag.className = `pdv-visor__tag ${emPromo ? "is-promo" : (emAtacado ? "is-atacado" : "")}`;
    visorNome.textContent = item.nome;
    visorDetalhe.textContent = `${formatarQtd(item.quantidade)} ${item.unidade} × ${formatarMoeda(preco)}`;
    visorDe.textContent = preco < item.preco_unitario ? `De ${formatarMoeda(item.preco_unitario)}` : "";
    visorValor.textContent = formatarMoeda(subtotalItem(item));
  }

  if (blocoDinheiro) {
    blocoDinheiro.style.display = formaPagamento === "dinheiro" ? "block" : "none";
  }

  function parseNumero(str) {
    const val = parseFloat(String(str || "0").replace(",", "."));
    return isNaN(val) ? 0 : val;
  }

  function round3(n) {
    return Math.round(n * 1000) / 1000;
  }

  function formatarQtd(n) {
    return String(round3(n)).replace(".", ",");
  }

  function parseQuantidadeInteligente(str, unidade) {
    const bruto = String(str || "0").trim().toLowerCase().replace(",", ".");
    const u = (unidade || "UN").toUpperCase();
    if (bruto.endsWith("g") && !bruto.endsWith("kg") && u === "KG") {
      const g = parseFloat(bruto.replace("g", "").trim());
      return isNaN(g) ? 0 : round3(g / 1000);
    }
    if (bruto.endsWith("ml") && u === "L") {
      const ml = parseFloat(bruto.replace("ml", "").trim());
      return isNaN(ml) ? 0 : round3(ml / 1000);
    }
    if (bruto.endsWith("cm") && u === "M") {
      const cm = parseFloat(bruto.replace("cm", "").trim());
      return isNaN(cm) ? 0 : round3(cm / 100);
    }
    const val = parseFloat(bruto);
    return isNaN(val) ? 0 : round3(val);
  }

  function precoEfetivo(item) {
    const candidatos = [item.preco_unitario];
    if (item.em_promocao && item.preco_promocional > 0) {
      candidatos.push(item.preco_promocional);
    }
    if (item.qtd_atacado > 0 && item.preco_atacado > 0 && item.quantidade >= item.qtd_atacado) {
      candidatos.push(item.preco_atacado);
    }
    return Math.min(...candidatos);
  }

  function subtotalItem(item) {
    const bruto = precoEfetivo(item) * item.quantidade;
    return Math.max(0, bruto - (item.desconto_item || 0));
  }

  // ------------------------------------------------------------------
  // Grade rápida de produtos por categoria
  // ------------------------------------------------------------------
  async function carregarGradeRapida(categoria) {
    if (!gradeTiles) return;
    gradeTiles.innerHTML = Array.from({ length: 6 }, () => '<div class="skeleton skeleton-tile"></div>').join("");
    try {
      const url = categoria
        ? `/produtos/api/buscar?categoria=${encodeURIComponent(categoria)}`
        : "/produtos/api/buscar";
      const resp = await fetch(url);
      const produtos = await resp.json();
      if (!produtos.length) {
        gradeTiles.innerHTML = `<div class="text-muted" style="grid-column:1/-1;padding:12px 0;">Nenhum produto ativo nesta categoria.</div>`;
        return;
      }
      gradeTiles.innerHTML = produtos
        .map((p) => {
          const bloqueado = !permitirSemEstoque && p.estoque <= 0;
          const baixo = p.estoque_baixo && p.estoque > 0;
          const precoTela = p.em_promocao && p.preco_promocional > 0 ? p.preco_promocional : p.preco_venda;
          return `
            <button type="button" class="pdv-tile ${baixo ? "is-low" : ""} ${p.em_promocao ? "is-promo" : ""}" data-id="${p.id}" ${bloqueado ? "disabled" : ""}>
              <strong>${escapeHtml(p.nome)} ${p.em_promocao ? '<span class="badge badge-danger" style="font-size:10px;padding:1px 5px;">PROMO</span>' : ""}</strong>
              <small>${escapeHtml(p.codigo)} · Est: ${formatarQtd(p.estoque)} ${escapeHtml(p.unidade)}</small>
              <span class="pdv-tile__price">${formatarMoeda(precoTela)}</span>
            </button>
          `;
        })
        .join("");

      const mapa = new Map(produtos.map((p) => [p.id, p]));
      gradeTiles.querySelectorAll(".pdv-tile").forEach((btn) => {
        btn.addEventListener("click", () => {
          const prod = mapa.get(Number(btn.getAttribute("data-id")));
          if (prod) {
            adicionarAoCarrinho(prod);
            window.Loja.toast(`Adicionado: ${prod.nome}`, "sucesso");
          }
        });
      });
    } catch (erro) {
      console.error("Erro ao carregar grade rápida:", erro);
    }
  }

  abasCategoria.forEach((aba) => {
    aba.addEventListener("click", () => {
      abasCategoria.forEach((a) => a.classList.remove("is-active"));
      aba.classList.add("is-active");
      carregarGradeRapida(aba.getAttribute("data-categoria") || "");
    });
  });
  carregarGradeRapida("");

  // ------------------------------------------------------------------
  // Busca e bipagem contínua
  // ------------------------------------------------------------------
  async function buscarProdutos(termo, tentarBipagem = false) {
    if (!termo || termo.trim().length === 0) {
      esconderResultados();
      return;
    }
    try {
      const resposta = await fetch(`/produtos/api/buscar?q=${encodeURIComponent(termo.trim())}`);
      const dados = await resposta.json();
      resultadosBusca = dados;
      indiceSelecionadoBusca = -1;

      if (tentarBipagem && bipagemAutomatica) {
        const exato = dados.find((p) => p.codigo.toLowerCase() === termo.trim().toLowerCase());
        if (exato && (permitirSemEstoque || exato.estoque > 0)) {
          adicionarAoCarrinho(exato);
          if (window.Loja.beep) window.Loja.beep("ok");
          window.Loja.toast(`Bipado: ${exato.nome}`, "sucesso");
          campoBusca.value = "";
          esconderResultados();
          campoBusca.focus();
          return;
        }
        if (dados.length === 0 && window.Loja.beep) {
          window.Loja.beep("erro");
        }
      }

      renderizarResultados(dados);
    } catch (erro) {
      console.error("Erro ao buscar produtos:", erro);
    }
  }

  function renderizarResultados(produtos) {
    if (produtos.length === 0) {
      listaResultados.innerHTML = `<div class="table-empty" style="padding:20px;">Nenhum produto encontrado.</div>`;
      listaResultados.classList.add("is-open");
      return;
    }

    listaResultados.innerHTML = produtos
      .map((produto, indice) => {
        const semEstoque = !permitirSemEstoque && produto.estoque <= 0;
        return `
          <button type="button" class="pdv-result-item" data-indice="${indice}" ${semEstoque ? "disabled" : ""}>
            <div class="pdv-result-item__info">
              <strong>${escapeHtml(produto.nome)}</strong>
              <span>Cód. ${escapeHtml(produto.codigo)} · Estoque: ${formatarQtd(produto.estoque)} ${escapeHtml(produto.unidade)}</span>
            </div>
            <div class="pdv-result-item__preco">${formatarMoeda(produto.preco_venda)}</div>
          </button>
        `;
      })
      .join("");

    listaResultados.classList.add("is-open");
    listaResultados.querySelectorAll(".pdv-result-item").forEach((el) => {
      el.addEventListener("click", () => selecionarProdutoDaBusca(Number(el.getAttribute("data-indice"))));
    });
  }

  function esconderResultados() {
    listaResultados.classList.remove("is-open");
    listaResultados.innerHTML = "";
    resultadosBusca = [];
    indiceSelecionadoBusca = -1;
  }

  function selecionarProdutoDaBusca(indice) {
    const produto = resultadosBusca[indice];
    if (!produto || (!permitirSemEstoque && produto.estoque <= 0)) return;
    adicionarAoCarrinho(produto);
    campoBusca.value = "";
    esconderResultados();
    campoBusca.focus();
  }

  campoBusca.addEventListener("input", debounce((e) => buscarProdutos(e.target.value, false), 180));

  campoBusca.addEventListener("keydown", (evento) => {
    const itens = listaResultados.querySelectorAll(".pdv-result-item:not(:disabled)");
    if (evento.key === "ArrowDown") {
      evento.preventDefault();
      indiceSelecionadoBusca = Math.min(indiceSelecionadoBusca + 1, itens.length - 1);
      destacarItemBusca(itens);
    } else if (evento.key === "ArrowUp") {
      evento.preventDefault();
      indiceSelecionadoBusca = Math.max(indiceSelecionadoBusca - 1, 0);
      destacarItemBusca(itens);
    } else if (evento.key === "Enter") {
      evento.preventDefault();
      if (itens.length > 0 && indiceSelecionadoBusca >= 0) {
        selecionarProdutoDaBusca(Number(itens[indiceSelecionadoBusca].getAttribute("data-indice")));
      } else if (campoBusca.value.trim()) {
        buscarProdutos(campoBusca.value, true);
      }
    } else if (evento.key === "Escape") {
      esconderResultados();
    }
  });

  function destacarItemBusca(itens) {
    itens.forEach((el) => el.classList.remove("is-focused"));
    if (itens[indiceSelecionadoBusca]) {
      itens[indiceSelecionadoBusca].classList.add("is-focused");
      itens[indiceSelecionadoBusca].scrollIntoView({ block: "nearest" });
    }
  }

  document.addEventListener("click", (evento) => {
    if (!evento.target.closest(".pdv-search-bar")) esconderResultados();
  });

  // ------------------------------------------------------------------
  // Carrinho (suporta frações, atacado e desconto por item)
  // ------------------------------------------------------------------
  function adicionarAoCarrinho(produto, qtdInicial = 1, descInicial = 0) {
    const pid = produto.id || produto.produto_id;
    let alvo = carrinho.find((i) => i.produto_id === pid);
    if (alvo) {
      const novaQtd = round3(alvo.quantidade + qtdInicial);
      if (!permitirSemEstoque && novaQtd > alvo.estoque_disponivel) {
        window.Loja.toast(`Estoque insuficiente. Disponível: ${formatarQtd(alvo.estoque_disponivel)} ${alvo.unidade}.`, "erro");
        return;
      }
      alvo.quantidade = novaQtd;
    } else {
      alvo = {
        produto_id: pid,
        codigo: produto.codigo || "",
        nome: produto.nome,
        unidade: produto.unidade || "UN",
        preco_unitario: Number(produto.preco_venda),
        preco_promocional: Number(produto.preco_promocional || 0),
        em_promocao: Boolean(produto.em_promocao),
        qtd_atacado: Number(produto.qtd_atacado || 0),
        preco_atacado: Number(produto.preco_atacado || 0),
        estoque_disponivel: Number(produto.estoque || 0),
        quantidade: round3(qtdInicial),
        desconto_item: Number(descInicial || 0),
      };
      carrinho.push(alvo);
    }
    renderizarCarrinho();
    atualizarVisor(alvo);
  }

  function alterarQuantidade(produtoId, delta) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    const nova = round3(item.quantidade + delta);
    if (nova <= 0) {
      removerDoCarrinho(produtoId);
      return;
    }
    if (!permitirSemEstoque && nova > item.estoque_disponivel) {
      window.Loja.toast(`Estoque insuficiente. Disponível: ${formatarQtd(item.estoque_disponivel)} ${item.unidade}.`, "erro");
      return;
    }
    item.quantidade = nova;
    renderizarCarrinho();
    atualizarVisor(item);
  }

  function definirQuantidade(produtoId, valor) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    let qtd = parseQuantidadeInteligente(valor, item.unidade);
    if (qtd <= 0) qtd = 1;
    if (!permitirSemEstoque && qtd > item.estoque_disponivel) {
      qtd = item.estoque_disponivel;
      window.Loja.toast(`Estoque insuficiente. Disponível: ${formatarQtd(item.estoque_disponivel)} ${item.unidade}.`, "erro");
    }
    item.quantidade = qtd;
    renderizarCarrinho();
    atualizarVisor(item);
  }

  function definirDescontoItem(produtoId, valor) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    const bruto = precoEfetivo(item) * item.quantidade;
    let d = parseNumero(valor);
    if (d < 0) d = 0;
    if (d > bruto) d = bruto;
    item.desconto_item = d;
    renderizarCarrinho();
  }

  function removerDoCarrinho(produtoId) {
    const idx = carrinho.findIndex((i) => i.produto_id === produtoId);
    if (idx >= 0) carrinho.splice(idx, 1);
    renderizarCarrinho();
  }

  function renderizarCarrinho() {
    if (carrinho.length === 0) {
      listaCarrinhoEl.innerHTML = "";
      carrinhoVazioEl.style.display = "flex";
      atualizarVisor(null);
    } else {
      carrinhoVazioEl.style.display = "none";
      listaCarrinhoEl.innerHTML = carrinho
        .map((item) => {
          const preco = precoEfetivo(item);
          const emPromo = item.em_promocao && preco === item.preco_promocional;
          const emAtacado = !emPromo && preco < item.preco_unitario;
          const u = (item.unidade || "").toUpperCase();
          let atalhosPeso = "";
          if (u === "KG") {
            atalhosPeso = `<div class="peso-presets">${[["100g",0.1],["250g",0.25],["300g",0.3],["500g",0.5],["1kg",1]].map(([lbl,val]) => `<button type="button" class="peso-chip" data-peso="${val}">${lbl}</button>`).join("")}</div>`;
          } else if (u === "L") {
            atalhosPeso = `<div class="peso-presets">${[["250ml",0.25],["500ml",0.5],["1L",1]].map(([lbl,val]) => `<button type="button" class="peso-chip" data-peso="${val}">${lbl}</button>`).join("")}</div>`;
          } else if (u === "M") {
            atalhosPeso = `<div class="peso-presets">${[["50cm",0.5],["1m",1],["2m",2]].map(([lbl,val]) => `<button type="button" class="peso-chip" data-peso="${val}">${lbl}</button>`).join("")}</div>`;
          }
          return `
        <div class="cart-item cart-item--rich" data-produto-id="${item.produto_id}">
          <div>
            <div class="cart-item__nome">
              ${escapeHtml(item.nome)}
              ${emPromo ? '<span class="badge badge-danger">Promo</span>' : ""}
              ${emAtacado ? '<span class="badge badge-brand">Atacado</span>' : ""}
            </div>
            <div class="cart-item__codigo">${formatarMoeda(preco)} / ${escapeHtml(item.unidade)}</div>
            ${atalhosPeso}
          </div>
          <div class="qty-control">
            <button type="button" data-acao="menos" aria-label="Diminuir quantidade">−</button>
            <input type="text" inputmode="decimal" value="${formatarQtd(item.quantidade)}" title="Digite fração (ex: 0,3) ou gramas (ex: 300g)" data-acao="definir" aria-label="Quantidade de ${escapeHtml(item.nome)}">
            <button type="button" data-acao="mais" aria-label="Aumentar quantidade">+</button>
          </div>
          <div class="cart-item__desc">
            <input type="text" inputmode="decimal" class="input input-num" value="${item.desconto_item ? item.desconto_item.toFixed(2).replace(".", ",") : ""}" placeholder="Desc R$" data-acao="desconto" aria-label="Desconto em ${escapeHtml(item.nome)}">
          </div>
          <div class="cart-item__subtotal">${formatarMoeda(subtotalItem(item))}</div>
          <button type="button" class="cart-item__remove" data-acao="remover" aria-label="Remover ${escapeHtml(item.nome)}">&times;</button>
        </div>`;
        })
        .join("");

      listaCarrinhoEl.querySelectorAll(".cart-item").forEach((linha) => {
        const pid = Number(linha.getAttribute("data-produto-id"));
        linha.querySelector('[data-acao="menos"]').addEventListener("click", () => alterarQuantidade(pid, -1));
        linha.querySelector('[data-acao="mais"]').addEventListener("click", () => alterarQuantidade(pid, 1));
        linha.querySelector('[data-acao="remover"]').addEventListener("click", () => removerDoCarrinho(pid));
        linha.querySelector('[data-acao="definir"]').addEventListener("change", (e) => definirQuantidade(pid, e.target.value));
        linha.querySelector('[data-acao="desconto"]').addEventListener("change", (e) => definirDescontoItem(pid, e.target.value));
        linha.querySelectorAll(".peso-chip").forEach((chip) => {
          chip.addEventListener("click", () => definirQuantidade(pid, chip.getAttribute("data-peso")));
        });
      });
    }

    contadorItensEl.textContent = carrinho.length;
    atualizarTotais();
  }

  // ------------------------------------------------------------------
  // Totais, pagamento simples/misto, vale-troca e troco
  // ------------------------------------------------------------------
  function obterSubtotal() {
    return carrinho.reduce((s, item) => s + subtotalItem(item), 0);
  }
  function obterDesconto() {
    const v = parseNumero(campoDesconto.value);
    return v < 0 ? 0 : v;
  }
  function obterTotal() {
    return Math.max(0, obterSubtotal() - obterDesconto());
  }

  function atualizarBadgeValeCliente() {
    if (!selectCliente || !badgeVale) return;
    const opt = selectCliente.options[selectCliente.selectedIndex];
    const vale = opt ? parseFloat(opt.dataset.vale || "0") : 0;
    if (vale > 0) {
      badgeVale.textContent = `Vale-troca disponível: ${formatarMoeda(vale)}`;
      badgeVale.style.display = "block";
    } else {
      badgeVale.style.display = "none";
    }
  }

  function atualizarTotais() {
    elSubtotal.textContent = formatarMoeda(obterSubtotal());
    elTotal.textContent = formatarMoeda(obterTotal());
    atualizarTroco();
    atualizarEstadoBotaoFinalizar();
  }

  campoDesconto.addEventListener("input", atualizarTotais);
  selectCliente.addEventListener("change", () => {
    atualizarBadgeValeCliente();
    atualizarEstadoBotaoFinalizar();
  });

  function atualizarTroco() {
    const total = obterTotal();

    if (modoMisto) {
      const v1 = parseNumero(mistoValor1.value);
      const v2 = parseNumero(mistoValor2.value);
      const soma = v1 + v2;
      if (soma < total) {
        trocoBox.classList.add("is-erro");
        trocoBox.classList.remove("is-ok");
        trocoLabel.textContent = "Falta informar";
        trocoValor.textContent = formatarMoeda(total - soma);
      } else {
        trocoBox.classList.add("is-ok");
        trocoBox.classList.remove("is-erro");
        trocoLabel.textContent = soma > total ? "Troco (dinheiro)" : "Pagamento completo";
        trocoValor.textContent = formatarMoeda(soma - total);
      }
      return;
    }

    if (formaPagamento !== "dinheiro") {
      trocoBox.classList.remove("is-erro");
      trocoBox.classList.add("is-ok");
      trocoLabel.textContent = formaPagamento === "fiado"
        ? "Lançar no Fiado"
        : (formaPagamento === "vale_troca" ? "Usar Vale-troca" : "Pagamento exato");
      trocoValor.textContent = formatarMoeda(total);
      return;
    }

    const recebido = parseNumero(campoRecebido.value);
    if (!campoRecebido.value.trim()) {
      trocoBox.classList.remove("is-ok", "is-erro");
      trocoLabel.textContent = "Troco";
      trocoValor.textContent = formatarMoeda(0);
      return;
    }
    if (recebido < total) {
      trocoBox.classList.add("is-erro");
      trocoBox.classList.remove("is-ok");
      trocoLabel.textContent = "Valor insuficiente";
      trocoValor.textContent = formatarMoeda(total - recebido);
    } else {
      trocoBox.classList.add("is-ok");
      trocoBox.classList.remove("is-erro");
      trocoLabel.textContent = "Troco";
      trocoValor.textContent = formatarMoeda(recebido - total);
    }
  }

  campoRecebido.addEventListener("input", () => {
    atualizarTroco();
    atualizarEstadoBotaoFinalizar();
  });

  if (mistoValor1) {
    mistoValor1.addEventListener("input", () => {
      const restante = Math.max(0, obterTotal() - parseNumero(mistoValor1.value));
      mistoValor2.value = restante.toFixed(2).replace(".", ",");
      atualizarTroco();
      atualizarEstadoBotaoFinalizar();
    });
    mistoValor2.addEventListener("input", () => {
      atualizarTroco();
      atualizarEstadoBotaoFinalizar();
    });
    mistoForma1.addEventListener("change", atualizarEstadoBotaoFinalizar);
    mistoForma2.addEventListener("change", atualizarEstadoBotaoFinalizar);
  }

  if (btnToggleMisto) {
    btnToggleMisto.addEventListener("click", () => {
      modoMisto = !modoMisto;
      btnToggleMisto.setAttribute("aria-pressed", modoMisto ? "true" : "false");
      btnToggleMisto.classList.toggle("is-on", modoMisto);
      blocoSimples.style.display = modoMisto ? "none" : "block";
      blocoMisto.style.display = modoMisto ? "block" : "none";
      if (modoMisto && !mistoValor1.value) {
        const metade = obterTotal() / 2;
        mistoValor1.value = metade.toFixed(2).replace(".", ",");
        mistoValor2.value = Math.max(0, obterTotal() - metade).toFixed(2).replace(".", ",");
      }
      atualizarTroco();
      atualizarEstadoBotaoFinalizar();
    });
  }

  botoesPagamento.forEach((botao) => {
    botao.addEventListener("click", () => {
      botoesPagamento.forEach((b) => {
        b.classList.remove("is-active");
        b.setAttribute("aria-pressed", "false");
      });
      botao.classList.add("is-active");
      botao.setAttribute("aria-pressed", "true");
      formaPagamento = botao.getAttribute("data-forma");
      blocoDinheiro.style.display = formaPagamento === "dinheiro" ? "block" : "none";
      atualizarTroco();
      atualizarEstadoBotaoFinalizar();
    });
  });

  document.querySelectorAll(".cash-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.getAttribute("data-preset");
      const valor = preset === "exato" ? obterTotal() : parseFloat(preset);
      campoRecebido.value = valor.toFixed(2).replace(".", ",");
      atualizarTroco();
      atualizarEstadoBotaoFinalizar();
    });
  });

  function atualizarEstadoBotaoFinalizar() {
    let ok = carrinho.length > 0;
    if (btnSalvarOrc) btnSalvarOrc.disabled = !ok;

    const total = obterTotal();
    const temCliente = Boolean(selectCliente && selectCliente.value);

    if (ok && modoMisto) {
      const v1 = parseNumero(mistoValor1.value);
      const v2 = parseNumero(mistoValor2.value);
      const precisaCliente = ["fiado", "vale_troca"].includes(mistoForma1.value) || ["fiado", "vale_troca"].includes(mistoForma2.value);
      ok = v1 > 0 && v2 > 0 && (v1 + v2) + 0.001 >= total && (!precisaCliente || temCliente);
    } else if (ok && formaPagamento === "dinheiro") {
      ok = campoRecebido.value.trim() !== "" && parseNumero(campoRecebido.value) + 0.001 >= total;
    } else if (ok && (formaPagamento === "fiado" || formaPagamento === "vale_troca")) {
      ok = temCliente;
    }

    btnFinalizar.disabled = !ok;
  }

  // ------------------------------------------------------------------
  // Salvar Orçamento & Finalizar Venda
  // ------------------------------------------------------------------
  if (btnSalvarOrc) {
    btnSalvarOrc.addEventListener("click", async () => {
      if (carrinho.length === 0) return;
      btnSalvarOrc.disabled = true;
      const resp = await fetch("/orcamentos/salvar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          itens: carrinho.map((i) => ({
            produto_id: i.produto_id,
            quantidade: i.quantidade,
            desconto_item: i.desconto_item || 0,
          })),
          desconto: obterDesconto(),
          cliente_id: selectCliente && selectCliente.value ? Number(selectCliente.value) : null,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || data.erro) {
        window.Loja.toast(data.erro || "Erro ao salvar orçamento.", "erro");
        btnSalvarOrc.disabled = false;
        return;
      }
      window.Loja.toast(`Orçamento ${data.numero} salvo.`, "sucesso");
      resetarVenda();
    });
  }

  async function finalizarVenda() {
    if (btnFinalizar.disabled || carrinho.length === 0) return;

    btnFinalizar.disabled = true;
    btnFinalizar.textContent = "Processando...";

    const payload = {
      itens: carrinho.map((i) => ({
        produto_id: i.produto_id,
        quantidade: i.quantidade,
        desconto_item: i.desconto_item || 0,
      })),
      desconto: obterDesconto(),
      cliente_id: selectCliente && selectCliente.value ? Number(selectCliente.value) : null,
      orcamento_id: orcamentoIdAtivo,
      forma_pagamento: modoMisto ? "misto" : formaPagamento,
      valor_recebido: !modoMisto && formaPagamento === "dinheiro" ? parseNumero(campoRecebido.value) : null,
      pagamentos: modoMisto
        ? [
            { forma: mistoForma1.value, valor: parseNumero(mistoValor1.value) },
            { forma: mistoForma2.value, valor: parseNumero(mistoValor2.value) },
          ]
        : [],
    };

    try {
      const resposta = await fetch("/pdv/finalizar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const dados = await resposta.json();

      if (!resposta.ok || dados.erro) {
        window.Loja.toast(dados.erro || "Não foi possível concluir a venda.", "erro");
        btnFinalizar.textContent = "Finalizar venda (F4)";
        atualizarEstadoBotaoFinalizar();
        return;
      }

      exibirRecibo(dados.venda);
      resetarVenda();
    } catch (erro) {
      console.error(erro);
      window.Loja.toast("Erro de comunicação com o servidor.", "erro");
      btnFinalizar.textContent = "Finalizar venda (F4)";
      atualizarEstadoBotaoFinalizar();
    }
  }

  function exibirRecibo(venda) {
    const linhasItens = venda.itens
      .map(
        (item) => `
        <div class="receipt__row">
          <span>${formatarQtd(item.quantidade)}x ${escapeHtml(item.nome_produto)}</span>
          <span>${formatarMoeda(item.subtotal)}</span>
        </div>`
      )
      .join("");

    const linhasPgto = (venda.pagamentos || [])
      .map(
        (p) => `<div class="receipt__row"><span>${nomeFormaPagamento(p.forma)}</span><span>${formatarMoeda(p.valor)}</span></div>`
      )
      .join("");

    const linhaTroco =
      venda.troco && venda.troco > 0
        ? `<div class="receipt__row"><span>Valor recebido</span><span>${formatarMoeda(venda.valor_recebido)}</span></div>
           <div class="receipt__row"><span>Troco</span><span>${formatarMoeda(venda.troco)}</span></div>`
        : "";

    reciboConteudo.innerHTML = `
      <div class="receipt">
        <div class="receipt__header">
          <strong>${escapeHtml(lojaMeta.nome)}</strong>
          ${lojaMeta.doc ? `<div>Doc: ${escapeHtml(lojaMeta.doc)}</div>` : ""}
          ${lojaMeta.end ? `<div>${escapeHtml(lojaMeta.end)}</div>` : ""}
          ${lojaMeta.tel ? `<div>Tel: ${escapeHtml(lojaMeta.tel)}</div>` : ""}
        </div>
        <div class="receipt__divider"></div>
        <div class="receipt__row"><strong>Venda ${venda.numero}</strong><span>${venda.data_hora}</span></div>
        ${venda.cliente_nome ? `<div class="receipt__row"><span>Cliente</span><span>${escapeHtml(venda.cliente_nome)}</span></div>` : ""}
        <div class="receipt__divider"></div>
        ${linhasItens}
        <div class="receipt__divider"></div>
        <div class="receipt__row"><span>Subtotal</span><span>${formatarMoeda(venda.subtotal)}</span></div>
        <div class="receipt__row"><span>Desconto</span><span>-${formatarMoeda(venda.desconto)}</span></div>
        <div class="receipt__row receipt__total"><span>Total</span><span>${formatarMoeda(venda.total)}</span></div>
        <div class="receipt__divider"></div>
        ${linhasPgto}
        ${linhaTroco}
        <div class="receipt__footer">${escapeHtml(lojaMeta.msg)}</div>
      </div>
    `;

    if (btnWhatsapp) {
      const itensTxt = venda.itens.map((i) => `- ${formatarQtd(i.quantidade)}x ${i.nome_produto}: ${formatarMoeda(i.subtotal)}`).join("\n");
      const msg = `*${lojaMeta.nome}*\nComprovante ${venda.numero} (${venda.data_hora})\n\n${itensTxt}\n\n*Total: ${formatarMoeda(venda.total)}*\n${lojaMeta.msg}`;
      const fone = (venda.cliente_telefone || "").replace(/\D/g, "");
      btnWhatsapp.href = `${fone ? "https://wa.me/55" + fone : "https://wa.me/"}?text=${encodeURIComponent(msg)}`;
    }

    modalRecibo.classList.add("is-open");
  }

  function nomeFormaPagamento(forma) {
    return {
      dinheiro: "Dinheiro",
      pix: "Pix",
      debito: "Débito",
      credito: "Crédito",
      fiado: "Fiado / Prazo",
      vale_troca: "Vale-troca",
      misto: "Misto",
    }[forma] || forma;
  }

  function resetarVenda() {
    carrinho.length = 0;
    orcamentoIdAtivo = null;
    campoDesconto.value = "0";
    campoRecebido.value = "";
    if (mistoValor1) mistoValor1.value = "";
    if (mistoValor2) mistoValor2.value = "";
    if (selectCliente) selectCliente.value = "";
    atualizarBadgeValeCliente();
    renderizarCarrinho();
    btnFinalizar.textContent = "Finalizar venda (F4)";
    const abaAtiva = document.querySelector(".pdv-cat-tab.is-active");
    carregarGradeRapida(abaAtiva ? abaAtiva.getAttribute("data-categoria") || "" : "");
  }

  if (btnImprimirRecibo) btnImprimirRecibo.addEventListener("click", () => window.print());
  btnFinalizar.addEventListener("click", finalizarVenda);
  btnNovaVenda.addEventListener("click", () => {
    modalRecibo.classList.remove("is-open");
    campoBusca.focus();
  });

  const btnCameraPdv = document.getElementById("btn-pdv-camera");
  if (btnCameraPdv && window.Loja.abrirLeitorCodigo) {
    btnCameraPdv.addEventListener("click", () => {
      window.Loja.abrirLeitorCodigo((codigo) => {
        campoBusca.value = codigo;
        buscarProdutos(codigo, true);
      });
    });
  }

  // Captura global para leitor USB (HID) mesmo fora do campo de busca
  let usbBuffer = "";
  let usbUltimoTempo = 0;

  document.addEventListener("keydown", (evento) => {
    const dentroDeCampo = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);

    if (!dentroDeCampo) {
      const agora = Date.now();
      if (agora - usbUltimoTempo > 80) usbBuffer = "";
      usbUltimoTempo = agora;

      if (evento.key === "Enter" && usbBuffer.length >= 4) {
        evento.preventDefault();
        const codigo = usbBuffer;
        usbBuffer = "";
        buscarProdutos(codigo, true);
        return;
      }
      if (evento.key.length === 1 && !evento.ctrlKey && !evento.metaKey && !evento.altKey) {
        usbBuffer += evento.key;
      }
    }

    if (evento.key === "F2") {
      evento.preventDefault();
      campoBusca.focus();
      campoBusca.select();
    } else if (evento.key === "F4") {
      evento.preventDefault();
      finalizarVenda();
    } else if (evento.key === "Escape" && dentroDeCampo) {
      document.activeElement.blur();
    }
  });

  function escapeHtml(texto) {
    const div = document.createElement("div");
    div.textContent = texto ?? "";
    return div.innerHTML;
  }

  // Pré-carrega orçamento se vier de /orcamentos
  if (window.PDV_ORCAMENTO_INICIAL) {
    const orc = window.PDV_ORCAMENTO_INICIAL;
    orcamentoIdAtivo = orc.orcamento_id;
    if (orc.cliente_id && selectCliente) selectCliente.value = String(orc.cliente_id);
    if (orc.desconto) campoDesconto.value = String(orc.desconto).replace(".", ",");
    (orc.itens || []).forEach((it) => adicionarAoCarrinho(it, it.quantidade, it.desconto_item));
    atualizarBadgeValeCliente();
    window.Loja.toast(`Orçamento ${orc.numero} carregado no PDV.`, "info");
  } else {
    renderizarCarrinho();
  }
  campoBusca.focus();
})();
