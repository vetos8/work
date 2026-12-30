/* Встроенные приложения WebOS-10. Каждое приложение — функция render(body, entry, ctx). */
(function () {
  "use strict";
  const { http, esc, toast, formatSize, formatDate } = window.WebOS;
  const WM = window.WM;

  // ---------- Проводник ----------
  function explorer(body, entry, ctx) {
    let folder = "";
    let selected = null;
    body.innerHTML = `
      <div class="app">
        <div class="toolbar">
          <button class="btn" data-act="up">⬆ Вверх</button>
          <button class="btn" data-act="upload">⤒ Загрузить</button>
          <button class="btn" data-act="mkdir">+ Папка</button>
          <button class="btn" data-act="download">⤓ Скачать</button>
          <button class="btn btn-danger" data-act="delete">🗑 Удалить</button>
          <button class="btn" data-act="refresh">⟳</button>
        </div>
        <div class="crumbs"></div>
        <div class="scroll">
          <table class="grid">
            <thead><tr><th>Имя</th><th>Тип</th><th>Размер</th><th>Изменён</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div class="muted status"></div>
      </div>`;
    const tbody = body.querySelector("tbody");
    const crumbs = body.querySelector(".crumbs");
    const status = body.querySelector(".status");

    async function load() {
      try {
        const data = await http.get("/api/files?folder=" + encodeURIComponent(folder));
        selected = null;
        renderRows(data.items);
        renderCrumbs();
        status.textContent = `Элементов: ${data.items.length}`;
      } catch (err) {
        toast(err.message, true);
      }
    }

    function renderCrumbs() {
      const parts = folder ? folder.split("/") : [];
      crumbs.innerHTML = `<button data-go="">Мой диск</button>` + parts.map((p, i) => {
        const path = parts.slice(0, i + 1).join("/");
        return ` / <button data-go="${esc(path)}">${esc(p)}</button>`;
      }).join("");
    }

    function renderRows(items) {
      tbody.innerHTML = items.map((it) => `
        <tr data-path="${esc(it.path)}" data-type="${it.type}">
          <td>${it.type === "folder" ? "📁" : "📄"} ${esc(it.name)}</td>
          <td>${it.type === "folder" ? "Папка" : "Файл"}</td>
          <td>${it.type === "file" ? formatSize(it.size) : ""}</td>
          <td>${formatDate(it.modified)}</td>
        </tr>`).join("") || `<tr><td colspan="4" class="muted">Папка пуста</td></tr>`;
    }

    crumbs.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-go]");
      if (btn) { folder = btn.dataset.go; load(); }
    });

    tbody.addEventListener("click", (e) => {
      const tr = e.target.closest("tr[data-path]");
      if (!tr) return;
      tbody.querySelectorAll("tr").forEach((r) => r.classList.remove("selected"));
      tr.classList.add("selected");
      selected = { path: tr.dataset.path, type: tr.dataset.type };
    });

    tbody.addEventListener("dblclick", (e) => {
      const tr = e.target.closest("tr[data-path]");
      if (!tr) return;
      if (tr.dataset.type === "folder") { folder = tr.dataset.path; load(); }
      else window.location.href = "/api/files/download?path=" + encodeURIComponent(tr.dataset.path);
    });

    body.querySelector(".toolbar").addEventListener("click", async (e) => {
      const act = e.target.closest("[data-act]")?.dataset.act;
      if (!act) return;
      try {
        if (act === "up") {
          folder = folder.split("/").slice(0, -1).join("/");
          load();
        } else if (act === "refresh") {
          load();
        } else if (act === "mkdir") {
          const name = prompt("Имя новой папки:");
          if (!name) return;
          await http.post("/api/files/folder", { folder, name });
          load();
        } else if (act === "upload") {
          const input = document.getElementById("hidden-file");
          input.onchange = async () => {
            const file = input.files[0];
            input.value = "";
            if (!file) return;
            const fd = new FormData();
            fd.append("file", file);
            fd.append("folder", folder);
            await http.form("/api/files/upload", fd);
            toast("Файл загружен");
            load();
          };
          input.click();
        } else if (act === "download") {
          if (!selected || selected.type !== "file") return toast("Выберите файл", true);
          window.location.href = "/api/files/download?path=" + encodeURIComponent(selected.path);
        } else if (act === "delete") {
          if (!selected) return toast("Выберите файл или папку", true);
          if (!confirm("Удалить выбранный элемент?")) return;
          await http.del("/api/files?path=" + encodeURIComponent(selected.path));
          toast("Удалено");
          load();
        }
      } catch (err) {
        toast(err.message, true);
      }
    });

    load();
  }

  // ---------- Блокнот ----------
  function notepad(body, entry, ctx) {
    let current = null;
    let dirty = false;
    body.innerHTML = `
      <div class="app">
        <div class="toolbar">
          <button class="btn" data-act="new">Новая</button>
          <button class="btn" data-act="save">Сохранить</button>
          <button class="btn btn-danger" data-act="delete">Удалить</button>
          <input type="text" class="title-input field" placeholder="Заголовок" style="flex:1">
          <span class="muted state"></span>
        </div>
        <div class="notes-split" style="flex:1;min-height:0">
          <div class="notes-list"></div>
          <textarea class="notepad" placeholder="Введите текст заметки..."></textarea>
        </div>
      </div>`;
    const list = body.querySelector(".notes-list");
    const area = body.querySelector(".notepad");
    const titleInput = body.querySelector(".title-input");
    const state = body.querySelector(".state");
    let notes = [];

    function setState(text) { state.textContent = text; }

    function renderList() {
      list.innerHTML = notes.map((n) => `
        <div class="note-item ${current && current.id === n.id ? "active" : ""}" data-id="${n.id}">
          <div>${esc(n.title)}</div><div class="muted">${formatDate(n.updated_at)}</div>
        </div>`).join("") || `<div class="muted">Заметок нет</div>`;
    }

    function openNote(note) {
      current = note;
      titleInput.value = note ? note.title : "";
      area.value = note ? note.content : "";
      dirty = false;
      setState(note ? "" : "Новая заметка (не сохранена)");
      renderList();
    }

    async function loadNotes() {
      try {
        const data = await http.get("/api/notes");
        notes = data.notes;
        if (!current && notes.length) openNote(notes[0]);
        else renderList();
      } catch (err) { toast(err.message, true); }
    }

    async function save() {
      const payload = { title: titleInput.value, content: area.value };
      try {
        if (current) {
          const data = await http.put("/api/notes/" + current.id, payload);
          current = data.note;
        } else {
          const data = await http.post("/api/notes", payload);
          current = data.note;
        }
        dirty = false;
        setState("Сохранено");
        await loadNotes();
        renderList();
      } catch (err) { toast(err.message, true); }
    }

    list.addEventListener("click", (e) => {
      const item = e.target.closest("[data-id]");
      if (!item) return;
      const note = notes.find((n) => n.id === Number(item.dataset.id));
      if (note) openNote(note);
    });

    body.querySelector(".toolbar").addEventListener("click", async (e) => {
      const act = e.target.closest("[data-act]")?.dataset.act;
      if (act === "new") openNote(null);
      if (act === "save") save();
      if (act === "delete" && current) {
        if (!confirm("Удалить заметку?")) return;
        try {
          await http.del("/api/notes/" + current.id);
          current = null;
          openNote(null);
          await loadNotes();
        } catch (err) { toast(err.message, true); }
      }
    });

    [area, titleInput].forEach((el) => el.addEventListener("input", () => {
      dirty = true;
      setState("Изменено…");
    }));

    area.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); save(); }
    });

    entry.onClose = () => (dirty && !confirm("Есть несохранённые изменения. Закрыть?") ? false : undefined);
    loadNotes();
  }

  // ---------- Калькулятор ----------
  function calculator(body) {
    body.innerHTML = `
      <div class="app">
        <div class="calc">
          <div class="calc-display">0</div>
          ${["C", "⌫", "%", "/", "7", "8", "9", "*", "4", "5", "6", "-", "1", "2", "3", "+", "±", "0", ".", "="]
            .map((k) => `<button data-k="${k}" class="${"/*-+=".includes(k) ? "op" : ""}">${k}</button>`).join("")}
        </div>
      </div>`;
    const display = body.querySelector(".calc-display");
    let expr = "";

    function show(v) { display.textContent = v === "" ? "0" : v; }

    function evaluate(text) {
      // Допускаются только цифры, точка и четыре операции — без eval произвольного кода.
      if (!/^[0-9+\-*/.()\s]+$/.test(text)) throw new Error("bad");
      const tokens = text.match(/\d*\.?\d+|[+\-*/()]/g) || [];
      let i = 0;
      const peek = () => tokens[i];
      const take = () => tokens[i++];
      function factor() {
        const t = take();
        if (t === "(") { const v = expr(); take(); return v; }
        if (t === "-") return -factor();
        const n = parseFloat(t);
        if (Number.isNaN(n)) throw new Error("bad");
        return n;
      }
      function term() {
        let v = factor();
        while (peek() === "*" || peek() === "/") {
          const op = take();
          const r = factor();
          v = op === "*" ? v * r : v / r;
        }
        return v;
      }
      function expr() {
        let v = term();
        while (peek() === "+" || peek() === "-") {
          const op = take();
          const r = term();
          v = op === "+" ? v + r : v - r;
        }
        return v;
      }
      const result = expr();
      if (!Number.isFinite(result)) throw new Error("div0");
      return Math.round(result * 1e10) / 1e10;
    }

    body.querySelector(".calc").addEventListener("click", (e) => {
      const k = e.target.dataset.k;
      if (k === undefined) return;
      try {
        if (k === "C") { expr = ""; show(""); return; }
        if (k === "⌫") { expr = expr.slice(0, -1); show(expr); return; }
        if (k === "=") { const r = evaluate(expr); expr = String(r); show(expr); return; }
        if (k === "±") { expr = expr.startsWith("-") ? expr.slice(1) : "-" + expr; show(expr); return; }
        if (k === "%") { expr = String(evaluate(expr) / 100); show(expr); return; }
        expr += k;
        show(expr);
      } catch {
        expr = "";
        show("Ошибка");
      }
    });
  }

  // ---------- Настройки ----------
  function settings(body, entry, ctx) {
    body.innerHTML = `
      <div class="app scroll">
        <section class="settings-section">
          <h3>Персонализация</h3>
          <div class="muted">Обои</div>
          <div class="wallpaper-grid"></div>
          <label class="muted">Или загрузите свои (PNG, JPG, GIF, WebP, до 2 МБ)</label>
          <div class="toolbar"><input type="file" accept="image/*" class="wp-file"><button class="btn wp-upload">Установить</button></div>
          <div class="muted">Тема</div>
          <div class="toolbar">
            <select class="theme-select field">
              <option value="dark">Тёмная</option>
              <option value="light">Светлая</option>
            </select>
            <button class="btn theme-save">Применить</button>
          </div>
        </section>
        <section class="settings-section">
          <h3>Учётная запись</h3>
          <div class="toolbar">
            <div class="avatar avatar-lg" style="width:64px;height:64px;font-size:28px"></div>
            <input type="file" accept="image/*" class="av-file">
            <button class="btn av-upload">Сменить аватар</button>
          </div>
          <form class="pw-form" autocomplete="off" style="display:flex;flex-direction:column;gap:6px;max-width:320px">
            <input type="password" name="current_password" placeholder="Текущий пароль" required>
            <input type="password" name="new_password" placeholder="Новый пароль (мин. 8, буквы и цифры)" required minlength="8">
            <input type="password" name="confirm_password" placeholder="Повторите новый пароль" required>
            <button class="btn" type="submit">Сменить пароль</button>
          </form>
        </section>
      </div>`;

    const grid = body.querySelector(".wallpaper-grid");
    const user = ctx.state.user;

    function renderWallpapers() {
      const current = ctx.state.wallpaper_id;
      grid.innerHTML = ctx.state.builtin_wallpapers.map((w) => `
        <button data-id="${w.id}" class="${w.id === current ? "active" : ""}" title="${esc(w.title)}"
          style="background-image:url('${w.url}')"></button>`).join("");
    }
    renderWallpapers();

    grid.addEventListener("click", async (e) => {
      const id = e.target.closest("[data-id]")?.dataset.id;
      if (!id) return;
      try {
        await http.put("/api/desktop/settings", { wallpaper: id });
        ctx.state.wallpaper_id = id;
        ctx.state.wallpaper = ctx.wallpaperUrl(id);
        ctx.applyWallpaper();
        renderWallpapers();
      } catch (err) { toast(err.message, true); }
    });

    body.querySelector(".wp-upload").addEventListener("click", async () => {
      const file = body.querySelector(".wp-file").files[0];
      if (!file) return toast("Выберите изображение", true);
      const fd = new FormData(); fd.append("file", file);
      try {
        const data = await http.form("/api/desktop/wallpaper", fd);
        ctx.state.wallpaper_id = "custom";
        ctx.state.wallpaper = data.wallpaper;
        ctx.applyWallpaper();
        renderWallpapers();
        toast("Обои установлены");
      } catch (err) { toast(err.message, true); }
    });

    const themeSelect = body.querySelector(".theme-select");
    themeSelect.value = user.theme;
    body.querySelector(".theme-save").addEventListener("click", async () => {
      try {
        await http.put("/api/desktop/settings", { theme: themeSelect.value });
        ctx.setTheme(themeSelect.value);
        toast("Тема применена");
      } catch (err) { toast(err.message, true); }
    });

    const avatarEl = body.querySelector(".avatar");
    function paintAvatar() {
      avatarEl.innerHTML = user.avatar ? `<img src="/api/profile/avatar?v=${Date.now()}" alt="">` : "👤";
    }
    paintAvatar();
    body.querySelector(".av-upload").addEventListener("click", async () => {
      const file = body.querySelector(".av-file").files[0];
      if (!file) return toast("Выберите изображение", true);
      const fd = new FormData(); fd.append("file", file);
      try {
        const data = await http.form("/api/profile/avatar", fd);
        Object.assign(user, data.user);
        paintAvatar();
        ctx.refreshUser();
        toast("Аватар обновлён");
      } catch (err) { toast(err.message, true); }
    });

    body.querySelector(".pw-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = e.target;
      try {
        await http.post("/api/profile/password", {
          current_password: f.current_password.value,
          new_password: f.new_password.value,
          confirm_password: f.confirm_password.value,
        });
        f.reset();
        toast("Пароль изменён");
      } catch (err) { toast(err.message, true); }
    });
  }

  // ---------- Диспетчер задач ----------
  function taskManager(body) {
    body.innerHTML = `
      <div class="app">
        <div class="toolbar"><span class="muted">Запущенные приложения</span></div>
        <div class="scroll"><table class="grid"><thead><tr><th>Приложение</th><th>Состояние</th><th></th></tr></thead><tbody></tbody></table></div>
      </div>`;
    const tbody = body.querySelector("tbody");
    function render() {
      const items = WM.list();
      tbody.innerHTML = items.map((w) => `
        <tr>
          <td>${w.icon} ${esc(w.title)}</td>
          <td>${w.minimized ? "Свернуто" : w.el.classList.contains("inactive") ? "Фон" : "Активно"}</td>
          <td><button class="btn btn-danger" data-id="${esc(w.id)}">Завершить</button></td>
        </tr>`).join("") || `<tr><td colspan="3" class="muted">Нет открытых окон</td></tr>`;
    }
    tbody.addEventListener("click", (e) => {
      const id = e.target.dataset.id;
      if (id && id !== "taskmgr") WM.close(id);
    });
    WM.onChange(render);
    render();
  }

  // ---------- Браузер (iframe) ----------
  function browser(body) {
    body.innerHTML = `
      <div class="app">
        <div class="toolbar">
          <button class="btn" data-act="back">←</button>
          <button class="btn" data-act="reload">⟳</button>
          <input type="text" class="field addr" placeholder="Адрес, например https://example.com" style="flex:1">
          <button class="btn" data-act="go">Перейти</button>
        </div>
        <div class="muted">Некоторые сайты запрещают показ во встроенном окне (X-Frame-Options).</div>
        <iframe class="iframe-browser" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" referrerpolicy="no-referrer"></iframe>
      </div>`;
    const frame = body.querySelector("iframe");
    const addr = body.querySelector(".addr");
    const history = [];

    function go(url) {
      let target = (url || "").trim();
      if (!target) return;
      if (!/^https?:\/\//i.test(target)) target = "https://" + target;
      try {
        const parsed = new URL(target);
        if (!["http:", "https:"].includes(parsed.protocol)) throw new Error();
      } catch {
        return toast("Некорректный адрес", true);
      }
      history.push(target);
      addr.value = target;
      frame.src = target;
    }

    body.querySelector(".toolbar").addEventListener("click", (e) => {
      const act = e.target.closest("[data-act]")?.dataset.act;
      if (act === "go") go(addr.value);
      if (act === "reload" && frame.src) frame.src = frame.src;
      if (act === "back" && history.length > 1) { history.pop(); go(history.pop()); }
    });
    addr.addEventListener("keydown", (e) => { if (e.key === "Enter") go(addr.value); });
    go("https://example.com");
  }

  // ---------- Панель управления (только admin) ----------
  function adminPanel(body) {
    body.innerHTML = `
      <div class="app">
        <div class="tabs">
          <button data-tab="stats" class="active">Статистика</button>
          <button data-tab="users">Пользователи</button>
          <button data-tab="content">Контент</button>
          <button data-tab="audit">Журнал</button>
          <button data-tab="settings">Настройки</button>
        </div>
        <div class="scroll tab-body"></div>
      </div>`;
    const tabBody = body.querySelector(".tab-body");
    let current = "stats";

    body.querySelector(".tabs").addEventListener("click", (e) => {
      const tab = e.target.dataset.tab;
      if (!tab) return;
      current = tab;
      body.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
      show();
    });

    function show() {
      const views = { stats: viewStats, users: viewUsers, content: viewContent, audit: viewAudit, settings: viewSettings };
      views[current]().catch((err) => { tabBody.innerHTML = `<div class="error">${esc(err.message)}</div>`; });
    }

    async function viewStats() {
      const s = await http.get("/api/admin/stats");
      tabBody.innerHTML = `
        <div class="stats">
          <div class="stat-card"><div class="muted">Пользователей</div><div class="value">${s.users_total}</div></div>
          <div class="stat-card"><div class="muted">Заблокировано</div><div class="value">${s.users_blocked}</div></div>
          <div class="stat-card"><div class="muted">Администраторов</div><div class="value">${s.admins}</div></div>
          <div class="stat-card"><div class="muted">Активных сессий</div><div class="value">${s.active_sessions}</div></div>
        </div>
        <h3>Последние входы</h3>
        <table class="grid"><thead><tr><th>Пользователь</th><th>Вход</th></tr></thead><tbody>
          ${s.last_logins.map((l) => `<tr><td>${esc(l.username)}</td><td>${formatDate(l.last_login)}</td></tr>`).join("") || `<tr><td colspan="2" class="muted">Нет данных</td></tr>`}
        </tbody></table>`;
    }

    async function viewUsers() {
      tabBody.innerHTML = `
        <div class="toolbar">
          <input type="search" class="field q" placeholder="Поиск по логину или e-mail">
          <select class="field role-f"><option value="">Все роли</option><option value="user">user</option><option value="admin">admin</option></select>
          <select class="field status-f"><option value="">Все статусы</option><option value="active">Активные</option><option value="blocked">Заблокированные</option></select>
        </div>
        <div class="user-table"></div>`;
      const table = tabBody.querySelector(".user-table");
      const reload = async () => {
        const params = new URLSearchParams({
          q: tabBody.querySelector(".q").value,
          role: tabBody.querySelector(".role-f").value,
          status: tabBody.querySelector(".status-f").value,
        });
        const data = await http.get("/api/admin/users?" + params.toString());
        table.innerHTML = `
          <table class="grid"><thead><tr><th>ID</th><th>Логин</th><th>E-mail</th><th>Роль</th><th>Статус</th><th>Последний вход</th><th>Действия</th></tr></thead><tbody>
          ${data.users.map((u) => `
            <tr>
              <td>${u.id}</td><td>${esc(u.username)}</td><td>${esc(u.email)}</td>
              <td>${u.role}</td>
              <td>${u.is_blocked ? '<span class="badge danger">заблокирован</span>' : '<span class="badge">активен</span>'}</td>
              <td>${formatDate(u.last_login)}</td>
              <td class="actions" data-id="${u.id}" data-name="${esc(u.username)}" data-role="${u.role}" data-blocked="${u.is_blocked}">
                <button class="btn" data-a="block">${u.is_blocked ? "Разблокировать" : "Блокировать"}</button>
                <button class="btn" data-a="reset">Сброс пароля</button>
                <button class="btn" data-a="role">${u.role === "admin" ? "Снять admin" : "Сделать admin"}</button>
                <button class="btn btn-danger" data-a="delete">Удалить</button>
              </td>
            </tr>`).join("") || `<tr><td colspan="7" class="muted">Ничего не найдено</td></tr>`}
          </tbody></table>`;
      };
      tabBody.querySelectorAll(".q, .role-f, .status-f").forEach((el) => el.addEventListener("input", () => reload().catch(showErr)));
      table.addEventListener("click", async (e) => {
        const a = e.target.dataset.a;
        const cell = e.target.closest(".actions");
        if (!a || !cell) return;
        const id = cell.dataset.id, name = cell.dataset.name;
        try {
          if (a === "block") {
            const blocked = cell.dataset.blocked !== "true";
            if (!confirm(`${blocked ? "Заблокировать" : "Разблокировать"} ${name}?`)) return;
            await http.post(`/api/admin/users/${id}/block`, { blocked });
          } else if (a === "reset") {
            if (!confirm(`Сбросить пароль ${name}?`)) return;
            const r = await http.post(`/api/admin/users/${id}/reset-password`, {});
            alert(`Временный пароль для ${name}: ${r.temporary_password}\nПередайте его пользователю и попросите сменить.`);
          } else if (a === "role") {
            const newRole = cell.dataset.role === "admin" ? "user" : "admin";
            if (!confirm(`Назначить роль «${newRole}» для ${name}?`)) return;
            await http.post(`/api/admin/users/${id}/role`, { role: newRole });
          } else if (a === "delete") {
            if (!confirm(`Удалить пользователя ${name} и все его данные?`)) return;
            await http.del(`/api/admin/users/${id}`);
          }
          toast("Готово");
          reload();
        } catch (err) { toast(err.message, true); }
      });
      await reload();
    }

    async function viewContent() {
      const data = await http.get("/api/admin/content");
      tabBody.innerHTML = `
        <h3>Файлы</h3>
        <table class="grid"><thead><tr><th>Владелец</th><th>Файл</th><th>Размер</th><th></th></tr></thead><tbody>
          ${data.files.map((f) => `<tr><td>${esc(f.owner)}</td><td>${esc(f.path)}</td><td>${formatSize(f.size)}</td>
            <td><button class="btn btn-danger" data-file="${f.id}">Удалить</button></td></tr>`).join("") || `<tr><td colspan="4" class="muted">Файлов нет</td></tr>`}
        </tbody></table>
        <h3>Заметки</h3>
        <table class="grid"><thead><tr><th>Владелец</th><th>Заголовок</th><th>Обновлено</th><th></th></tr></thead><tbody>
          ${data.notes.map((n) => `<tr><td>${esc(n.owner)}</td><td>${esc(n.title)}</td><td>${formatDate(n.updated_at)}</td>
            <td><button class="btn btn-danger" data-note="${n.id}">Удалить</button></td></tr>`).join("") || `<tr><td colspan="4" class="muted">Заметок нет</td></tr>`}
        </tbody></table>`;
      tabBody.onclick = async (e) => {
        const fid = e.target.dataset.file, nid = e.target.dataset.note;
        if (!fid && !nid) return;
        if (!confirm("Удалить?")) return;
        try {
          await http.del(fid ? `/api/admin/files/${fid}` : `/api/admin/notes/${nid}`);
          viewContent();
        } catch (err) { toast(err.message, true); }
      };
    }

    async function viewAudit() {
      const data = await http.get("/api/admin/audit?limit=300");
      tabBody.innerHTML = `
        <table class="grid"><thead><tr><th>Время</th><th>Пользователь</th><th>Действие</th><th>Детали</th><th>IP</th></tr></thead><tbody>
          ${data.entries.map((x) => `<tr><td>${formatDate(x.timestamp)}</td><td>${esc(x.username)}</td><td>${esc(x.action)}</td><td>${esc(x.details)}</td><td>${esc(x.ip || "")}</td></tr>`).join("")}
        </tbody></table>`;
    }

    async function viewSettings() {
      const data = await http.get("/api/admin/settings");
      const s = data.settings;
      tabBody.innerHTML = `
        <form class="settings-form" style="display:flex;flex-direction:column;gap:10px;max-width:420px">
          <label><input type="checkbox" name="allow_registration" ${s.allow_registration ? "checked" : ""}> Разрешить регистрацию</label>
          <label>Название системы <input class="field" name="system_name" value="${esc(s.system_name)}" maxlength="64"></label>
          <label>Срок сессии, минут <input class="field" type="number" min="5" max="10080" name="session_lifetime_minutes" value="${s.session_lifetime_minutes}"></label>
          <div><button class="btn" type="submit">Сохранить</button></div>
        </form>`;
      tabBody.querySelector("form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const f = e.target;
        try {
          await http.put("/api/admin/settings", {
            allow_registration: f.allow_registration.checked,
            system_name: f.system_name.value,
            session_lifetime_minutes: Number(f.session_lifetime_minutes.value),
          });
          toast("Настройки сохранены");
        } catch (err) { toast(err.message, true); }
      });
    }

    function showErr(err) { toast(err.message, true); }
    show();
  }

  // Каталог приложений: id, название, значок, цвет плитки, функция открытия.
  const APPS = {
    explorer: { title: "Проводник", glyph: "📁", color: "#1f6fb2", render: explorer, width: 760, height: 480 },
    notepad: { title: "Блокнот", glyph: "📝", color: "#3a7d44", render: notepad, width: 760, height: 480 },
    calculator: { title: "Калькулятор", glyph: "🧮", color: "#6b4fbb", render: calculator, width: 340, height: 480 },
    settings: { title: "Настройки", glyph: "⚙", color: "#555a63", render: settings, width: 640, height: 560 },
    taskmgr: { title: "Диспетчер задач", glyph: "📊", color: "#2d7f7a", render: taskManager, width: 520, height: 400 },
    browser: { title: "Браузер", glyph: "🌐", color: "#c24d1d", render: browser, width: 900, height: 560 },
    admin: { title: "Панель управления", glyph: "🛠", color: "#a3343b", render: adminPanel, width: 900, height: 600, adminOnly: true },
  };

  window.APPS = APPS;
})();
