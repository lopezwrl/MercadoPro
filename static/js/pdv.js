/**
 * pdv.js
 * Lógica da tela de ponto de venda: busca de produtos, carrinho, cálculo de
 * totais/troco no navegador (para feedback instantâneo) e finalização da
 * venda. O SERVIDOR SEMPRE recalcula tudo antes de gravar — este arquivo
 * cuida apenas da experiência do operador.
 */

(function () {
  "use strict";

  const formatarMoeda = window.Loja.formatarMoeda;
  const debounce = window.Loja.debounce;

  // ------------------------------------------------------------------
  // Estado em memória do carrinho atual
  // ------------------------------------------------------------------
  const pdvApp = document.getElementById("pdv-app");
  const permitirSemEstoque = pdvApp ? pdvApp.dataset.semEstoque === "true" : false;
  const lojaMeta = pdvApp
    ? {
        nome: pdvApp.dataset.lojaNome || "Loja",
        doc: pdvApp.dataset.lojaDoc || "",
        tel: pdvApp.dataset.lojaTel || "",
        end: pdvApp.dataset.lojaEnd || "",
        msg: pdvApp.dataset.lojaMsg || "Obrigado pela preferência!",
      }
    : { nome: "Loja", doc: "", tel: "", end: "", msg: "Obrigado pela preferência!" };

  const carrinho = [];
  const primeiroPgto = document.querySelector(".payment-method.is-active");
  let formaPagamento = primeiroPgto ? primeiroPgto.getAttribute("data-forma") : "dinheiro";
  let indiceSelecionadoBusca = -1;
  let resultadosBusca = [];

  // ------------------------------------------------------------------
  // Elementos
  // ------------------------------------------------------------------
  const campoBusca = document.getElementById("campo-busca-produto");
  const listaResultados = document.getElementById("resultados-busca");
  const listaCarrinhoEl = document.getElementById("lista-carrinho");
  const carrinhoVazioEl = document.getElementById("carrinho-vazio");
  const contadorItensEl = document.getElementById("contador-itens");

  const campoDesconto = document.getElementById("campo-desconto");
  const elSubtotal = document.getElementById("valor-subtotal");
  const elTotal = document.getElementById("valor-total-destaque");

  const botoesPagamento = document.querySelectorAll(".payment-method");
  const blocoDinheiro = document.getElementById("bloco-dinheiro");
  const campoRecebido = document.getElementById("campo-valor-recebido");
  const trocoBox = document.getElementById("troco-box");
  const trocoLabel = document.getElementById("troco-label");
  const trocoValor = document.getElementById("troco-valor");

  const btnFinalizar = document.getElementById("btn-finalizar-venda");
  const modalRecibo = document.getElementById("modal-recibo");
  const reciboConteudo = document.getElementById("recibo-conteudo");
  const btnNovaVenda = document.getElementById("btn-nova-venda");
  const btnImprimirRecibo = document.getElementById("btn-imprimir-recibo");
  const gradeTiles = document.getElementById("pdv-tiles");
  const abasCategoria = document.querySelectorAll(".pdv-cat-tab");

  if (!campoBusca) return; // Segurança: script só roda na página do PDV.
  if (blocoDinheiro) {
    blocoDinheiro.style.display = formaPagamento === "dinheiro" ? "block" : "none";
  }

  // ------------------------------------------------------------------
  // Grade rápida de produtos por categoria
  // ------------------------------------------------------------------
  async function carregarGradeRapida(categoria) {
    if (!gradeTiles) return;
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
          return `
            <button type="button" class="pdv-tile" data-id="${p.id}" ${bloqueado ? "disabled" : ""}>
              <strong>${escapeHtml(p.nome)}</strong>
              <small>${escapeHtml(p.codigo)} · Est: ${p.estoque} ${escapeHtml(p.unidade)}</small>
              <span class="pdv-tile__price">${formatarMoeda(p.preco_venda)}</span>
            </button>
          `;
        })
        .join("");

      const mapa = new Map(produtos.map((p) => [p.id, p]));
      gradeTiles.querySelectorAll(".pdv-tile").forEach((btn) => {
        btn.addEventListener("click", () => {
          const prod = mapa.get(Number(btn.getAttribute("data-id")));
          if (prod) adicionarAoCarrinho(prod);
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
  // Busca de produtos
  // ------------------------------------------------------------------
  async function buscarProdutos(termo) {
    if (!termo || termo.trim().length === 0) {
      esconderResultados();
      return;
    }
    try {
      const resposta = await fetch(`/produtos/api/buscar?q=${encodeURIComponent(termo)}`);
      const dados = await resposta.json();
      resultadosBusca = dados;
      indiceSelecionadoBusca = -1;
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
              <span>Cód. ${escapeHtml(produto.codigo)} · Estoque: ${produto.estoque} ${escapeHtml(produto.unidade)}</span>
            </div>
            <div class="pdv-result-item__preco">${formatarMoeda(produto.preco_venda)}</div>
          </button>
        `;
      })
      .join("");

    listaResultados.classList.add("is-open");

    listaResultados.querySelectorAll(".pdv-result-item").forEach((el) => {
      el.addEventListener("click", () => {
        const indice = Number(el.getAttribute("data-indice"));
        selecionarProdutoDaBusca(indice);
      });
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

  campoBusca.addEventListener("input", debounce((e) => buscarProdutos(e.target.value), 220));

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
      if (itens.length > 0) {
        const alvo = indiceSelecionadoBusca >= 0 ? itens[indiceSelecionadoBusca] : itens[0];
        if (alvo) selecionarProdutoDaBusca(Number(alvo.getAttribute("data-indice")));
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
  // Carrinho
  // ------------------------------------------------------------------
  function adicionarAoCarrinho(produto) {
    const existente = carrinho.find((i) => i.produto_id === produto.id);
    if (existente) {
      if (!permitirSemEstoque && existente.quantidade + 1 > produto.estoque) {
        alert(`Estoque insuficiente. Disponível: ${produto.estoque} ${produto.unidade}.`);
        return;
      }
      existente.quantidade += 1;
    } else {
      carrinho.push({
        produto_id: produto.id,
        codigo: produto.codigo,
        nome: produto.nome,
        unidade: produto.unidade,
        preco_unitario: produto.preco_venda,
        estoque_disponivel: produto.estoque,
        quantidade: 1,
      });
    }
    renderizarCarrinho();
  }

  function alterarQuantidade(produtoId, delta) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    const novaQuantidade = item.quantidade + delta;
    if (novaQuantidade <= 0) {
      removerDoCarrinho(produtoId);
      return;
    }
    if (!permitirSemEstoque && novaQuantidade > item.estoque_disponivel) {
      alert(`Estoque insuficiente. Disponível: ${item.estoque_disponivel} ${item.unidade}.`);
      return;
    }
    item.quantidade = novaQuantidade;
    renderizarCarrinho();
  }

  function definirQuantidade(produtoId, valor) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    let quantidade = parseInt(valor, 10);
    if (isNaN(quantidade) || quantidade <= 0) quantidade = 1;
    if (!permitirSemEstoque && quantidade > item.estoque_disponivel) {
      quantidade = item.estoque_disponivel;
      alert(`Estoque insuficiente. Disponível: ${item.estoque_disponivel} ${item.unidade}.`);
    }
    item.quantidade = quantidade;
    renderizarCarrinho();
  }

  function removerDoCarrinho(produtoId) {
    const indice = carrinho.findIndex((i) => i.produto_id === produtoId);
    if (indice >= 0) carrinho.splice(indice, 1);
    renderizarCarrinho();
  }

  function renderizarCarrinho() {
    if (carrinho.length === 0) {
      listaCarrinhoEl.innerHTML = "";
      carrinhoVazioEl.style.display = "flex";
    } else {
      carrinhoVazioEl.style.display = "none";
      listaCarrinhoEl.innerHTML = carrinho
        .map(
          (item) => `
        <div class="cart-item" data-produto-id="${item.produto_id}">
          <div>
            <div class="cart-item__nome">${escapeHtml(item.nome)}</div>
            <div class="cart-item__codigo">Cód. ${escapeHtml(item.codigo)} · ${formatarMoeda(item.preco_unitario)} / ${escapeHtml(item.unidade)}</div>
          </div>
          <div class="qty-control">
            <button type="button" data-acao="menos" aria-label="Diminuir quantidade">−</button>
            <input type="text" inputmode="numeric" value="${item.quantidade}" data-acao="definir" aria-label="Quantidade de ${escapeHtml(item.nome)}">
            <button type="button" data-acao="mais" aria-label="Aumentar quantidade">+</button>
          </div>
          <div class="cart-item__preco">${formatarMoeda(item.preco_unitario)}</div>
          <div class="cart-item__subtotal">${formatarMoeda(item.preco_unitario * item.quantidade)}</div>
          <button type="button" class="cart-item__remove" data-acao="remover" aria-label="Remover ${escapeHtml(item.nome)}">&times;</button>
        </div>
      `
        )
        .join("");

      listaCarrinhoEl.querySelectorAll(".cart-item").forEach((linha) => {
        const produtoId = Number(linha.getAttribute("data-produto-id"));
        linha.querySelector('[data-acao="menos"]').addEventListener("click", () => alterarQuantidade(produtoId, -1));
        linha.querySelector('[data-acao="mais"]').addEventListener("click", () => alterarQuantidade(produtoId, 1));
        linha.querySelector('[data-acao="remover"]').addEventListener("click", () => removerDoCarrinho(produtoId));
        const inputQtd = linha.querySelector('[data-acao="definir"]');
        inputQtd.addEventListener("change", (e) => definirQuantidade(produtoId, e.target.value));
      });
    }

    contadorItensEl.textContent = carrinho.reduce((soma, i) => soma + i.quantidade, 0);
    atualizarTotais();
  }

  // ------------------------------------------------------------------
  // Totais e troco (recalculados no servidor antes de gravar a venda)
  // ------------------------------------------------------------------
  function obterSubtotal() {
    return carrinho.reduce((soma, item) => soma + item.preco_unitario * item.quantidade, 0);
  }

  function obterDesconto() {
    const valor = parseFloat((campoDesconto.value || "0").replace(",", "."));
    return isNaN(valor) || valor < 0 ? 0 : valor;
  }

  function obterTotal() {
    const total = obterSubtotal() - obterDesconto();
    return total > 0 ? total : 0;
  }

  function atualizarTotais() {
    const subtotal = obterSubtotal();
    elSubtotal.textContent = formatarMoeda(subtotal);
    elTotal.textContent = formatarMoeda(obterTotal());
    atualizarTroco();
    atualizarEstadoBotaoFinalizar();
  }

  campoDesconto.addEventListener("input", atualizarTotais);

  function atualizarTroco() {
    const total = obterTotal();

    if (formaPagamento !== "dinheiro") {
      trocoBox.classList.remove("is-erro");
      trocoBox.classList.add("is-ok");
      trocoLabel.textContent = "Pagamento sem troco";
      trocoValor.textContent = formatarMoeda(total);
      return;
    }

    const recebido = parseFloat((campoRecebido.value || "0").replace(",", "."));
    if (isNaN(recebido) || campoRecebido.value.trim() === "") {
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

  // ------------------------------------------------------------------
  // Forma de pagamento
  // ------------------------------------------------------------------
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
    let habilitado = carrinho.length > 0;
    if (habilitado && formaPagamento === "dinheiro") {
      const recebido = parseFloat((campoRecebido.value || "0").replace(",", "."));
      habilitado = !isNaN(recebido) && recebido >= obterTotal();
    }
    btnFinalizar.disabled = !habilitado;
  }

  // ------------------------------------------------------------------
  // Finalizar venda
  // ------------------------------------------------------------------
  async function finalizarVenda() {
    if (btnFinalizar.disabled || carrinho.length === 0) return;

    btnFinalizar.disabled = true;
    btnFinalizar.textContent = "Processando...";

    const payload = {
      itens: carrinho.map((i) => ({ produto_id: i.produto_id, quantidade: i.quantidade })),
      desconto: obterDesconto(),
      forma_pagamento: formaPagamento,
      valor_recebido: formaPagamento === "dinheiro" ? parseFloat((campoRecebido.value || "0").replace(",", ".")) : null,
    };

    try {
      const resposta = await fetch("/pdv/finalizar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const dados = await resposta.json();

      if (!resposta.ok || dados.erro) {
        alert(dados.erro || "Não foi possível concluir a venda.");
        btnFinalizar.textContent = "Finalizar venda (F4)";
        atualizarEstadoBotaoFinalizar();
        return;
      }

      exibirRecibo(dados.venda);
      resetarVenda();
    } catch (erro) {
      console.error(erro);
      alert("Erro de comunicação com o servidor. Tente novamente.");
      btnFinalizar.textContent = "Finalizar venda (F4)";
      atualizarEstadoBotaoFinalizar();
    }
  }

  function exibirRecibo(venda) {
    const linhasItens = venda.itens
      .map(
        (item) => `
        <div class="receipt__row">
          <span>${item.quantidade}x ${escapeHtml(item.nome_produto)}</span>
          <span>${formatarMoeda(item.subtotal)}</span>
        </div>`
      )
      .join("");

    const linhaTroco =
      venda.forma_pagamento === "dinheiro"
        ? `<div class="receipt__row"><span>Valor recebido</span><span>${formatarMoeda(venda.valor_recebido)}</span></div>
           <div class="receipt__row"><span>Troco</span><span>${formatarMoeda(venda.troco)}</span></div>`
        : "";

    const cabecalhoLoja = `
      <div class="receipt__header">
        <strong>${escapeHtml(lojaMeta.nome)}</strong>
        ${lojaMeta.doc ? `<div>Doc: ${escapeHtml(lojaMeta.doc)}</div>` : ""}
        ${lojaMeta.end ? `<div>${escapeHtml(lojaMeta.end)}</div>` : ""}
        ${lojaMeta.tel ? `<div>Tel: ${escapeHtml(lojaMeta.tel)}</div>` : ""}
      </div>
    `;

    reciboConteudo.innerHTML = `
      <div class="receipt">
        ${cabecalhoLoja}
        <div class="receipt__divider"></div>
        <div class="receipt__row"><strong>Venda ${venda.numero}</strong><span>${venda.data_hora}</span></div>
        <div class="receipt__divider"></div>
        ${linhasItens}
        <div class="receipt__divider"></div>
        <div class="receipt__row"><span>Subtotal</span><span>${formatarMoeda(venda.subtotal)}</span></div>
        <div class="receipt__row"><span>Desconto</span><span>-${formatarMoeda(venda.desconto)}</span></div>
        <div class="receipt__row receipt__total"><span>Total</span><span>${formatarMoeda(venda.total)}</span></div>
        <div class="receipt__divider"></div>
        <div class="receipt__row"><span>Pagamento</span><span>${nomeFormaPagamento(venda.forma_pagamento)}</span></div>
        ${linhaTroco}
        <div class="receipt__footer">${escapeHtml(lojaMeta.msg)}</div>
      </div>
    `;
    modalRecibo.classList.add("is-open");
  }

  if (btnImprimirRecibo) {
    btnImprimirRecibo.addEventListener("click", () => window.print());
  }

  function nomeFormaPagamento(forma) {
    return { dinheiro: "Dinheiro", pix: "Pix", debito: "Cartão de débito", credito: "Cartão de crédito" }[forma] || forma;
  }

  function resetarVenda() {
    carrinho.length = 0;
    campoDesconto.value = "0";
    campoRecebido.value = "";
    renderizarCarrinho();
    btnFinalizar.textContent = "Finalizar venda (F4)";
    const abaAtiva = document.querySelector(".pdv-cat-tab.is-active");
    carregarGradeRapida(abaAtiva ? abaAtiva.getAttribute("data-categoria") || "" : "");
  }

  btnFinalizar.addEventListener("click", finalizarVenda);
  btnNovaVenda.addEventListener("click", () => {
    modalRecibo.classList.remove("is-open");
    campoBusca.focus();
  });

  // ------------------------------------------------------------------
  // Atalhos de teclado globais
  // ------------------------------------------------------------------
  document.addEventListener("keydown", (evento) => {
    const dentroDeCampo = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);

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

  // Estado inicial
  renderizarCarrinho();
  campoBusca.focus();
})();
