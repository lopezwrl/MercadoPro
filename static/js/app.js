/**
 * app.js
 * Comportamentos compartilhados por todas as telas do sistema:
 * - relógio no topo;
 * - fechamento de mensagens de alerta (flash messages);
 * - abertura/fechamento de modais genéricos (data-modal-*);
 * - máscara simples de campos monetários.
 */

(function () {
  "use strict";

  // ------------------------------------------------------------------
  // Relógio da barra superior
  // ------------------------------------------------------------------
  function atualizarRelogio() {
    const el = document.getElementById("relogio");
    if (!el) return;
    const agora = new Date();
    const data = agora.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
    const hora = agora.toLocaleTimeString("pt-BR");
    el.textContent = `${data} · ${hora}`;
  }
  atualizarRelogio();
  setInterval(atualizarRelogio, 1000);

  // ------------------------------------------------------------------
  // Mensagens de alerta (flash messages): fecham ao clicar e somem sozinhas
  // ------------------------------------------------------------------
  document.querySelectorAll(".alert__fechar").forEach((botao) => {
    botao.addEventListener("click", () => {
      const alerta = botao.closest(".alert");
      if (alerta) alerta.remove();
    });
  });

  setTimeout(() => {
    document.querySelectorAll(".alert--sucesso").forEach((el) => {
      el.style.transition = "opacity 0.3s ease";
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 300);
    });
  }, 5000);

  // ------------------------------------------------------------------
  // Modais genéricos: [data-modal-open="id"] abre, [data-modal-close] fecha
  // ------------------------------------------------------------------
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

  // ------------------------------------------------------------------
  // Utilitários globais (usados também pelo pdv.js)
  // ------------------------------------------------------------------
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
