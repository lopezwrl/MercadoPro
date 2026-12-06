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
      root.classList.add("is-animating-layout");
      setTimeout(() => root.classList.remove("is-animating-layout"), 480);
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

  // Efeito artistico de onda (ripple) ao clicar em botoes, abas e selects
  document.addEventListener("pointerdown", (e) => {
    const alvo = e.target.closest(".btn, .rail__link, .cfg-tab, .pdv-cat-tab, .payment-method, .pdv-tile, .pin-pad__btn, .swatch-btn, .cselect__trigger, .cselect__option");
    if (!alvo || alvo.disabled) return;
    const estilo = window.getComputedStyle(alvo);
    if (estilo.position === "static") alvo.style.position = "relative";
    if (estilo.overflow !== "hidden") alvo.style.overflow = "hidden";
    const rect = alvo.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const wave = document.createElement("span");
    wave.className = "ripple-wave";
    wave.style.width = `${size}px`;
    wave.style.height = `${size}px`;
    wave.style.left = `${e.clientX - rect.left - size / 2}px`;
    wave.style.top = `${e.clientY - rect.top - size / 2}px`;
    alvo.appendChild(wave);
    setTimeout(() => wave.remove(), 540);
  });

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

  // Preferências locais exclusivas do Operador (sem alterar configurações da loja)
  const btnAcessivelLocal = document.getElementById("btn-modo-acessivel-local");
  const btnTemaLocal = document.getElementById("btn-tema-local");
  if (btnAcessivelLocal || btnTemaLocal) {
    if (localStorage.getItem("acessivel_local") === "true") {
      root.setAttribute("data-acessivel", "true");
      if (btnAcessivelLocal) btnAcessivelLocal.classList.add("is-on");
    }
    const temaLocalSalvo = localStorage.getItem("tema_local");
    if (temaLocalSalvo) root.setAttribute("data-tema", temaLocalSalvo);
  }
  if (btnAcessivelLocal) {
    btnAcessivelLocal.addEventListener("click", () => {
      const prox = root.getAttribute("data-acessivel") !== "true";
      root.setAttribute("data-acessivel", prox ? "true" : "false");
      btnAcessivelLocal.classList.toggle("is-on", prox);
      localStorage.setItem("acessivel_local", prox ? "true" : "false");
    });
  }
  if (btnTemaLocal) {
    btnTemaLocal.addEventListener("click", () => {
      const atual = root.getAttribute("data-tema") || "claro";
      const prox = atual === "escuro" ? "claro" : "escuro";
      root.setAttribute("data-tema", prox);
      localStorage.setItem("tema_local", prox);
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
      if (typeof activeCustomSelect !== "undefined" && activeCustomSelect) {
        fecharSelectAtivo(false);
        return;
      }
      document.querySelectorAll(".modal-overlay.is-open").forEach((o) => o.classList.remove("is-open"));
      fecharDrawer();
    }
  });

  // Utilitários globais
  window.Loja = window.Loja || {};

  window.Loja.escapeHtml = function (texto) {
    const div = document.createElement("div");
    div.textContent = texto ?? "";
    return div.innerHTML;
  };

  // Proteção CSRF automática para formulários POST e chamadas fetch()
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  function garantirCsrfEmForm(form) {
    if (!csrfToken || (form.method || "GET").toUpperCase() !== "POST") return;
    if (!form.querySelector('input[name="_csrf_token"]')) {
      const hidden = document.createElement("input");
      hidden.type = "hidden";
      hidden.name = "_csrf_token";
      hidden.value = csrfToken;
      form.appendChild(hidden);
    }
  }
  document.querySelectorAll("form").forEach(garantirCsrfEmForm);
  document.addEventListener("submit", (e) => {
    if (e.target && e.target.tagName === "FORM") garantirCsrfEmForm(e.target);
  }, true);

  if (csrfToken && window.fetch) {
    const fetchOriginal = window.fetch.bind(window);
    window.fetch = function (input, init = {}) {
      const metodo = (init.method || "GET").toUpperCase();
      if (!["GET", "HEAD", "OPTIONS"].includes(metodo)) {
        const headers = new Headers(init.headers || {});
        if (!headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", csrfToken);
        init = Object.assign({}, init, { headers });
      }
      return fetchOriginal(input, init);
    };
  }

  window.Loja.beep = function (tipo = "ok") {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = tipo === "erro" ? 260 : 1040;
      gain.gain.value = 0.08;
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + (tipo === "erro" ? 0.16 : 0.07));
    } catch (_) {}
  };

  // Leitor de código de barras por câmera (BarcodeDetector nativo)
  let streamCamera = null;
  let rafCamera = null;
  const modalBarcode = document.getElementById("modal-leitor-barcode");
  const videoBarcode = document.getElementById("barcode-video");
  const statusBarcode = document.getElementById("barcode-status");
  const btnFecharBarcode = document.getElementById("btn-fechar-barcode");

  function pararCamera() {
    if (rafCamera) cancelAnimationFrame(rafCamera);
    rafCamera = null;
    if (streamCamera) {
      streamCamera.getTracks().forEach((t) => t.stop());
      streamCamera = null;
    }
    if (modalBarcode) modalBarcode.classList.remove("is-open");
  }
  if (btnFecharBarcode) btnFecharBarcode.addEventListener("click", pararCamera);

  window.Loja.abrirLeitorCodigo = async function (onDetectado) {
    if (!modalBarcode || !videoBarcode) return;
    if (!("BarcodeDetector" in window)) {
      window.Loja.toast("Câmera sem suporte a BarcodeDetector neste navegador. Use leitor USB ou digite o código.", "erro");
      return;
    }
    try {
      const detector = new window.BarcodeDetector({
        formats: ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "qr_code"],
      });
      streamCamera = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      videoBarcode.srcObject = streamCamera;
      modalBarcode.classList.add("is-open");
      if (statusBarcode) statusBarcode.textContent = "Aponte a câmera para o código de barras...";

      const lerQuadro = async () => {
        if (!streamCamera) return;
        try {
          const codigos = await detector.detect(videoBarcode);
          if (codigos && codigos.length > 0) {
            const valor = codigos[0].rawValue;
            window.Loja.beep("ok");
            pararCamera();
            if (typeof onDetectado === "function") onDetectado(valor);
            return;
          }
        } catch (_) {}
        rafCamera = requestAnimationFrame(lerQuadro);
      };
      rafCamera = requestAnimationFrame(lerQuadro);
    } catch (_) {
      pararCamera();
      window.Loja.toast("Não foi possível acessar a câmera.", "erro");
    }
  };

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
      const esc = window.Loja.escapeHtml;
      if (dados.telas && dados.telas.length) {
        secoes.push(`<div class="cmd-group"><strong>Telas</strong>${dados.telas.map((i) => `<a class="cmd-item" href="${esc(i.url)}"><span>${esc(i.titulo)}</span><small>${esc(i.sub)}</small></a>`).join("")}</div>`);
      }
      if (dados.produtos && dados.produtos.length) {
        secoes.push(`<div class="cmd-group"><strong>Produtos</strong>${dados.produtos.map((i) => `<a class="cmd-item" href="${esc(i.url)}"><span>${esc(i.titulo)}</span><small>${esc(i.sub)}</small></a>`).join("")}</div>`);
      }
      if (dados.clientes && dados.clientes.length) {
        secoes.push(`<div class="cmd-group"><strong>Clientes</strong>${dados.clientes.map((i) => `<a class="cmd-item" href="${esc(i.url)}"><span>${esc(i.titulo)}</span><small>${esc(i.sub)}</small></a>`).join("")}</div>`);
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

  // Select customizado animado para todos os <select>
  const CHEVRON_SVG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>';
  const CHECK_SVG = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>';
  const nativeSelectValDesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
  let activeCustomSelect = null;

  function fecharSelectAtivo(semAnimacao = false) {
    if (!activeCustomSelect) return;
    const ctrl = activeCustomSelect;
    activeCustomSelect = null;
    ctrl.fechar(semAnimacao);
  }

  function aprimorarSelect(select) {
    if (!select || select.multiple || select.hasAttribute("data-native") || select.dataset.cselectInit === "1") {
      return;
    }
    select.dataset.cselectInit = "1";
    select.tabIndex = -1;
    select.setAttribute("aria-hidden", "true");

    const wrapper = document.createElement("div");
    wrapper.className = "cselect";
    select.parentNode.insertBefore(wrapper, select);
    wrapper.appendChild(select);
    select.classList.add("cselect__native");

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "input cselect__trigger";
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.disabled = select.disabled;

    const labelSpan = document.createElement("span");
    labelSpan.className = "cselect__label";
    const chevronSpan = document.createElement("span");
    chevronSpan.className = "cselect__chevron";
    chevronSpan.innerHTML = CHEVRON_SVG;
    trigger.appendChild(labelSpan);
    trigger.appendChild(chevronSpan);
    wrapper.appendChild(trigger);

    const menu = document.createElement("div");
    menu.className = "cselect__menu";
    menu.setAttribute("role", "listbox");

    let aberto = false;
    let closeTimer = null;
    let focusedIdx = -1;
    let optionButtons = [];

    function syncVisual() {
      trigger.disabled = select.disabled;
      const opts = Array.from(select.options);
      const selOpt = select.selectedIndex >= 0 ? opts[select.selectedIndex] : opts[0];
      labelSpan.textContent = selOpt ? selOpt.textContent.trim() : "";

      optionButtons.forEach((btn, idx) => {
        const opt = opts[idx];
        const selecionado = Boolean(opt && opt.selected);
        btn.classList.toggle("is-selected", selecionado);
        btn.setAttribute("aria-selected", selecionado ? "true" : "false");
        btn.disabled = Boolean(opt && opt.disabled);
      });
    }

    function construirOpcoes() {
      menu.innerHTML = "";
      optionButtons = [];
      const opts = Array.from(select.options);
      opts.forEach((opt, idx) => {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "cselect__option";
        item.setAttribute("role", "option");
        item.style.setProperty("--i", String(Math.min(idx, 8)));
        item.dataset.value = opt.value;
        item.disabled = opt.disabled;

        const txt = document.createElement("span");
        txt.className = "cselect__opt-text";
        txt.textContent = opt.textContent.trim();

        const chk = document.createElement("span");
        chk.className = "cselect__check";
        chk.innerHTML = CHECK_SVG;

        item.appendChild(txt);
        item.appendChild(chk);

        item.addEventListener("click", (e) => {
          e.stopPropagation();
          if (opt.disabled) return;
          const mudou = select.value !== opt.value;
          nativeSelectValDesc.set.call(select, opt.value);
          syncVisual();
          fecharSelectAtivo(false);
          trigger.focus();
          if (mudou) {
            select.dispatchEvent(new Event("input", { bubbles: true }));
            select.dispatchEvent(new Event("change", { bubbles: true }));
          }
        });

        menu.appendChild(item);
        optionButtons.push(item);
      });
      syncVisual();
    }

    function posicionarMenu() {
      const rect = trigger.getBoundingClientRect();
      const espacoAbaixo = window.innerHeight - rect.bottom - 12;
      const espacoAcima = rect.top - 12;
      menu.style.minWidth = `${rect.width}px`;
      menu.style.maxWidth = `${Math.max(rect.width, 280)}px`;
      menu.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - rect.width - 8))}px`;

      const alturaMenu = Math.min(280, menu.scrollHeight || 220);
      const abrirAcima = espacoAbaixo < Math.min(alturaMenu, 170) && espacoAcima > espacoAbaixo;
      menu.classList.toggle("is-up", abrirAcima);
      if (abrirAcima) {
        menu.style.top = "auto";
        menu.style.bottom = `${window.innerHeight - rect.top + 6}px`;
        menu.style.maxHeight = `${Math.max(120, Math.min(280, espacoAcima))}px`;
      } else {
        menu.style.bottom = "auto";
        menu.style.top = `${rect.bottom + 6}px`;
        menu.style.maxHeight = `${Math.max(120, Math.min(280, espacoAbaixo))}px`;
      }
    }

    function destacarIndice(idx) {
      if (!optionButtons.length) return;
      const total = optionButtons.length;
      let tentativas = 0;
      let alvo = ((idx % total) + total) % total;
      while (optionButtons[alvo].disabled && tentativas < total) {
        alvo = (alvo + 1) % total;
        tentativas += 1;
      }
      if (optionButtons[alvo].disabled) return;
      focusedIdx = alvo;
      optionButtons.forEach((b, i) => b.classList.toggle("is-focused", i === focusedIdx));
      optionButtons[focusedIdx].scrollIntoView({ block: "nearest" });
    }

    function abrir() {
      if (select.disabled) return;
      if (activeCustomSelect && activeCustomSelect.select !== select) {
        fecharSelectAtivo(true);
      }
      clearTimeout(closeTimer);
      construirOpcoes();
      menu.classList.remove("is-closing");
      if (!menu.parentNode) document.body.appendChild(menu);
      posicionarMenu();
      aberto = true;
      wrapper.classList.add("is-open");
      trigger.setAttribute("aria-expanded", "true");
      focusedIdx = Math.max(0, select.selectedIndex);
      destacarIndice(focusedIdx);
      activeCustomSelect = ctrl;
    }

    function fechar(semAnimacao = false) {
      if (!aberto && !menu.parentNode) return;
      aberto = false;
      wrapper.classList.remove("is-open");
      trigger.setAttribute("aria-expanded", "false");
      clearTimeout(closeTimer);
      if (semAnimacao || !menu.parentNode) {
        menu.classList.remove("is-closing");
        if (menu.parentNode) menu.remove();
        return;
      }
      menu.classList.add("is-closing");
      closeTimer = setTimeout(() => {
        menu.classList.remove("is-closing");
        if (!aberto && menu.parentNode) menu.remove();
      }, 160);
    }

    const ctrl = { select, wrapper, trigger, menu, fechar, posicionarMenu };

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (aberto) {
        fecharSelectAtivo(false);
      } else {
        abrir();
      }
    });

    trigger.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (!aberto) abrir();
        else destacarIndice(focusedIdx + 1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (!aberto) abrir();
        else destacarIndice(focusedIdx - 1);
      } else if (e.key === "Enter" || e.key === " ") {
        if (aberto && focusedIdx >= 0 && optionButtons[focusedIdx]) {
          e.preventDefault();
          optionButtons[focusedIdx].click();
        } else if (!aberto && e.key === " ") {
          e.preventDefault();
          abrir();
        }
      } else if (e.key === "Escape" && aberto) {
        e.preventDefault();
        e.stopPropagation();
        fecharSelectAtivo(false);
      }
    });

    // Sincroniza alterações programáticas (select.value = 'x')
    if (nativeSelectValDesc && nativeSelectValDesc.configurable) {
      Object.defineProperty(select, "value", {
        configurable: true,
        get() {
          return nativeSelectValDesc.get.call(this);
        },
        set(novo) {
          nativeSelectValDesc.set.call(this, novo);
          syncVisual();
        },
      });
    }

    select.addEventListener("change", syncVisual);

    if (select.id) {
      document.querySelectorAll(`label[for="${CSS.escape(select.id)}"]`).forEach((lbl) => {
        lbl.addEventListener("click", (e) => {
          e.preventDefault();
          trigger.focus();
          if (!aberto) abrir();
        });
      });
    }

    if (select.form) {
      select.form.addEventListener("reset", () => setTimeout(syncVisual, 0));
    }

    const obs = new MutationObserver(() => construirOpcoes());
    obs.observe(select, { childList: true, attributes: true, characterData: true, subtree: true });

    construirOpcoes();
  }

  window.Loja.initSelects = function (escopo = document) {
    escopo.querySelectorAll("select").forEach(aprimorarSelect);
  };

  window.Loja.initSelects(document);

  document.addEventListener("pointerdown", (e) => {
    if (!activeCustomSelect) return;
    if (activeCustomSelect.wrapper.contains(e.target) || activeCustomSelect.menu.contains(e.target)) return;
    fecharSelectAtivo(false);
  });

  window.addEventListener("resize", () => fecharSelectAtivo(true));
  document.addEventListener("scroll", (e) => {
    if (!activeCustomSelect) return;
    if (e.target === activeCustomSelect.menu || activeCustomSelect.menu.contains(e.target)) return;
    fecharSelectAtivo(true);
  }, true);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/static/sw.js").catch(() => {});
  }
})();
