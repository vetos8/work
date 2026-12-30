"use strict";
const paths = {
  monitor:
    '<rect x="2" y="3" width="20" height="14" rx="1"/><path d="M8 21h8m-4-4v4"/>',
  orbit:
    '<ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(-30 12 12)"/><circle cx="12" cy="12" r="8"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  apps: '<rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="3" width="6" height="6" rx="1.5"/><rect x="3" y="15" width="6" height="6" rx="1.5"/><rect x="15" y="15" width="6" height="6" rx="1.5"/>',
  folder:
    '<path d="M3 7V5a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/><path d="M3 8h18"/>',
  note: '<rect x="5" y="3" width="15" height="19" rx="2"/><path d="M9 8h7M9 12h7M9 16h4M3 6h4M3 10h4M3 14h4M3 18h4"/>',
  terminal:
    '<rect x="2" y="3" width="20" height="18" rx="3"/><path d="m6 8 4 4-4 4m7 0h4"/>',
  shield:
    '<path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6l8-4Z"/><path d="m8.5 11.5 2.5 2.5 4.5-5"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  settings:
    '<path d="m9.5 3-.6 2.4-2 .9-2.2-.7-2.3 4 1.7 1.7v2.4l-1.7 1.7 2.3 4 2.3-.7 2 .9.5 2.4h4.7l.6-2.4 2-.9 2.2.7 2.3-4-1.7-1.7v-2.4l1.7-1.7-2.3-4-2.3.7-2-.9L14.2 3Z"/><circle cx="12" cy="12" r="3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/>',
  external:
    '<path d="M14 3h7v7M21 3l-9 9M10 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-5"/>',
  drive:
    '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 15h18M16 18h2m-11 0h.1"/>',
  "chevron-right": '<path d="m9 5 7 7-7 7"/>',
  "arrow-up-right": '<path d="M6 18 18 6M6 6h12v12"/>',
  "arrow-right": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
  more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  heart:
    '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
  sparkles:
    '<path d="m12 3 2.8 6.2L21 12l-6.2 2.8L12 21l-2.8-6.2L3 12l6.2-2.8L12 3Zm8-2v4m-2-2h4"/>',
  activity: '<path d="M2 12h4l3-8 6 16 3-8h4"/>',
  search: '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  x: '<path d="m6 6 12 12M6 18 18 6"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h1m6 0h1m-8 3h1m6 0h1"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Z"/><path d="M14 2v6h6M8 13h8m-8 4h5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
  lock: '<rect x="5" y="10" width="14" height="12" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4m-4 5v3"/>',
  cloud: '<path d="M6 18a5 5 0 0 1-1-10 7 7 0 0 1 13-2 6 6 0 0 1 0 12H6Z"/>',
  logout: '<path d="M9 4H4v16h5m6-13 5 5-5 5M9 12h11"/>',
};
const icon = (n) =>
  `<i data-icon="${n}"><svg viewBox="0 0 24 24" aria-hidden="true">${paths[n] || paths.grid}</svg></i>`;
function hydrate(root = document) {
  root
    .querySelectorAll("i[data-icon]:empty")
    .forEach(
      (el) =>
        (el.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${paths[el.dataset.icon] || paths.grid}</svg>`),
    );
}
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const $ = (s) => document.querySelector(s);
let current = "home",
  state = { authenticated: false, installed: false },
  currentNote = null,
  folder = "Все файлы",
  toastTimer;
const demoFiles = [
  {
    id: "demo1",
    name: "Добро пожаловать.txt",
    content:
      "Привет! Это Orbit OS — ваше личное пространство в браузере.\n\nМои файлы — создавайте и редактируйте текстовые документы.\nЗаметки — сохраняйте то, что важно.\nНастройки — сделайте рабочий стол своим.\n\nЧтобы сохранять данные на сервере, установите систему и создайте учётную запись администратора.",
    folder: "Документы",
    updated_at: new Date().toISOString(),
  },
  {
    id: "demo2",
    name: "Идеи для нового проекта",
    content:
      "Создать что-то по-настоящему своё.\nНачать с малого.\nНаслаждаться процессом.",
    folder: "Проекты",
    updated_at: new Date().toISOString(),
  },
];
function readLocal(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) || fallback;
  } catch {
    return fallback;
  }
}
let localFiles = readLocal("orbit-demo-files", demoFiles),
  localNotes = readLocal("orbit-demo-notes", [
    {
      id: "note1",
      title: "Мои первые идеи",
      content:
        "Большие идеи начинаются с маленькой заметки.\n\nЧто я хочу создать сегодня?\n\n→ Что-то простое\n→ Что-то полезное\n→ Что-то своё",
      updated_at: new Date().toISOString(),
    },
    {
      id: "note2",
      title: "Маленькие планы",
      content: "Не спешить.\nПоймать вдохновение.\nСделать первый шаг.",
      updated_at: new Date().toISOString(),
    },
  ]);
const getFiles = () => (state.authenticated ? state.files || [] : localFiles);
const getNotes = () => (state.authenticated ? state.notes || [] : localNotes);
const apps = [
  {
    id: "home",
    name: "Обзор",
    desc: "Ваше пространство",
    icon: "orbit",
    cls: "orbit-dock",
  },
  {
    id: "files",
    name: "Мои файлы",
    desc: "Всё на своих местах",
    icon: "folder",
    cls: "folder-icon",
  },
  {
    id: "notes",
    name: "Заметки",
    desc: "Сохраните мысль",
    icon: "note",
    cls: "notes-icon",
  },
  {
    id: "terminal",
    name: "Терминал",
    desc: "Чуть больше контроля",
    icon: "terminal",
    cls: "terminal-icon",
  },
  {
    id: "monitor",
    name: "Монитор системы",
    desc: "Состояние системы",
    icon: "activity",
    cls: "monitor-icon",
  },
  {
    id: "settings",
    name: "Настройки",
    desc: "Сделайте по-своему",
    icon: "settings",
    cls: "settings-icon",
  },
  {
    id: "about",
    name: "О системе",
    desc: "Знакомьтесь, Orbit",
    icon: "info",
    cls: "admin-icon",
  },
  {
    id: "trash",
    name: "Корзина",
    desc: "Удалённые файлы",
    icon: "trash",
    cls: "trash-icon",
  },
];
apps.push(
  { id: "calculator", name: "Калькулятор", icon: "plus", cls: "notes-icon" },
  { id: "focus", name: "Фокус", icon: "activity", cls: "monitor-icon" },
  { id: "news", name: "Новости", icon: "file", cls: "folder-icon" },
);
let catalogState = {
  plugins: [],
  apps: [],
  themes: [],
  default_theme: "aurora",
  registration_open: false,
};
function isAvailable(id) {
  if (["calculator", "focus", "news"].includes(id))
    return catalogState.apps.some((app) => app.slug === id);
  return !catalogState.plugins.some(
    (plugin) => plugin.slug === id && !plugin.enabled,
  );
}
const availableApps = () => apps.filter((app) => isAvailable(app.id));
function applyCatalog() {
  document
    .querySelectorAll("[data-open]")
    .forEach((el) =>
      el.classList.toggle("hidden", !isAvailable(el.dataset.open)),
    );
  document
    .querySelectorAll(".register-link")
    .forEach((el) =>
      el.classList.toggle("hidden", !catalogState.registration_open),
    );
  const name = catalogState.system_name || "Orbit OS";
  document.title = name + " — ваше пространство";
  const tagline = document.querySelector(
    ".desktop-bottom-note>span:last-child",
  );
  if (tagline) tagline.textContent = catalogState.tagline;
  const selected = state.authenticated
    ? state.wallpaper
    : readLocal("orbit-wallpaper", catalogState.default_theme);
  setWallpaper(
    catalogState.themes.some((theme) => theme.slug === selected)
      ? selected
      : catalogState.default_theme,
  );
  $("#launcher-apps").innerHTML = appTiles(availableApps());
}
const csrf = () => document.querySelector("[name=csrfmiddlewaretoken]").value;
async function api(url, method = "GET", body) {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("Не удалось обработать ответ сервера.");
  }
  if (!response.ok)
    throw new Error(data.error || "Запрос не выполнен. Попробуйте ещё раз.");
  return data;
}
function toast(text) {
  $("#toast").textContent = text;
  $("#toast").classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").classList.add("hidden"), 3600);
}
function persistLocal() {
  try {
    localStorage.setItem("orbit-demo-files", JSON.stringify(localFiles));
    localStorage.setItem("orbit-demo-notes", JSON.stringify(localNotes));
  } catch {
    toast("В браузере недостаточно места. Экспортируйте важные файлы.");
  }
}
async function refresh() {
  const [account, catalog] = await Promise.all([
    api("/api/state/"),
    api("/api/catalog/"),
  ]);
  state = account;
  catalogState = catalog;
  updateProfile();
  applyCatalog();
}
function updateProfile() {
  const name = state.display_name || "Друг Orbit";
  $("#profile-name").textContent = name;
  $("#profile-role").textContent = state.authenticated
    ? state.is_staff
      ? "Администратор"
      : "Пользователь"
    : "Гостевой режим";
  $("#profile-avatar").textContent = name[0].toUpperCase();
  $("#top-avatar").textContent = name[0].toUpperCase();
  $("#note-count").textContent = getNotes().length;
  $("#storage-size").textContent = formatSize(
    getFiles().reduce((n, f) => n + new Blob([f.content]).size, 0),
  );
  if (state.wallpaper) setWallpaper(state.wallpaper);
}
function formatSize(bytes) {
  return bytes < 1024 ? `${bytes} Б` : `${(bytes / 1024).toFixed(1)} КБ`;
}
function formatDate(date) {
  return new Date(date)
    .toLocaleDateString("ru-RU", { day: "numeric", month: "short" })
    .replace(" г.", "");
}
function heading(eyebrow, title, sub = "", action = "") {
  return `<div class="page-heading"><div><p class="eyebrow">${eyebrow}</p><h1>${title}</h1>${sub ? `<p class="subheading">${sub}</p>` : ""}</div>${action}</div>`;
}
function home() {
  const name = state.display_name
    ? esc(state.display_name.split(" ")[0])
    : "друг";
  const files = getFiles().slice(0, 3);
  return `${heading("РАБОЧИЙ СТОЛ", `С возвращением, ${name} <span>✳</span>`, "Всё, что вам нужно, уже здесь.", `<span class="date-chip">${icon("calendar")}${new Date().toLocaleDateString("ru-RU", { day: "numeric", month: "long" })}</span>`)}<div class="welcome-card"><div class="welcome-copy"><div class="welcome-tag">${icon("sparkles")} МЕНЬШЕ ШУМА. БОЛЬШЕ ВОЗМОЖНОСТЕЙ.</div><h2>Маленькая вселенная.<br>Большие возможности.</h2><p>Ваши файлы, идеи и инструменты — в одном месте.<br>Пространство, в котором приятно быть собой.</p></div><div class="welcome-planet"></div><div class="planet-dot"></div><div class="planet-dot two"></div><div class="planet-star">✧</div><div class="planet-star two">✧</div></div><div class="section-heading"><h2>Всегда под рукой</h2><button class="text-link" data-open="apps">Все приложения ${icon("arrow-right")}</button></div><div class="quick-apps">${[
    {
      id: "files",
      icon: "folder",
      color: "purple-soft",
      name: "Мои файлы",
      desc: "Всё на своих местах",
    },
    {
      id: "notes",
      icon: "note",
      color: "yellow-soft",
      name: "Заметки",
      desc: "Сохраните мысль",
    },
    {
      id: "terminal",
      icon: "terminal",
      color: "dark-soft",
      name: "Терминал",
      desc: "Чуть больше контроля",
    },
    {
      id: "settings",
      icon: "settings",
      color: "green-soft",
      name: "Настройки",
      desc: "Сделайте по-своему",
    },
  ]
    .filter((a) => isAvailable(a.id))
    .map(
      (a) =>
        `<button class="quick-app" data-open="${a.id}"><span class="quick-app-icon ${a.color}">${icon(a.icon)}</span><div><strong>${a.name}</strong><small>${a.desc}</small></div><span class="arrow">${icon("arrow-up-right")}</span></button>`,
    )
    .join(
      "",
    )}</div><div class="section-heading recent-section"><h2>Недавние файлы</h2><button class="text-link" data-open="files">Открыть все ${icon("arrow-right")}</button></div><table class="recent-table"><thead><tr><th>Название</th><th>Расположение</th><th>Изменено</th></tr></thead><tbody>${files.map((f) => `<tr><td><button class="file-name-cell" data-file="${esc(f.id)}"><span class="file-symbol">${icon("file")}</span>${esc(f.name)}</button></td><td>${esc(f.folder)}</td><td>${formatDate(f.updated_at)}</td></tr>`).join("") || '<tr><td colspan="3" class="table-empty">Самое время создать первый файл</td></tr>'}</tbody></table><div class="dashboard-foot">${icon("lock")} Ваши данные. Ваш сервер. Ваши правила.</div>`;
}
function filesView() {
  return `${heading("ЛИЧНОЕ ПРОСТРАНСТВО", "Мои файлы", "Порядок в файлах. Свобода в мыслях.", `<button class="primary-btn" data-action="new-file">${icon("plus")} Создать файл</button>`)}<div class="file-toolbar"><label class="search-box">${icon("search")}<input id="file-search" placeholder="Найти файл…"></label><label class="secondary-btn" style="cursor:pointer">${icon("download")} Импорт .txt<input type="file" id="file-import" accept=".txt,.md,.json,.csv" hidden></label></div><div class="folder-tabs">${["Все файлы", "Документы", "Проекты"].map((f) => `<button data-folder="${f}" class="${folder === f ? "active" : ""}">${f}</button>`).join("")}</div><div id="files-grid" class="files-grid"></div><p class="settings-info" style="margin-top:24px">${state.authenticated ? "Файлы сохраняются в вашей учётной записи." : "Демо-режим: файлы сохраняются только в этом браузере."}</p>`;
}
function renderFileGrid(query = "") {
  const list = getFiles().filter(
    (f) =>
      (folder === "Все файлы" || f.folder === folder) &&
      f.name.toLowerCase().includes(query.toLowerCase()),
  );
  $("#files-grid").innerHTML = list.length
    ? list
        .map(
          (f) =>
            `<div class="file-tile" tabindex="0" role="button" data-file="${esc(f.id)}"><button class="file-tile-delete" data-delete-file="${esc(f.id)}" aria-label="Удалить файл">${icon("trash")}</button><span class="file-symbol">${icon("file")}</span><strong>${esc(f.name)}</strong><small>${formatSize(new Blob([f.content]).size)} · ${formatDate(f.updated_at)}</small></div>`,
        )
        .join("")
    : `<div class="empty-state" style="grid-column:1/-1">${icon("folder")}<h2>Здесь пока тихо</h2><p>${query ? "По вашему запросу ничего не найдено." : "Создайте первый файл или импортируйте документ."}</p></div>`;
}
function notesView() {
  const list = getNotes();
  if (!list.find((n) => String(n.id) === String(currentNote)))
    currentNote = list[0]?.id;
  const note = list.find((n) => String(n.id) === String(currentNote));
  return `${heading("ВАЖНЫЕ МЫСЛИ", "Заметки", "Дайте своим идеям немного пространства.", `<button class="primary-btn" data-action="new-note">${icon("plus")} Заметка</button>`)}${list.length ? `<div class="notes-layout"><div class="note-list">${list.map((n) => `<button class="note-list-item ${String(n.id) === String(currentNote) ? "active" : ""}" data-note="${esc(n.id)}"><strong>${esc(n.title)}</strong><small>${esc(n.content.slice(0, 35) || "Пустая заметка")}</small></button>`).join("")}</div><div class="note-editor"><input id="note-title" aria-label="Заголовок заметки" maxlength="150" value="${esc(note.title)}"><textarea id="note-content" aria-label="Текст заметки" placeholder="О чём вы думаете?">${esc(note.content)}</textarea><div class="editor-footer"><span id="note-save-state">${state.authenticated ? "Сохранено на сервере" : "Сохранено в браузере"}</span><div><button class="secondary-btn" data-delete-note="${esc(note.id)}" aria-label="Удалить заметку">${icon("trash")}</button> <button class="primary-btn" data-action="save-note">${icon("check")} Сохранить</button></div></div></div></div>` : `<div class="empty-state">${icon("note")}<h2>Для ваших новых идей</h2><p>Создайте заметку — и начните с чистого листа.</p></div>`}`;
}
function terminalView() {
  return `${heading("ИНСТРУМЕНТЫ", "Терминал", "Простой способ поговорить с системой.")}<div class="terminal-box" id="terminal-box"><div class="terminal-welcome">Orbit OS Terminal · v1.0</div><div class="terminal-muted">Безопасная консоль. Введите help для списка команд.<br>Системная оболочка не запускается.</div><br><div id="terminal-output"></div><form id="terminal-form" class="terminal-input-row"><span class="terminal-prompt">${esc(state.username || "guest")}@orbit ~ $</span><input id="terminal-input" autocomplete="off" spellcheck="false" aria-label="Команда терминала"></form></div>`;
}
function settingsView() {
  return `${heading("ПО-ВАШЕМУ", "Настройки", "Маленькие детали делают пространство вашим.")}<section class="settings-section"><h2>Обои рабочего стола</h2><p>Выберите настроение для нового дня.</p><div class="wallpaper-options">${catalogState.themes.map((theme) => `<button class="wallpaper-option ${(state.wallpaper || readLocal("orbit-wallpaper", catalogState.default_theme)) === theme.slug ? "active" : ""}" data-wallpaper="${esc(theme.slug)}" style="background:linear-gradient(135deg,${esc(theme.color_a)},${esc(theme.color_b)},${esc(theme.color_c)})"><span>${esc(theme.name)}</span></button>`).join("")}</div></section><section class="settings-section"><h2>Ваш профиль</h2><p>${state.authenticated ? "Так вас будет приветствовать Orbit." : "Войдите в систему, чтобы настроить личный профиль."}</p><div class="settings-row"><input class="field" id="display-name" placeholder="Ваше имя" maxlength="80" value="${esc(state.display_name || "")}" ${!state.authenticated ? "disabled" : ""}><button class="primary-btn" data-action="save-profile" ${!state.authenticated ? "disabled" : ""}>Сохранить</button></div></section><section class="settings-section"><h2>Учётная запись и система</h2><p>${state.authenticated ? "Вы вошли как " + esc(state.username) + ". Личные файлы доступны только вам." : "Сейчас вы в гостевом режиме. Попробуйте приложения, а затем создайте своё пространство."}</p><div style="display:flex;gap:8px;flex-wrap:wrap">${state.authenticated ? `<button class="secondary-btn" data-action="logout">${icon("logout")} Выйти</button>${state.is_staff ? `<a href="/admin/" target="_blank" rel="noopener" class="secondary-btn">${icon("shield")} Админ-панель</a>` : ""}` : `<a class="primary-btn" href="${state.installed ? "/login/" : "/install/"}">${icon("user")}${state.installed ? "Войти в Orbit OS" : "Установить Orbit OS"}</a>`}${!state.authenticated && catalogState.registration_open ? '<a class="secondary-btn" href="/register/">Создать аккаунт</a>' : ""}<button class="secondary-btn" data-open="about">О системе</button></div></section>`;
}
function appsView() {
  return `${heading("ОТКРОЙТЕ НОВОЕ", "Ваши приложения", "Всё необходимое. Ничего лишнего.")}<div class="launcher-apps" style="margin-top:30px">${appTiles(availableApps())}</div><section class="settings-section" style="margin-top:30px"><h2>Небольшая система, большие планы</h2><p style="margin:0">Orbit OS работает прямо в браузере. Ничего не нужно скачивать: ваши инструменты всегда рядом.</p></section>`;
}
function aboutView() {
  return `<div class="about-hero"><span class="orbit-logo"></span><h1>orbit<span style="font-weight:300;color:#b6a3c1">os</span></h1><p>Ваше пространство. Ваша орбита.</p><span class="date-chip" style="display:inline-flex;margin-top:10px">Версия 2.0 · Community Edition</span></div><div class="about-grid"><div class="about-cell">Основа системы<strong>Python + Django 5.2</strong></div><div class="about-cell">Хранение данных<strong>SQLite · ваш сервер</strong></div><div class="about-cell">Интерфейс<strong>HTML, CSS и JavaScript</strong></div><div class="about-cell">Философия<strong>Просто. Лично. Свободно.</strong></div></div><p class="settings-info" style="text-align:center;margin-top:26px">Orbit OS — веб-пространство в стиле ОС, а не замена системному ядру.<br>Сделано с вниманием к деталям и вашим идеям.</p>`;
}
function monitorView() {
  return `${heading("ПОД КОНТРОЛЕМ", "Монитор системы", "Всё работает на вашей орбите.")}<div class="monitor-grid"><div class="monitor-card">${icon("drive")}<h3>Ваши файлы</h3><strong>${getFiles().length}</strong><p>${formatSize(getFiles().reduce((s, f) => s + new Blob([f.content]).size, 0))} текстовых данных</p><div class="storage-track"><span style="width:12%"></span></div></div><div class="monitor-card">${icon("note")}<h3>Ваши заметки</h3><strong>${getNotes().length}</strong><p>Идеи, которые всегда рядом</p><div class="storage-track"><span style="width:22%;background:#dfc48f"></span></div></div></div><div class="system-details"><div class="system-detail-row"><span>Состояние сервера</span><b class="installed-tag">● Доступен</b></div><div class="system-detail-row"><span>Режим</span><b>${state.authenticated ? "Личная учётная запись" : "Гостевой · локальные данные"}</b></div><div class="system-detail-row"><span>Установка</span><b>${state.installed ? "Завершена" : "Ожидает настройки"}</b></div><div class="system-detail-row"><span>Платформа</span><b>Python / Django / SQLite</b></div><div class="system-detail-row"><span>Время в пространстве</span><b id="session-time">${Math.floor((Date.now() - started) / 60000)} мин.</b></div></div><p class="settings-info" style="margin-top:20px">Показаны реальные данные вашего пространства. Системные ресурсы сервера не раскрываются в браузере.</p>`;
}
let trashFiles = readLocal("orbit-trash", []);
function trashView() {
  return `${heading("МОЖНО НАЧАТЬ ЗАНОВО", "Корзина", state.authenticated ? "Файлы удаляются с сервера безвозвратно." : "Удалённые демо-файлы хранятся в этом браузере.", trashFiles.length && !state.authenticated ? '<button class="secondary-btn" data-action="empty-trash">Очистить</button>' : "")}${!state.authenticated && trashFiles.length ? `<div class="files-grid">${trashFiles.map((f) => `<div class="file-tile"><span class="file-symbol">${icon("file")}</span><strong>${esc(f.name)}</strong><button class="text-link" style="margin:12px auto 0" data-restore="${esc(f.id)}">Восстановить ${icon("arrow-right")}</button></div>`).join("")}</div>` : `<div class="empty-state">${icon("trash")}<h2>Ничего лишнего</h2><p>Корзина пуста. В вашем пространстве стало чуть свободнее.</p></div>`}`;
}
const views = {
  home,
  files: filesView,
  notes: notesView,
  terminal: terminalView,
  settings: settingsView,
  apps: appsView,
  about: aboutView,
  monitor: monitorView,
  trash: trashView,
  calculator: calculatorView,
  focus: focusView,
  news: newsView,
};
function hasDirtyNote() {
  const note = getNotes().find((n) => String(n.id) === String(currentNote));
  return (
    current === "notes" &&
    note &&
    $("#note-title") &&
    ($("#note-title").value !== (note.title || "") ||
      $("#note-content").value !== (note.content || ""))
  );
}
function canLeaveNote() {
  return (
    !hasDirtyNote() ||
    window.confirm(
      "В заметке есть несохранённые изменения. Продолжить без сохранения?",
    )
  );
}
window.addEventListener("beforeunload", (e) => {
  if (hasDirtyNote()) {
    e.preventDefault();
    e.returnValue = "";
  }
});
function openApp(id) {
  if (!isAvailable(id)) {
    toast("Приложение не установлено или отключено администратором.");
    return;
  }
  if (!views[id] || (id !== current && !canLeaveNote())) return;
  current = id;
  $("#app-window").classList.remove("closed");
  $("#app-content").innerHTML = views[id]();
  $("#window-title").textContent =
    apps.find((a) => a.id === id)?.name || "Приложения";
  document
    .querySelectorAll(".side-navigation [data-open]")
    .forEach((el) => el.classList.toggle("selected", el.dataset.open === id));
  document.querySelectorAll(".dock-item").forEach((el) => {
    el.querySelector(".running-dot")?.remove();
    if (el.dataset.open === id)
      el.insertAdjacentHTML("beforeend", '<span class="running-dot"></span>');
  });
  $("#launcher").classList.add("hidden");
  if (id === "files") renderFileGrid();
  if (id === "terminal") $("#terminal-input").focus();
  if (id === "news") loadNews();
  updateProfile();
}
function appTiles(list) {
  return list
    .map(
      (a) =>
        `<button class="launcher-app" data-open="${a.id}"><span class="dock-icon ${a.cls}">${a.id === "home" ? '<span class="orbit-logo"></span>' : icon(a.icon)}</span><span>${a.name}</span></button>`,
    )
    .join("");
}
function modal(html) {
  $("#modal").innerHTML = html;
  $("#modal-backdrop").classList.remove("hidden");
  setTimeout(() => $("#modal input")?.focus(), 30);
}
function closeModal() {
  $("#modal-backdrop").classList.add("hidden");
  $("#modal").innerHTML = "";
}
function newFile() {
  modal(
    `<h2>Новый файл</h2><p>У каждой большой идеи есть первая строчка.</p><form id="new-file-form"><label>Название</label><input class="field" name="name" placeholder="Мой документ.txt" maxlength="150" required><label>Папка</label><select class="field" name="folder"><option>Документы</option><option>Проекты</option></select><div class="modal-actions"><button type="button" class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn">Создать файл ${icon("arrow-right")}</button></div></form>`,
  );
}
async function createFile(name, content = "", dir = "Документы") {
  let id;
  if (state.authenticated) {
    const result = await api("/api/files/", "POST", {
      name,
      content,
      folder: dir,
    });
    id = result.id;
    await refresh();
  } else {
    id = "local" + Date.now();
    localFiles.unshift({
      id,
      name,
      content,
      folder: dir,
      updated_at: new Date().toISOString(),
    });
    persistLocal();
  }
  return id;
}
function editFile(id) {
  const file = getFiles().find((f) => String(f.id) === String(id));
  if (!file) return;
  modal(
    `<h2>Текстовый редактор</h2><form id="edit-file-form" data-id="${esc(file.id)}"><label>Название файла</label><input name="name" class="field" maxlength="150" value="${esc(file.name)}" required><textarea class="editor-area" name="content" aria-label="Содержимое файла" placeholder="Начните писать…">${esc(file.content)}</textarea><div class="modal-actions"><button type="button" class="secondary-btn" data-download="${esc(file.id)}">${icon("download")} Скачать</button><button type="button" class="secondary-btn" data-action="close-modal">Закрыть</button><button class="primary-btn">Сохранить</button></div></form>`,
  );
}
async function saveNote() {
  const note = getNotes().find((n) => String(n.id) === String(currentNote));
  if (!note || !$("#note-title")) return;
  const data = {
    title: $("#note-title").value.trim() || "Без названия",
    content: $("#note-content").value,
  };
  if (state.authenticated) {
    await api(`/api/notes/${note.id}/`, "PATCH", data);
    await refresh();
  } else {
    Object.assign(note, data, { updated_at: new Date().toISOString() });
    persistLocal();
  }
  toast("Заметка сохранена");
  openApp("notes");
}
function confirmDelete(type, id) {
  modal(
    `<h2>Удалить ${type === "file" ? "файл" : "заметку"}?</h2><p>${state.authenticated || type === "note" ? "Это действие нельзя отменить." : "Файл будет перемещён в локальную корзину."}</p><div class="modal-actions"><button class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn danger-btn" data-confirm-delete="${type}" data-id="${esc(id)}">Удалить</button></div>`,
  );
}
function setWallpaper(id) {
  const themes = {
    aurora: ["#181e37", "#625270", "#b4a0ae"],
    ocean: ["#142d3d", "#3d666a", "#8daca7"],
    sunset: ["#392a3c", "#8d5964", "#d0a08c"],
  };
  const installed = catalogState.themes.find((theme) => theme.slug === id);
  (installed
    ? [installed.color_a, installed.color_b, installed.color_c]
    : themes[id] || themes.aurora
  ).forEach((c, i) =>
    document.documentElement.style.setProperty(
      ["--wall-a", "--wall-b", "--wall-c"][i],
      c,
    ),
  );
}
function calendar() {
  let old = $(".calendar-popup");
  if (old) {
    old.remove();
    return;
  }
  const now = new Date(),
    first = new Date(now.getFullYear(), now.getMonth(), 1),
    offset = (first.getDay() + 6) % 7,
    days = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  const el = document.createElement("div");
  el.className = "calendar-popup";
  el.innerHTML = `<div class="calendar-title">${now.toLocaleDateString("ru-RU", { month: "long", year: "numeric" })}</div><div class="calendar-grid">${["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((d) => `<span class="weekday">${d}</span>`).join("")}${"<span></span>".repeat(offset)}${Array.from({ length: days }, (_, i) => `<span class="${i + 1 === now.getDate() ? "today" : ""}">${i + 1}</span>`).join("")}</div>`;
  document.body.appendChild(el);
}
function account() {
  if (!state.authenticated) {
    location.href = state.installed ? "/login/" : "/install/";
    return;
  }
  openApp("settings");
}
async function action(name) {
  switch (name) {
    case "launcher":
      $("#launcher").classList.toggle("hidden");
      if (!$("#launcher").classList.contains("hidden")) {
        $("#app-search").value = "";
        $("#launcher-apps").innerHTML = appTiles(availableApps());
        $("#app-search").focus();
      }
      break;
    case "close":
      if (!canLeaveNote()) return;
      $("#app-window").classList.add("closed");
      break;
    case "maximize":
      $("#app-window").classList.toggle("maximized");
      break;
    case "window-menu":
      toast("Перетащите окно за верхнюю панель. Двойной щелчок — развернуть.");
      break;
    case "notifications":
      $("#notification-panel").classList.toggle("hidden");
      break;
    case "calendar":
      calendar();
      break;
    case "setup":
      if (state.installed) {
        openApp("settings");
        toast("Orbit OS уже установлена");
      } else location.href = "/install/";
      break;
    case "admin":
      if (state.is_staff) window.open("/admin/", "_blank", "noopener");
      else if (!state.installed)
        modal(
          `<h2>Ваш центр управления</h2><p>Установите Orbit OS и создайте администратора, чтобы управлять пользователями, файлами и системой.</p><div class="modal-actions"><button class="secondary-btn" data-action="close-modal">Позже</button><a class="primary-btn" href="/install/">Установить Orbit OS ${icon("arrow-right")}</a></div>`,
        );
      else location.href = "/admin/";
      break;
    case "account":
      account();
      break;
    case "close-modal":
      closeModal();
      break;
    case "new-file":
      newFile();
      break;
    case "new-note": {
      if (!canLeaveNote()) return;
      let id;
      if (state.authenticated) {
        const n = await api("/api/notes/", "POST", { title: "Новая заметка" });
        id = n.id;
        await refresh();
      } else {
        id = "note" + Date.now();
        localNotes.unshift({
          id,
          title: "Новая заметка",
          content: "",
          updated_at: new Date().toISOString(),
        });
        persistLocal();
      }
      currentNote = id;
      openApp("notes");
      $("#note-title").focus();
      $("#note-title").select();
      break;
    }
    case "save-note":
      await saveNote();
      break;
    case "save-profile":
      await api("/api/settings/", "PATCH", {
        display_name: $("#display-name").value,
      });
      await refresh();
      toast("Профиль обновлён");
      break;
    case "logout": {
      const form = document.createElement("form");
      form.method = "post";
      form.action = "/logout/";
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = "csrfmiddlewaretoken";
      input.value = csrf();
      form.appendChild(input);
      document.body.appendChild(form);
      form.submit();
      break;
    }
    case "empty-trash":
      trashFiles = [];
      localStorage.setItem("orbit-trash", "[]");
      openApp("trash");
      toast("Корзина очищена");
      break;
  }
}
document.addEventListener("click", async (e) => {
  const target = e.target.closest("button,a,[data-file]");
  if (!target) return;
  try {
    if (target.dataset.deleteFile) {
      e.stopPropagation();
      confirmDelete("file", target.dataset.deleteFile);
    } else if (target.dataset.deleteNote)
      confirmDelete("note", target.dataset.deleteNote);
    else if (target.dataset.confirmDelete) {
      const id = target.dataset.id,
        type = target.dataset.confirmDelete;
      if (state.authenticated) {
        await api(
          `/api/${type === "file" ? "files" : "notes"}/${id}/`,
          "DELETE",
        );
        await refresh();
      } else if (type === "file") {
        const file = localFiles.find((f) => String(f.id) === id);
        if (file) trashFiles.unshift(file);
        localFiles = localFiles.filter((f) => String(f.id) !== id);
        localStorage.setItem("orbit-trash", JSON.stringify(trashFiles));
        persistLocal();
      } else {
        localNotes = localNotes.filter((n) => String(n.id) !== id);
        persistLocal();
      }
      closeModal();
      openApp(current);
      toast("Удалено");
    } else if (target.dataset.open) openApp(target.dataset.open);
    else if (target.dataset.action) await action(target.dataset.action);
    else if (target.dataset.folder) {
      folder = target.dataset.folder;
      openApp("files");
    } else if (target.dataset.file) editFile(target.dataset.file);
    else if (target.dataset.note) {
      if (!canLeaveNote()) return;
      currentNote = target.dataset.note;
      openApp("notes");
    } else if (target.dataset.wallpaper) {
      const id = target.dataset.wallpaper;
      if (state.authenticated) {
        await api("/api/settings/", "PATCH", { wallpaper: id });
        state.wallpaper = id;
      } else localStorage.setItem("orbit-wallpaper", JSON.stringify(id));
      setWallpaper(id);
      document.querySelectorAll("[data-wallpaper]").forEach((button) => {
        button.classList.toggle("active", button.dataset.wallpaper === id);
      });
      toast("Новое настроение — готово");
    } else if (target.dataset.restore) {
      const file = trashFiles.find(
        (f) => String(f.id) === target.dataset.restore,
      );
      if (file) localFiles.unshift(file);
      trashFiles = trashFiles.filter(
        (f) => String(f.id) !== target.dataset.restore,
      );
      persistLocal();
      localStorage.setItem("orbit-trash", JSON.stringify(trashFiles));
      openApp("trash");
      toast("Файл восстановлен");
    } else if (target.dataset.download) {
      const form = $("#edit-file-form"),
        blob = new Blob([form.elements.content.value], {
          type: "text/plain;charset=utf-8",
        }),
        url = URL.createObjectURL(blob),
        a = document.createElement("a");
      a.href = url;
      a.download = form.elements.name.value;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
  } catch (error) {
    toast(error.message);
  }
});
document.addEventListener("submit", async (e) => {
  try {
    if (e.target.id === "new-file-form") {
      e.preventDefault();
      const data = new FormData(e.target),
        id = await createFile(data.get("name").trim(), "", data.get("folder"));
      closeModal();
      openApp("files");
      editFile(id);
    } else if (e.target.id === "edit-file-form") {
      e.preventDefault();
      const id = e.target.dataset.id,
        data = new FormData(e.target),
        payload = {
          name: data.get("name").trim(),
          content: data.get("content"),
        };
      if (state.authenticated) {
        await api(`/api/files/${id}/`, "PATCH", payload);
        await refresh();
      } else {
        Object.assign(
          localFiles.find((f) => String(f.id) === id),
          payload,
          { updated_at: new Date().toISOString() },
        );
        persistLocal();
      }
      closeModal();
      openApp(current);
      toast("Файл сохранён");
    } else if (e.target.id === "terminal-form") {
      e.preventDefault();
      runCommand($("#terminal-input").value);
      $("#terminal-input").value = "";
    }
  } catch (error) {
    toast(error.message);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "file-search") renderFileGrid(e.target.value);
  if (e.target.id === "app-search")
    $("#launcher-apps").innerHTML = appTiles(
      availableApps().filter((a) =>
        a.name.toLowerCase().includes(e.target.value.toLowerCase()),
      ),
    );
  if (
    ["note-title", "note-content"].includes(e.target.id) &&
    $("#note-save-state")
  )
    $("#note-save-state").textContent = "Есть несохранённые изменения";
});
document.addEventListener("change", async (e) => {
  if (e.target.id === "file-import") {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 1_000_000) {
      toast("Максимальный размер файла — 1 МБ.");
      return;
    }
    try {
      await createFile(file.name, await file.text());
      openApp("files");
      toast("Файл импортирован");
    } catch (error) {
      toast(error.message);
    }
  }
});
function runCommand(raw) {
  const cmd = raw.trim(),
    [name, ...args] = cmd.split(/\s+/);
  let result = "";
  const commands = {
    help: "Доступные команды:\n  help          Справка\n  ls            Список ваших файлов\n  whoami        Текущий пользователь\n  date          Дата и время\n  uname         Версия системы\n  pwd           Текущая папка\n  echo [текст]  Вывести текст\n  open [app]    files, notes, settings, monitor, about\n  clear         Очистить консоль",
    ls:
      getFiles()
        .map((f) => f.name)
        .join("\n") || "Папка пуста",
    whoami: state.username || "guest (гостевой режим)",
    date: new Date().toLocaleString("ru-RU"),
    uname: "Orbit OS 2.0 · Django 5.2 · Web Desktop",
    pwd: `/home/${state.username || "guest"}`,
  };
  if (name === "clear") {
    $("#terminal-output").innerHTML = "";
    return;
  }
  if (name === "echo") result = args.join(" ");
  else if (name === "open") {
    if (views[args[0]]) {
      openApp(args[0]);
      return;
    } else result = "Приложение не найдено. Введите help.";
  } else
    result =
      commands[name] ??
      (cmd ? `Команда «${name}» не найдена. Введите help.` : "");
  $("#terminal-output").insertAdjacentHTML(
    "beforeend",
    `<div class="terminal-line"><span class="terminal-prompt">$</span> ${esc(cmd)}</div><div class="terminal-line terminal-muted">${esc(result)}</div>`,
  );
  $("#terminal-box").scrollIntoView({ block: "end", behavior: "smooth" });
}
$("#modal-backdrop").addEventListener("click", (e) => {
  if (e.target === $("#modal-backdrop")) closeModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeModal();
    $("#launcher").classList.add("hidden");
    $("#notification-panel").classList.add("hidden");
    $(".calendar-popup")?.remove();
  }
  if ((e.ctrlKey || e.metaKey) && e.key === "s") {
    e.preventDefault();
    if (current === "notes") saveNote().catch((err) => toast(err.message));
    else if ($("#edit-file-form")) $("#edit-file-form").requestSubmit();
  }
  if (e.key === "Enter" && e.target.classList.contains("file-tile"))
    editFile(e.target.dataset.file);
});
document.addEventListener("pointerdown", (e) => {
  if (
    !e.target.closest(".launcher") &&
    !e.target.closest('[data-action="launcher"]')
  )
    $("#launcher").classList.add("hidden");
  if (
    !e.target.closest(".notification-panel") &&
    !e.target.closest('[data-action="notifications"]')
  )
    $("#notification-panel").classList.add("hidden");
  if (
    !e.target.closest(".calendar-popup") &&
    !e.target.closest('[data-action="calendar"]')
  )
    $(".calendar-popup")?.remove();
});
let drag = null;
$("#window-drag").addEventListener("pointerdown", (e) => {
  if (
    e.target.closest("button") ||
    $("#app-window").classList.contains("maximized") ||
    innerWidth < 650
  )
    return;
  const win = $("#app-window"),
    rect = win.getBoundingClientRect(),
    desktop = $(".desktop").getBoundingClientRect();
  win.style.left = rect.left + "px";
  win.style.top = rect.top - desktop.top + "px";
  win.style.transform = "none";
  drag = {
    x: e.clientX,
    y: e.clientY,
    left: rect.left,
    top: rect.top - desktop.top,
  };
  $("#window-drag").setPointerCapture(e.pointerId);
});
$("#window-drag").addEventListener("pointermove", (e) => {
  if (!drag) return;
  const win = $("#app-window");
  win.style.left =
    Math.max(0, Math.min(innerWidth - 150, drag.left + e.clientX - drag.x)) +
    "px";
  win.style.top =
    Math.max(0, Math.min(innerHeight - 180, drag.top + e.clientY - drag.y)) +
    "px";
});
$("#window-drag").addEventListener("pointerup", () => (drag = null));
$("#window-drag").addEventListener("pointercancel", () => (drag = null));
$("#window-drag").addEventListener("dblclick", (e) => {
  if (!e.target.closest("button"))
    $("#app-window").classList.toggle("maximized");
});
function clock() {
  const now = new Date();
  $("#top-date").textContent =
    now.toLocaleDateString("ru-RU", {
      weekday: "short",
      day: "numeric",
      month: "long",
    }) +
    "  ·  " +
    now.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
  $("#desktop-clock").textContent = now.toLocaleTimeString("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
  });
  $("#desktop-weekday").textContent = now.toLocaleDateString("ru-RU", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  if ($("#session-time"))
    $("#session-time").textContent =
      Math.floor((Date.now() - started) / 60000) + " мин.";
}
const started = Date.now();
hydrate();
clock();
setInterval(clock, 15000);
setWallpaper(readLocal("orbit-wallpaper", "aurora"));
$("#launcher-apps").innerHTML = appTiles(availableApps());
openApp("home");
refresh()
  .then(() => {
    if (current === "home") openApp("home");
  })
  .catch(() => toast("Сервер недоступен. Работаем в локальном демо-режиме."));

// Optional store modules are shipped locally; no remote code is downloaded.
let calculator = { display: "0", left: null, operator: null, fresh: true };
function calculatorView() {
  return `${heading("ORBIT ESSENTIALS", "Калькулятор", "Для быстрых вычислений и точных решений.")}<div class="calculator"><div class="calculator-caption">ORBIT CALCULATOR</div><output id="calculator-display" aria-live="polite">${esc(calculator.display)}</output><div class="calculator-keys">${["AC", "±", "⌫", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "="].map((key) => `<button data-calc="${key}" class="${["÷", "×", "−", "+", "="].includes(key) ? "calc-operation" : ""} ${key === "0" ? "calc-zero" : ""}">${key}</button>`).join("")}</div></div>`;
}
function calculate(key) {
  const c = calculator;
  if (key === "AC")
    calculator = { display: "0", left: null, operator: null, fresh: true };
  else if (key === "±") {
    if (Number.isFinite(Number(c.display)))
      c.display = String(-Number(c.display));
  } else if (key === "⌫") {
    c.display = c.display.slice(0, -1) || "0";
    if (c.display === "-") c.display = "0";
  } else if (/[0-9.]/.test(key) && key.length === 1) {
    if (c.fresh || c.display === "Ошибка") {
      c.display = key === "." ? "0." : key;
      c.fresh = false;
    } else if (key === "." && !c.display.includes(".")) c.display += ".";
    else if (key !== "." && c.display.length < 15)
      c.display = c.display === "0" ? key : c.display + key;
  } else {
    const value = Number(c.display);
    if (!Number.isFinite(value)) return;
    if (c.operator !== null && c.left !== null && !c.fresh) {
      const result = {
        "+": () => c.left + value,
        "−": () => c.left - value,
        "×": () => c.left * value,
        "÷": () => (value === 0 ? NaN : c.left / value),
      }[c.operator]();
      c.display = Number.isFinite(result)
        ? String(Number(result.toPrecision(12)))
        : "Ошибка";
    }
    c.left = Number(c.display);
    c.operator = key === "=" ? null : key;
    c.fresh = true;
  }
  if ($("#calculator-display"))
    $("#calculator-display").textContent = calculator.display;
}
let focusRemaining = 25 * 60,
  focusTarget = null;
function focusTime() {
  const seconds = focusTarget
    ? Math.max(0, Math.ceil((focusTarget - Date.now()) / 1000))
    : focusRemaining;
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
function focusView() {
  return `${heading("ОДНА ВАЖНАЯ ЗАДАЧА", "Фокус", "Маленький шаг. Полное внимание.")}<div class="focus-card"><span class="focus-kicker">ВРЕМЯ ДЛЯ ВАШИХ ИДЕЙ</span><div class="focus-ring"><output id="focus-display" aria-live="off">${focusTime()}</output><span>минут спокойной работы</span></div><p>Уберите лишнее. Выберите одну задачу.<br>Таймер продолжит работу при переключении приложений.</p><div class="focus-actions"><button class="primary-btn" data-focus="toggle" id="focus-toggle">${focusTarget ? "Пауза" : "Начать фокус"}</button><button class="secondary-btn" data-focus="reset">Сбросить</button></div><small>Таймер работает, пока открыта эта вкладка.</small></div>`;
}
function newsView() {
  return `${heading("НА ВАШЕЙ ОРБИТЕ", "Новости", "Обновления и объявления вашего пространства.")}<div id="news-feed"><div class="empty-state"><p>Загружаем новости…</p></div></div>`;
}
async function loadNews() {
  try {
    const data = await api("/api/news/");
    if (current !== "news" || !$("#news-feed")) return;
    $("#news-feed").innerHTML = data.posts.length
      ? data.posts
          .map(
            (post) =>
              `<article class="desktop-news-post"><span>${formatDate(post.created_at)}</span><h2>${esc(post.title)}</h2><p>${esc(post.content)}</p></article>`,
          )
          .join("")
      : `<div class="empty-state">${icon("file")}<h2>Скоро здесь будет история</h2><p>Пока нет опубликованных новостей.</p></div>`;
  } catch (error) {
    if (current === "news" && $("#news-feed"))
      $("#news-feed").innerHTML =
        `<div class="empty-state"><p>${esc(error.message)}</p></div>`;
  }
}
document.addEventListener("click", (event) => {
  const calc = event.target.closest("[data-calc]");
  if (calc) calculate(calc.dataset.calc);
  const timer = event.target.closest("[data-focus]");
  if (timer) {
    if (timer.dataset.focus === "reset") {
      focusRemaining = 25 * 60;
      focusTarget = null;
    } else if (focusTarget) {
      focusRemaining = Math.max(
        0,
        Math.ceil((focusTarget - Date.now()) / 1000),
      );
      focusTarget = null;
    } else {
      if (focusRemaining <= 0) focusRemaining = 25 * 60;
      focusTarget = Date.now() + focusRemaining * 1000;
    }
    if ($("#focus-display")) $("#focus-display").textContent = focusTime();
    if ($("#focus-toggle"))
      $("#focus-toggle").textContent = focusTarget ? "Пауза" : "Начать фокус";
  }
});
setInterval(() => {
  if (focusTarget && Date.now() >= focusTarget) {
    focusTarget = null;
    focusRemaining = 0;
    toast("Время фокуса завершено. Сделайте небольшой перерыв.");
    if ($("#focus-toggle")) $("#focus-toggle").textContent = "Начать фокус";
  }
  if ($("#focus-display")) $("#focus-display").textContent = focusTime();
}, 1000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && !hasDirtyNote())
    refresh()
      .then(() => {
        if (!isAvailable(current)) openApp("home");
      })
      .catch(() => {});
});
