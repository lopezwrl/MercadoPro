/**
 * app.js
 * Comportamentos compartilhados:
 * - relógio no topo;
 * - alertas, toasts e modal de confirmação (substituindo alert/confirm nativos);
 * - rail retrátil e gaveta mobile;
 * - toggles rápidos de tema claro/escuro e Modo Fácil;
 * - utilitários monetários e debounce.
 */
(function () {
  "use strict";

  function atualizarRelogio() {
    const el = document.getElementById("relogio");
    if (!el) return;
    const agora = new Date();
    const data = agora.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "short" });
    const hora = agora.toLocaleTimeString("pt-BR");
    el.textContent = `${data} · ${hora}`;
  }
  atualizarRelogio();
  setInterval(atualizarRelogio, 1000);

  document.querySelectorAll(".alert__fechar").forEach((botao) => {
    botao.addEventListener("click", () => {
      const alerta = botao.closest(".alert");
      if (alerta) alerta.remove();
    });
  });

  setTimeout(() => {
    document.querySelectorAll(".alert--sucesso").forEach((el) => {
      el.style.transition = "opacity 0.28s ease, transform 0.28s ease";
      el.style.opacity = "0";
      el.style.transform = "translateY(-6px)";
      setTimeout(() => el.remove(), 280);
    });
  }, 4500);

  const root = document.documentElement;
  const btnAcessivel = document.getElementById("btn-modo-acessivel");
  const btnTema = document.getElementById("btn-tema-toggle");
  const btnRail = document.getElementById("btn-rail-toggle");

  if (btnRail) {
    btnRail.addEventListener("click", () => {
      const compacta = root.getAttribute("data-rail") === "compacta";
      if (compacta) {
        root.removeAttribute("data-rail");
        localStorage.setItem("rail_compacta", "false");
      } else {
        root.setAttribute("data-rail", "compacta");
        localStorage.setItem("rail_compacta", "true");
      }
    });
  }

  // Gaveta mobile "Mais"
  const btnMais = document.getElementById("btn-mobile-mais");
  const drawer = document.getElementById("mobile-drawer");
  const btnFecharDrawer = document.getElementById("btn-fechar-drawer");

  function fecharDrawer() {
    if (!drawer) return;
    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    if (btnMais) btnMais.setAttribute("aria-expanded", "false");
  }

  if (btnMais && drawer) {
    btnMais.addEventListener("click", () => {
      const aberto = drawer.classList.contains("is-open");
      if (aberto) {
        fecharDrawer();
      } else {
        drawer.classList.add("is-open");
        drawer.setAttribute("aria-hidden", "false");
        btnMais.setAttribute("aria-expanded", "true");
      }
    });
    drawer.addEventListener("click", (e) => {
      if (e.target === drawer) fecharDrawer();
    });
  }
  if (btnFecharDrawer) btnFecharDrawer.addEventListener("click", fecharDrawer);

  async function salvarPreferencia(payload) {
    try {
      await fetch("/admin/alternar-preferencia", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch (_) {}
  }

  if (btnAcessivel) {
    btnAcessivel.addEventListener("click", () => {
      const proximo = root.getAttribute("data-acessivel") !== "true";
      root.setAttribute("data-acessivel", proximo ? "true" : "false");
      btnAcessivel.classList.toggle("is-on", proximo);
      btnAcessivel.setAttribute("aria-pressed", proximo ? "true" : "false");
      salvarPreferencia({ modo_acessivel: proximo });
    });
  }

  if (btnTema) {
    btnTema.addEventListener("click", () => {
      const atual = root.getAttribute("data-tema") || "claro";
      const ordem = { claro: "escuro", escuro: "auto", auto: "claro" };
      const proximo = ordem[atual] || "escuro";
      root.setAttribute("data-tema", proximo);
      btnTema.title = `Tema: ${proximo}`;
      salvarPreferencia({ tema_escuro: proximo });
    });
  }

  // Modais genéricos
  document.querySelectorAll("[data-modal-open]").forEach((gatilho) => {
    gatilho.addEventListener("click", () => {
      const alvo = document.getElementById(gatilho.getAttribute("data-modal-open"));
      if (alvo) alvo.classList.add("is-open");
    });
  });

  document.querySelectorAll(".modal-overlay").forEach((overlay) => {
    overlay.addEventListener("click", (evento) => {
      if (evento.target === overlay) overlay.classList.remove("is-open");
    });
    overlay.querySelectorAll("[data-modal-close]").forEach((botao) => {
      botao.addEventListener("click", () => overlay.classList.remove("is-open"));
    });
  });

  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") {
      document.querySelectorAll(".modal-overlay.is-open").forEach((o) => o.classList.remove("is-open"));
      fecharDrawer();
    }
  });

  // Utilitários globais
  window.Loja = window.Loja || {};

  window.Loja.formatarMoeda = function (valor) {
    return Number(valor || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  };

  window.Loja.debounce = function (fn, atraso) {
    let temporizador = null;
    return function (...args) {
      clearTimeout(temporizador);
      temporizador = setTimeout(() => fn.apply(this, args), atraso);
    };
  };

  window.Loja.toast = function (mensagem, tipo = "info") {
    const stack = document.getElementById("toast-stack");
    if (!stack) return;
    const toast = document.createElement("div");
    toast.className = `toast toast--${tipo}`;
    toast.textContent = mensagem;
    stack.appendChild(toast);
    setTimeout(() => {
      toast.classList.add("is-leaving");
      setTimeout(() => toast.remove(), 220);
    }, 2800);
  };

  // Modal de confirmação elegante substituindo confirm()
  const modalConfirm = document.getElementById("modal-confirmacao");
  const confirmTitulo = document.getElementById("confirm-titulo");
  const confirmMsg = document.getElementById("confirm-mensagem");
  const confirmBtn = document.getElementById("confirm-acao-btn");
  let confirmCallback = null;

  window.Loja.confirmar = function (titulo, mensagem, onConfirm) {
    if (!modalConfirm) {
      if (window.confirm(mensagem)) onConfirm();
      return;
    }
    confirmTitulo.textContent = titulo || "Confirmar ação";
    confirmMsg.textContent = mensagem || "";
    confirmCallback = onConfirm;
    modalConfirm.classList.add("is-open");
  };

  if (confirmBtn) {
    confirmBtn.addEventListener("click", () => {
      modalConfirm.classList.remove("is-open");
      if (typeof confirmCallback === "function") {
        const fn = confirmCallback;
        confirmCallback = null;
        fn();
      }
    });
  }

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.confirmado === "true") return;
      e.preventDefault();
      const titulo = form.getAttribute("data-confirm-title") || "Confirmar";
      const msg = form.getAttribute("data-confirm");
      window.Loja.confirmar(titulo, msg, () => {
        form.dataset.confirmado = "true";
        form.submit();
      });
    });
  });

  // Busca global Ctrl+K
  const modalCmd = document.getElementById("modal-busca-global");
  const cmdInput = document.getElementById("cmd-input");
  const cmdResultados = document.getElementById("cmd-resultados");
  const btnCmdOpen = document.getElementById("btn-cmd-open");

  async function carregarBuscaGlobal(termo) {
    if (!cmdResultados) return;
    try {
      const resp = await fetch(`/api/busca-global?q=${encodeURIComponent(termo || "")}`);
      const dados = await resp.json();
      const secoes = [];
      if (dados.telas && dados.telas.length) {
        secoes.push(`<div class="cmd-group"><strong>Telas</strong>${dados.telas.map((i) => `<a class="cmd-item" href="${i.url}"><span>${i.titulo}</span><small>${i.sub}</small></a>`).join("")}</div>`);
      }
      if (dados.produtos && dados.produtos.length) {
        secoes.push(`<div class="cmd-group"><strong>Produtos</strong>${dados.produtos.map((i) => `<a class="cmd-item" href="${i.url}"><span>${i.titulo}</span><small>${i.sub}</small></a>`).join("")}</div>`);
      }
      if (dados.clientes && dados.clientes.length) {
        secoes.push(`<div class="cmd-group"><strong>Clientes</strong>${dados.clientes.map((i) => `<a class="cmd-item" href="${i.url}"><span>${i.titulo}</span><small>${i.sub}</small></a>`).join("")}</div>`);
      }
      cmdResultados.innerHTML = secoes.length ? secoes.join("") : `<div class="table-empty">Nenhum resultado encontrado.</div>`;
    } catch (_) {}
  }

  function abrirCmd() {
    if (!modalCmd) return;
    modalCmd.classList.add("is-open");
    if (cmdInput) {
      cmdInput.value = "";
      cmdInput.focus();
    }
    carregarBuscaGlobal("");
  }

  if (btnCmdOpen) btnCmdOpen.addEventListener("click", abrirCmd);
  if (cmdInput) {
    cmdInput.addEventListener("input", window.Loja.debounce((e) => carregarBuscaGlobal(e.target.value), 160));
  }
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      abrirCmd();
    }
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/static/sw.js").catch(() => {});
  }
})();
