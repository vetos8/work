/* Загрузка рабочего стола: иконки, меню «Пуск», панель задач, контекстное меню. */
(function () {
  "use strict";
  const { http, esc, toast } = window.WebOS;
  const WM = window.WM;
  const APPS = window.APPS;

  const state = {
    user: null,
    is_admin: false,
    wallpaper: "",
    wallpaper_id: "",
    builtin_wallpapers: [],
    icon_positions: {},
    system: {},
  };

  const $ = (id) => document.getElementById(id);
  const desktop = $("desktop");

  function wallpaperUrl(id) {
    const found = state.builtin_wallpapers.find((w) => w.id === id);
    return found ? found.url : state.wallpaper;
  }

  function applyWallpaper() {
    desktop.style.backgroundImage = state.wallpaper ? `url('${state.wallpaper}')` : "";
  }

  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    state.user.theme = theme;
  }

  function refreshUser() {
    $("start-username").textContent = state.user.username;
    $("tray-user").textContent = "👤 " + state.user.username;
    const avatarHtml = state.user.avatar ? `<img src="/api/profile/avatar?v=${Date.now()}" alt="">` : "👤";
    $("start-avatar").innerHTML = avatarHtml;
  }

  // ---------- Иконки ----------
  let saveTimer = null;
  function scheduleLayoutSave() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      http.put("/api/desktop/layout", { positions: state.icon_positions }).catch(() => toast("Не удалось сохранить расположение", true));
    }, 400);
  }

  function visibleApps() {
    return Object.entries(APPS).filter(([, app]) => !app.adminOnly || state.is_admin);
  }

  function renderIcons() {
    const container = $("icons");
    container.innerHTML = "";
    visibleApps().forEach(([id, app], index) => {
      const pos = state.icon_positions[id] || { x: 16, y: 16 + index * 100 };
      const el = document.createElement("div");
      el.className = "icon";
      el.dataset.app = id;
      el.style.left = pos.x + "px";
      el.style.top = pos.y + "px";
      el.innerHTML = `<div class="glyph">${app.glyph}</div><div class="label">${esc(app.title)}</div>`;
      container.appendChild(el);
      makeIconDraggable(el, id);
    });
  }

  function selectIcon(el) {
    document.querySelectorAll(".icon.selected").forEach((i) => i.classList.remove("selected"));
    if (el) el.classList.add("selected");
  }

  function makeIconDraggable(el, id) {
    let moved = false;
    el.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      selectIcon(el);
      const sx = e.clientX, sy = e.clientY, ox = el.offsetLeft, oy = el.offsetTop;
      moved = false;
      const move = (ev) => {
        const dx = ev.clientX - sx, dy = ev.clientY - sy;
        if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
        if (!moved) return;
        el.style.left = Math.max(0, ox + dx) + "px";
        el.style.top = Math.max(0, oy + dy) + "px";
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
        if (moved) {
          state.icon_positions[id] = { x: el.offsetLeft, y: el.offsetTop };
          scheduleLayoutSave();
        }
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
    el.addEventListener("dblclick", () => openApp(id));
  }

  // ---------- Приложения ----------
  function openApp(id) {
    const app = APPS[id];
    if (!app) return;
    if (app.adminOnly && !state.is_admin) return toast("Доступ только для администраторов", true);
    hideMenus();
    WM.open({
      id,
      title: app.title,
      icon: app.glyph,
      width: app.width,
      height: app.height,
      render: (body, entry) => {
        app.render(body, entry, ctx);
      },
    });
  }

  const ctx = {
    state,
    wallpaperUrl,
    applyWallpaper,
    setTheme,
    refreshUser,
  };

  // ---------- Меню «Пуск» ----------
  function renderStartApps() {
    $("start-apps").innerHTML = visibleApps().map(([id, app]) => `
      <button class="tile" data-app="${id}" style="background:${app.color}">
        <span class="tile-glyph">${app.glyph}</span><span>${esc(app.title)}</span>
      </button>`).join("");
  }

  function toggleStart(force) {
    const menu = $("start-menu");
    const show = force ?? menu.hidden;
    menu.hidden = !show;
    $("start-button").classList.toggle("open", show);
  }

  $("start-menu").addEventListener("click", async (e) => {
    const tile = e.target.closest("[data-app]");
    if (tile) return openApp(tile.dataset.app);
    const btn = e.target.closest("[data-action]");
    if (btn && btn.dataset.action === "logout") {
      try { await http.post("/api/auth/logout", {}); } catch { /* сессия уже недействительна */ }
      window.location.href = "/login";
    }
  });

  $("start-button").addEventListener("click", (e) => {
    e.stopPropagation();
    toggleStart();
  });

  // ---------- Контекстное меню ----------
  const contextMenu = $("context-menu");
  function hideMenus() {
    toggleStart(false);
    contextMenu.hidden = true;
  }

  desktop.addEventListener("contextmenu", (e) => {
    if (e.target.closest(".window")) return;
    e.preventDefault();
    hideMenus();
    contextMenu.style.left = Math.min(e.clientX, window.innerWidth - 220) + "px";
    contextMenu.style.top = Math.min(e.clientY, window.innerHeight - 140) + "px";
    contextMenu.hidden = false;
  });

  contextMenu.addEventListener("click", (e) => {
    const action = e.target.dataset.ctx;
    hideMenus();
    if (action === "refresh") window.location.reload();
    if (action === "wallpaper") openApp("settings");
    if (action === "personalize") openApp("settings");
  });

  desktop.addEventListener("mousedown", (e) => {
    if (e.target === desktop || e.target.id === "icons") selectIcon(null);
    if (!e.target.closest("#start-menu, #start-button, #context-menu")) hideMenus();
  });

  // ---------- Панель задач ----------
  function renderTaskbar(items) {
    const container = $("taskbar-apps");
    container.innerHTML = "";
    items.forEach((w) => {
      const btn = document.createElement("button");
      btn.className = "taskbar-app";
      if (!w.minimized && !w.el.classList.contains("inactive")) btn.classList.add("active");
      btn.innerHTML = `<span>${w.icon}</span><span>${esc(w.title)}</span>`;
      btn.title = w.title;
      btn.addEventListener("click", () => WM.toggleFromTaskbar(w.id));
      container.appendChild(btn);
    });
  }
  WM.onChange(renderTaskbar);

  $("show-desktop").addEventListener("click", () => WM.minimizeAll());

  function tickClock() {
    const now = new Date();
    $("tray-time").textContent = now.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
    $("tray-date").textContent = now.toLocaleDateString("ru-RU", { day: "numeric", month: "numeric", year: "numeric" });
  }
  tickClock();
  setInterval(tickClock, 1000);

  // Горячие клавиши: Esc закрывает меню, Win — открывает «Пуск».
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") hideMenus();
    if (e.key === "Meta") { e.preventDefault(); toggleStart(); }
  });

  // ---------- Запуск ----------
  async function boot() {
    try {
      const data = await http.get("/api/desktop/state");
      Object.assign(state, data, { user: data.user });
      state.wallpaper_id = data.wallpaper_id;
      setTheme(data.user.theme);
      applyWallpaper();
      refreshUser();
      document.title = `${data.system.system_name} — рабочий стол`;
      renderIcons();
      renderStartApps();
    } catch (err) {
      window.location.href = "/login";
    }
  }

  boot();
})();
