/* Оконный менеджер: перетаскивание, изменение размера, свернуть/развернуть/закрыть. */
(function () {
  "use strict";

  const layer = () => document.getElementById("windows");
  const desktopEl = () => document.getElementById("desktop");
  const windows = new Map(); // id -> entry
  let zCounter = 10;
  let seq = 0;
  const listeners = new Set();

  function notify() {
    listeners.forEach((fn) => fn(list()));
  }

  function list() {
    return [...windows.values()].sort((a, b) => a.order - b.order);
  }

  function setActive(entry) {
    windows.forEach((w) => {
      const isActive = w === entry;
      w.el.classList.toggle("inactive", !isActive);
    });
    if (entry) {
      entry.el.style.zIndex = ++zCounter;
      entry.minimized = false;
      entry.el.classList.remove("minimized");
      entry.order = ++seq;
    }
    notify();
  }

  function open(options) {
    // Если окно с таким id уже открыто — просто поднимаем его.
    if (options.singleton !== false && windows.has(options.id)) {
      const existing = windows.get(options.id);
      restore(options.id);
      setActive(existing);
      return existing;
    }

    const el = document.createElement("div");
    el.className = "window";
    const width = options.width || 720;
    const height = options.height || 480;
    const offset = (windows.size * 24) % 200;
    el.style.width = width + "px";
    el.style.height = height + "px";
    el.style.left = (options.x ?? 80 + offset) + "px";
    el.style.top = (options.y ?? 60 + offset) + "px";

    el.innerHTML = `
      <div class="window-titlebar">
        <div class="window-title"><span class="win-icon"></span><span class="win-title"></span></div>
        <div class="window-controls">
          <button class="btn-min" title="Свернуть">—</button>
          <button class="btn-max" title="Развернуть">▢</button>
          <button class="btn-close close" title="Закрыть">✕</button>
        </div>
      </div>
      <div class="window-body"></div>
      <div class="window-resize"></div>`;

    el.querySelector(".win-icon").textContent = options.icon || "";
    el.querySelector(".win-title").textContent = options.title || "Окно";

    const entry = {
      id: options.id,
      title: options.title || "Окно",
      icon: options.icon || "",
      el,
      body: el.querySelector(".window-body"),
      minimized: false,
      maximized: false,
      order: 0,
      restoreRect: null,
      onClose: options.onClose,
    };
    windows.set(options.id, entry);
    layer().appendChild(el);
    el.style.pointerEvents = "auto";

    el.addEventListener("mousedown", () => setActive(entry));
    el.querySelector(".btn-min").addEventListener("click", (e) => { e.stopPropagation(); minimize(entry.id); });
    el.querySelector(".btn-max").addEventListener("click", (e) => { e.stopPropagation(); toggleMaximize(entry.id); });
    el.querySelector(".btn-close").addEventListener("click", (e) => { e.stopPropagation(); close(entry.id); });
    el.querySelector(".window-titlebar").addEventListener("dblclick", () => toggleMaximize(entry.id));

    makeDraggable(entry);
    makeResizable(entry);

    if (typeof options.render === "function") {
      options.render(entry.body, entry);
    }
    setActive(entry);
    return entry;
  }

  function makeDraggable(entry) {
    const bar = entry.el.querySelector(".window-titlebar");
    bar.addEventListener("mousedown", (e) => {
      if (e.target.closest(".window-controls") || entry.maximized || e.button !== 0) return;
      const startX = e.clientX, startY = e.clientY;
      const left = entry.el.offsetLeft, top = entry.el.offsetTop;
      const move = (ev) => {
        entry.el.style.left = Math.max(-entry.el.offsetWidth + 80, left + ev.clientX - startX) + "px";
        entry.el.style.top = Math.max(0, top + ev.clientY - startY) + "px";
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
      e.preventDefault();
    });
  }

  function makeResizable(entry) {
    const handle = entry.el.querySelector(".window-resize");
    handle.addEventListener("mousedown", (e) => {
      if (entry.maximized) return;
      e.stopPropagation();
      e.preventDefault();
      const startX = e.clientX, startY = e.clientY;
      const w = entry.el.offsetWidth, h = entry.el.offsetHeight;
      const move = (ev) => {
        entry.el.style.width = Math.max(300, w + ev.clientX - startX) + "px";
        entry.el.style.height = Math.max(200, h + ev.clientY - startY) + "px";
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
  }

  function minimize(id) {
    const entry = windows.get(id);
    if (!entry) return;
    entry.minimized = true;
    entry.el.classList.add("minimized");
    entry.el.classList.add("inactive");
    notify();
  }

  function restore(id) {
    const entry = windows.get(id);
    if (!entry) return;
    entry.minimized = false;
    entry.el.classList.remove("minimized");
    setActive(entry);
  }

  function toggleMaximize(id) {
    const entry = windows.get(id);
    if (!entry) return;
    const el = entry.el;
    if (entry.maximized) {
      const r = entry.restoreRect;
      el.classList.remove("maximized");
      Object.assign(el.style, { left: r.left, top: r.top, width: r.width, height: r.height });
      entry.maximized = false;
    } else {
      entry.restoreRect = { left: el.style.left, top: el.style.top, width: el.style.width, height: el.style.height };
      el.classList.add("maximized");
      Object.assign(el.style, { left: "0px", top: "0px", width: "100%", height: "100%" });
      entry.maximized = true;
    }
    el.querySelector(".btn-max").textContent = entry.maximized ? "❐" : "▢";
    setActive(entry);
  }

  function close(id) {
    const entry = windows.get(id);
    if (!entry) return;
    if (typeof entry.onClose === "function" && entry.onClose(entry) === false) return false;
    entry.el.remove();
    windows.delete(id);
    notify();
    return true;
  }

  function toggleFromTaskbar(id) {
    const entry = windows.get(id);
    if (!entry) return;
    if (entry.minimized) {
      restore(id);
    } else if (entry.el.classList.contains("inactive")) {
      setActive(entry);
    } else {
      minimize(id);
    }
  }

  function minimizeAll() {
    windows.forEach((w) => minimize(w.id));
  }

  window.WM = {
    open,
    close,
    minimize,
    restore,
    toggleMaximize,
    toggleFromTaskbar,
    minimizeAll,
    list,
    has: (id) => windows.has(id),
    onChange(fn) { listeners.add(fn); },
    desktopEl,
  };
})();
