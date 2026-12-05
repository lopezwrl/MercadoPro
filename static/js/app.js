/**
 * app.js
 * Comportamentos compartilhados:
 * - relógio no topo;
 * - alertas (flash messages);
 * - modais genéricos;
 * - toggles rápidos de tema claro/escuro e Modo Fácil (persistidos no backend);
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
      el.style.transition = "opacity 0.3s ease, transform 0.3s ease";
      el.style.opacity = "0";
      el.style.transform = "translateY(-6px)";
      setTimeout(() => el.remove(), 300);
    });
  }, 5000);

  // Toggles rápidos de acessibilidade e tema
  const root = document.documentElement;
  const btnAcessivel = document.getElementById("btn-modo-acessivel");
  const btnTema = document.getElementById("btn-tema-toggle");

  async function salvarPreferencia(payload) {
    try {
      await fetch("/admin/alternar-preferencia", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch (_) {
      // Ignora falha de rede silenciosamente; o estado visual já foi aplicado.
    }
  }

  if (btnAcessivel) {
    btnAcessivel.addEventListener("click", () => {
      const ativo = root.getAttribute("data-acessivel") === "true";
      const proximo = !ativo;
      root.setAttribute("data-acessivel", proximo ? "true" : "false");
      btnAcessivel.classList.toggle("is-on", proximo);
      btnAcessivel.setAttribute("aria-pressed", proximo ? "true" : "false");
      salvarPreferencia({ modo_acessivel: proximo });
    });
  }

  if (btnTema) {
    btnTema.addEventListener("click", () => {
      const atual = root.getAttribute("data-tema") || "auto";
      const ordem = { auto: "escuro", escuro: "claro", claro: "auto" };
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
      document.querySelectorAll(".modal-overlay.is-open").forEach((overlay) => {
        overlay.classList.remove("is-open");
      });
    }
  });

  window.Loja = window.Loja || {};

  window.Loja.formatarMoeda = function (valor) {
    const numero = Number(valor || 0);
    return numero.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  };

  window.Loja.debounce = function (fn, atraso) {
    let temporizador = null;
    return function (...args) {
      clearTimeout(temporizador);
      temporizador = setTimeout(() => fn.apply(this, args), atraso);
    };
  };
})();
