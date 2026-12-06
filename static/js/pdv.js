/**
 * pdv.js
 * Ponto de Venda: busca, bipagem contínua por código, catálogo rápido por categoria,
 * pagamento simples ou misto, fiado com cliente, cálculo de troco e cupom/WhatsApp.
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
  const modalRecibo = document.getElementById("modal-recibo");
  const reciboConteudo = document.getElementById("recibo-conteudo");
  const btnNovaVenda = document.getElementById("btn-nova-venda");
  const btnImprimirRecibo = document.getElementById("btn-imprimir-recibo");
  const btnWhatsapp = document.getElementById("btn-whatsapp-recibo");
  const gradeTiles = document.getElementById("pdv-tiles");
  const abasCategoria = document.querySelectorAll(".pdv-cat-tab");

  if (blocoDinheiro) {
    blocoDinheiro.style.display = formaPagamento === "dinheiro" ? "block" : "none";
  }

  function parseNumero(str) {
    const val = parseFloat(String(str || "0").replace(",", "."));
    return isNaN(val) ? 0 : val;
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
          const baixo = p.estoque_baixo && p.estoque > 0;
          return `
            <button type="button" class="pdv-tile ${baixo ? "is-low" : ""}" data-id="${p.id}" ${bloqueado ? "disabled" : ""}>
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
          window.Loja.toast(`Bipado: ${exato.nome}`, "sucesso");
          campoBusca.value = "";
          esconderResultados();
          campoBusca.focus();
          return;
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
              <span>Cód. ${escapeHtml(produto.codigo)} · Estoque: ${produto.estoque} ${escapeHtml(produto.unidade)}</span>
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
  // Carrinho
  // ------------------------------------------------------------------
  function adicionarAoCarrinho(produto) {
    const existente = carrinho.find((i) => i.produto_id === produto.id);
    if (existente) {
      if (!permitirSemEstoque && existente.quantidade + 1 > produto.estoque) {
        window.Loja.toast(`Estoque insuficiente. Disponível: ${produto.estoque} ${produto.unidade}.`, "erro");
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
    const nova = item.quantidade + delta;
    if (nova <= 0) {
      removerDoCarrinho(produtoId);
      return;
    }
    if (!permitirSemEstoque && nova > item.estoque_disponivel) {
      window.Loja.toast(`Estoque insuficiente. Disponível: ${item.estoque_disponivel} ${item.unidade}.`, "erro");
      return;
    }
    item.quantidade = nova;
    renderizarCarrinho();
  }

  function definirQuantidade(produtoId, valor) {
    const item = carrinho.find((i) => i.produto_id === produtoId);
    if (!item) return;
    let qtd = parseInt(valor, 10);
    if (isNaN(qtd) || qtd <= 0) qtd = 1;
    if (!permitirSemEstoque && qtd > item.estoque_disponivel) {
      qtd = item.estoque_disponivel;
      window.Loja.toast(`Estoque insuficiente. Disponível: ${item.estoque_disponivel} ${item.unidade}.`, "erro");
    }
    item.quantidade = qtd;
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
        </div>`
        )
        .join("");

      listaCarrinhoEl.querySelectorAll(".cart-item").forEach((linha) => {
        const pid = Number(linha.getAttribute("data-produto-id"));
        linha.querySelector('[data-acao="menos"]').addEventListener("click", () => alterarQuantidade(pid, -1));
        linha.querySelector('[data-acao="mais"]').addEventListener("click", () => alterarQuantidade(pid, 1));
        linha.querySelector('[data-acao="remover"]').addEventListener("click", () => removerDoCarrinho(pid));
        linha.querySelector('[data-acao="definir"]').addEventListener("change", (e) => definirQuantidade(pid, e.target.value));
      });
    }

    contadorItensEl.textContent = carrinho.reduce((s, i) => s + i.quantidade, 0);
    atualizarTotais();
  }

  // ------------------------------------------------------------------
  // Totais, pagamento simples/misto e troco
  // ------------------------------------------------------------------
  function obterSubtotal() {
    return carrinho.reduce((s, item) => s + item.preco_unitario * item.quantidade, 0);
  }
  function obterDesconto() {
    const v = parseNumero(campoDesconto.value);
    return v < 0 ? 0 : v;
  }
  function obterTotal() {
    return Math.max(0, obterSubtotal() - obterDesconto());
  }

  function atualizarTotais() {
    elSubtotal.textContent = formatarMoeda(obterSubtotal());
    elTotal.textContent = formatarMoeda(obterTotal());
    atualizarTroco();
    atualizarEstadoBotaoFinalizar();
  }

  campoDesconto.addEventListener("input", atualizarTotais);
  selectCliente.addEventListener("change", atualizarEstadoBotaoFinalizar);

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
      trocoLabel.textContent = formaPagamento === "fiado" ? "Lançar no Fiado" : "Pagamento exato";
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
        const metade = (obterTotal() / 2);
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
    const total = obterTotal();
    const temCliente = Boolean(selectCliente && selectCliente.value);

    if (ok && modoMisto) {
      const v1 = parseNumero(mistoValor1.value);
      const v2 = parseNumero(mistoValor2.value);
      const usaFiado = mistoForma1.value === "fiado" || mistoForma2.value === "fiado";
      ok = v1 > 0 && v2 > 0 && (v1 + v2) + 0.001 >= total && (!usaFiado || temCliente);
    } else if (ok && formaPagamento === "dinheiro") {
      ok = campoRecebido.value.trim() !== "" && parseNumero(campoRecebido.value) + 0.001 >= total;
    } else if (ok && formaPagamento === "fiado") {
      ok = temCliente;
    }

    btnFinalizar.disabled = !ok;
  }

  // ------------------------------------------------------------------
  // Finalizar venda e recibo + WhatsApp
  // ------------------------------------------------------------------
  async function finalizarVenda() {
    if (btnFinalizar.disabled || carrinho.length === 0) return;

    btnFinalizar.disabled = true;
    btnFinalizar.textContent = "Processando...";

    const payload = {
      itens: carrinho.map((i) => ({ produto_id: i.produto_id, quantidade: i.quantidade })),
      desconto: obterDesconto(),
      cliente_id: selectCliente && selectCliente.value ? Number(selectCliente.value) : null,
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
          <span>${item.quantidade}x ${escapeHtml(item.nome_produto)}</span>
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
      const itensTxt = venda.itens.map((i) => `- ${i.quantidade}x ${i.nome_produto}: ${formatarMoeda(i.subtotal)}`).join("\n");
      const msg = `*${lojaMeta.nome}*\nComprovante ${venda.numero} (${venda.data_hora})\n\n${itensTxt}\n\n*Total: ${formatarMoeda(venda.total)}*\n${lojaMeta.msg}`;
      const fone = (venda.cliente_telefone || "").replace(/\D/g, "");
      const prefixo = fone ? `https://wa.me/55${fone}` : "https://wa.me/";
      btnWhatsapp.href = `${prefixo}?text=${encodeURIComponent(msg)}`;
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
      misto: "Misto",
    }[forma] || forma;
  }

  function resetarVenda() {
    carrinho.length = 0;
    campoDesconto.value = "0";
    campoRecebido.value = "";
    if (mistoValor1) mistoValor1.value = "";
    if (mistoValor2) mistoValor2.value = "";
    if (selectCliente) selectCliente.value = "";
    renderizarCarrinho();
    btnFinalizar.textContent = "Finalizar venda (F4)";
    const abaAtiva = document.querySelector(".pdv-cat-tab.is-active");
    carregarGradeRapida(abaAtiva ? abaAtiva.getAttribute("data-categoria") || "" : "");
  }

  if (btnImprimirRecibo) {
    btnImprimirRecibo.addEventListener("click", () => window.print());
  }
  btnFinalizar.addEventListener("click", finalizarVenda);
  btnNovaVenda.addEventListener("click", () => {
    modalRecibo.classList.remove("is-open");
    campoBusca.focus();
  });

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

  renderizarCarrinho();
  campoBusca.focus();
})();
