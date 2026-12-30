"use strict";
// Workspace 2.0 extends the original desktop without executing store-supplied code.
const extraApps = [
  ["store", "Магазин", "apps", "admin-icon"],
  ["search", "Поиск", "search", "settings-icon"],
  ["calendar", "Календарь и задачи", "calendar", "folder-icon"],
  ["markdown", "Markdown", "note", "notes-icon"],
  ["gallery", "Галерея", "grid", "admin-icon"],
  ["player", "Медиаплеер", "activity", "monitor-icon"],
  ["chat", "Чат", "user", "folder-icon"],
  ["bookmarks", "Закладки", "heart", "notes-icon"],
];
extraApps.forEach(([id, name, iconName, cls]) =>
  apps.push({ id, name, icon: iconName, cls }),
);
const optionalApps = new Set([
  "calculator",
  "focus",
  "news",
  "calendar",
  "markdown",
  "gallery",
  "player",
  "chat",
  "bookmarks",
]);
isAvailable = function (id) {
  if (
    id === "markdown" &&
    catalogState.plugins.some(
      (plugin) => plugin.slug === "notes" && !plugin.enabled,
    )
  )
    return false;
  if (optionalApps.has(id) || id.startsWith("ext-") || id.startsWith("py-"))
    return catalogState.apps.some((app) => app.slug === id);
  return !catalogState.plugins.some(
    (plugin) => plugin.slug === id && !plugin.enabled,
  );
};
formatSize = function (bytes) {
  return bytes >= 1024 ** 2
    ? `${(bytes / 1024 ** 2).toFixed(1)} МБ`
    : bytes >= 1024
      ? `${(bytes / 1024).toFixed(1)} КБ`
      : `${bytes} Б`;
};
const originalApplyCatalog = applyCatalog;
applyCatalog = function () {
  for (const app of catalogState.apps || []) {
    if (
      app.kind === "link" &&
      app.slug.startsWith("ext-") &&
      !apps.some((item) => item.id === app.slug)
    )
      apps.push({
        id: app.slug,
        name: app.name,
        icon: "external",
        cls: "admin-icon",
      });
    if (app.kind === "link" && app.slug.startsWith("ext-"))
      views[app.slug] = () => externalAppView(app);
    if (app.kind === "python" && app.slug.startsWith("py-")) {
      if (!apps.some((item) => item.id === app.slug))
        apps.push({
          id: app.slug,
          name: app.name,
          icon: "terminal",
          cls: "terminal-icon",
        });
      else apps.find((item) => item.id === app.slug).name = app.name;
      views[app.slug] = () => pythonAppView(app);
    }
  }
  originalApplyCatalog();
  for (const win of windows.values()) {
    if (win.app.startsWith("py-") && !isAvailable(win.app)) {
      win.minimized = false;
      win.root.classList.add("closed");
      win.root.querySelectorAll("iframe").forEach((frame) => frame.remove());
    }
  }
  const appearance = state.authenticated
    ? state
    : readLocal("orbit-appearance", { theme_mode: "light", accent: "#9876bd" });
  document.body.dataset.theme = appearance.theme_mode || "light";
  document.documentElement.style.setProperty(
    "--accent",
    appearance.accent || "#9876bd",
  );
  document.body.classList.toggle(
    "has-custom-wallpaper",
    !!(state.authenticated && state.custom_wallpaper),
  );
  document.documentElement.style.setProperty(
    "--custom-wallpaper",
    'url("/api/wallpaper/")',
  );
  if (state.storage) {
    $("#storage-size").textContent = formatSize(state.storage.used);
    document
      .querySelectorAll(".storage-track>span")
      .forEach(
        (el) =>
          (el.style.width =
            Math.min(100, (state.storage.used / state.storage.limit) * 100) +
            "%"),
      );
  }
  renderDock();
};
function loginPrompt() {
  return `<div class="empty-state">${icon("lock")}<h2>Это ваше личное пространство</h2><p>Войдите в учётную запись, чтобы пользоваться приложением.</p><a class="primary-btn" href="/login/">Войти →</a></div>`;
}
function externalAppView(app) {
  return `${heading("ВНЕШНЕЕ ПРИЛОЖЕНИЕ", esc(app.name), "Откроется на отдельном сайте. Правила и данные этого сайта независимы от Orbit OS.")}<section class="settings-section"><p>${esc(app.description)}</p>${safeWebUrl(app.launch_url, true) ? `<a class="primary-btn" href="${esc(app.launch_url)}" target="_blank" rel="noopener noreferrer">Открыть приложение ${icon("external")}</a>` : "<p>Адрес приложения недоступен.</p>"}</section>`;
}
function pythonAppView(app) {
  if (!state.authenticated) return loginPrompt();
  const url = "/apps/python/" + encodeURIComponent(app.slug) + "/";
  return `<div class="python-app-frame"><iframe src="${url}" title="${esc(app.name)}" referrerpolicy="same-origin"></iframe><div class="python-frame-actions"><button class="text-link" data-python-reload>Перезапустить приложение</button><a href="${url}" target="_blank" rel="noopener noreferrer">Открыть в отдельной вкладке ↗</a></div></div>`;
}
function safeWebUrl(value, httpsOnly = false) {
  try {
    const url = new URL(value);
    return (
      (httpsOnly ? ["https:"] : ["http:", "https:"]).includes(url.protocol) &&
      !url.username &&
      !url.password
    );
  } catch {
    return false;
  }
}

// Only the focused window owns canonical element IDs used by legacy modules.
const windowTemplate = $("#app-window").cloneNode(true);
let windowSerial = 0,
  windowZ = 5,
  activeWindow;
const windows = new Map();
const baseOpenApp = openApp;
function renameWindowIds(win, active) {
  for (const element of [win.root, ...win.root.querySelectorAll("[id]")]) {
    if (!element.dataset.canonicalId) element.dataset.canonicalId = element.id;
    if (element.dataset.canonicalId)
      element.id = active
        ? element.dataset.canonicalId
        : `${win.key}__${element.dataset.canonicalId}`;
  }
}
function rememberActive() {
  if (activeWindow) {
    activeWindow.note = currentNote;
  }
}
function focusWindow(win) {
  if (activeWindow && activeWindow !== win) {
    rememberActive();
    renameWindowIds(activeWindow, false);
    activeWindow.root.classList.remove("focused-window");
  }
  activeWindow = win;
  renameWindowIds(win, true);
  current = win.app;
  currentNote = win.note;
  win.root.classList.remove("closed");
  win.minimized = false;
  win.root.classList.add("focused-window");
  win.root.style.zIndex = ++windowZ;
  $("#launcher").classList.add("hidden");
  renderDock();
}
function recordWorkspace() {
  return [...windows.values()]
    .filter((win) => !win.root.classList.contains("closed"))
    .map((win) => {
      const rect = win.root.getBoundingClientRect();
      return {
        app: win.app,
        x: Math.round(rect.left),
        y: Math.round(rect.top - $(".desktop").getBoundingClientRect().top),
        w: Math.round(rect.width),
        h: Math.round(rect.height),
      };
    });
}
let layoutTimer;
function saveLayout() {
  clearTimeout(layoutTimer);
  layoutTimer = setTimeout(() => {
    const layout = recordWorkspace();
    if (state.authenticated)
      api("/api/settings/", "PATCH", { workspace: layout }).catch((error) =>
        toast(error.message),
      );
    else
      try {
        localStorage.setItem("orbit-layout", JSON.stringify(layout));
      } catch {}
  }, 700);
}
const initialRoot = $("#app-window");
const initialRect = initialRoot.getBoundingClientRect();
initialRoot.style.left = initialRect.left + "px";
initialRoot.style.transform = "none";
activeWindow = {
  key: "window" + ++windowSerial,
  root: initialRoot,
  app: "home",
  note: null,
};
windows.set("home", activeWindow);
initialRoot.classList.add("focused-window");
openApp = function (id) {
  if (!isAvailable(id)) {
    toast("Установите приложение в магазине или включите его в админке.");
    return;
  }
  if (!views[id]) return;
  const requestedNote = currentNote;
  const existing = windows.get(id);
  if (existing && existing !== activeWindow) {
    focusWindow(existing);
    if (
      (id === "notes" || id === "markdown") &&
      requestedNote &&
      requestedNote !== currentNote
    ) {
      currentNote = requestedNote;
      baseOpenApp(id);
      existing.note = currentNote;
      decorateNoteEditor();
    }
    if (
      [
        "files",
        "trash",
        "store",
        "gallery",
        "calendar",
        "bookmarks",
        "settings",
        "search",
      ].includes(id) ||
      id.startsWith("py-")
    ) {
      baseOpenApp(id);
      if (["calendar", "bookmarks"].includes(id)) loadWorkspaceApp(id);
    }
    if (id === "news") loadNews();
    if (id === "focus" && $("#focus-display"))
      $("#focus-display").textContent = focusTime();
    renderDock();
    saveLayout();
    return;
  }
  if (!existing) {
    rememberActive();
    renameWindowIds(activeWindow, false);
    activeWindow.root.classList.remove("focused-window");
    const root = windowTemplate.cloneNode(true);
    root.querySelector(".app-content").innerHTML = "";
    root.classList.remove("closed", "maximized");
    const width = Math.min(960, innerWidth - 30),
      height = Math.min(670, innerHeight - 165),
      offset = (windows.size % 5) * 22;
    Object.assign(root.style, {
      left:
        Math.max(10, Math.min(180 + offset, innerWidth - width - 12)) + "px",
      top: 35 + offset + "px",
      width: width + "px",
      height: height + "px",
      transform: "none",
    });
    const win = { key: "window" + ++windowSerial, root, app: id, note: null };
    windows.set(id, win);
    $(".desktop").appendChild(root);
    activeWindow = win;
    focusWindow(win);
  }
  activeWindow.minimized = false;
  current = id;
  baseOpenApp(id);
  activeWindow.app = id;
  activeWindow.note = currentNote;
  if (id === "notes" || id === "markdown") decorateNoteEditor();
  if (id === "settings") decorateSettings();
  if (["calendar", "bookmarks", "chat"].includes(id)) loadWorkspaceApp(id);
  renderDock();
  saveLayout();
};
function workspaceContent(id) {
  return windows.get(id)?.root.querySelector(".app-content");
}
function renderDock() {
  const dock = $(".dock");
  if (!dock) return;
  let pins = state.authenticated
    ? state.pinned_apps
    : readLocal("orbit-pins", []);
  if (!pins?.length)
    pins = [
      "home",
      "files",
      "notes",
      "terminal",
      "monitor",
      "settings",
      "store",
    ];
  const items = pins
    .map((id) => apps.find((app) => app.id === id))
    .filter((app) => app && isAvailable(app.id));
  dock.innerHTML = `<button class="dock-launcher" data-action="launcher" aria-label="Все приложения">${icon("apps")}</button><span class="dock-divider"></span>${items.map((app) => `<button class="dock-item" data-open="${esc(app.id)}" data-tip="${esc(app.name)}"><span class="dock-icon ${app.cls}">${icon(app.icon)}</span>${windows.has(app.id) ? '<span class="running-dot"></span>' : ""}</button>`).join("")}<span class="dock-divider"></span><button class="dock-item" data-ws="arrange" data-tip="Окна рядом"><span class="dock-icon settings-icon">${icon("grid")}</span></button>`;
}
const baseAppTiles = appTiles;
appTiles = function (list) {
  const pins =
    (state.authenticated ? state.pinned_apps : readLocal("orbit-pins", [])) ||
    [];
  return list
    .map(
      (app) =>
        `<div class="app-cell">${baseAppTiles([app])}<button class="pin-toggle ${pins.includes(app.id) ? "pinned" : ""}" data-ws="pin" data-app="${esc(app.id)}" title="Закрепить / убрать с панели задач" aria-label="Закрепить ${esc(app.name)}">${pins.includes(app.id) ? "★" : "☆"}</button></div>`,
    )
    .join("");
};
let windowDrag;
document.addEventListener(
  "pointerdown",
  (event) => {
    const root = event.target.closest(".app-window");
    if (!root) return;
    const win = [...windows.values()].find((item) => item.root === root);
    if (!win) return;
    if (win !== activeWindow) focusWindow(win);
    const chrome = event.target.closest(".window-chrome");
    if (
      chrome &&
      !event.target.closest("button") &&
      !root.classList.contains("maximized") &&
      innerWidth > 650
    ) {
      event.stopImmediatePropagation();
      const rect = root.getBoundingClientRect();
      windowDrag = {
        win,
        x: event.clientX,
        y: event.clientY,
        left: rect.left,
        top: rect.top - $(".desktop").getBoundingClientRect().top,
      };
      root.style.transform = "none";
      event.preventDefault();
    }
  },
  true,
);
document.addEventListener("pointermove", (event) => {
  if (windowDrag) {
    const { win, x, y, left, top } = windowDrag;
    win.root.style.left =
      Math.max(0, Math.min(innerWidth - 180, left + event.clientX - x)) + "px";
    win.root.style.top =
      Math.max(0, Math.min(innerHeight - 150, top + event.clientY - y)) + "px";
  }
});
document.addEventListener("pointerup", () => {
  if (windowDrag) {
    windowDrag = null;
    saveLayout();
  }
});
document.addEventListener("focusin", (event) => {
  const root = event.target.closest(".app-window");
  const win = [...windows.values()].find((item) => item.root === root);
  if (win && win !== activeWindow) focusWindow(win);
});
document.addEventListener(
  "click",
  (event) => {
    const close = event.target.closest(
      '[data-action="close"],[data-action="minimize"]',
    );
    if (close) {
      const root = close.closest(".app-window");
      const target = [...windows.values()].find((win) => win.root === root);
      if (target && target !== activeWindow) focusWindow(target);
      activeWindow.minimized = close.dataset.action === "minimize";
      event.stopImmediatePropagation();
      activeWindow.root.classList.add("closed");
      saveLayout();
      renderDock();
    }
    const maximize = event.target.closest('[data-action="maximize"]');
    if (maximize) setTimeout(saveLayout, 30);
  },
  true,
);
document.addEventListener(
  "dblclick",
  (event) => {
    const chrome = event.target.closest(".window-chrome");
    if (chrome && !event.target.closest("button")) {
      event.stopImmediatePropagation();
      activeWindow.root.classList.toggle("maximized");
      saveLayout();
    }
  },
  true,
);

// Autosave is serialized per record, captures the record ID, and preserves failed drafts in memory.
const drafts = new Map();
function queueSave(type, id, data, label) {
  const key = type + ":" + id;
  let draft = drafts.get(key);
  if (!draft) {
    draft = { type, id, data, generation: 0, running: false, label };
    drafts.set(key, draft);
  }
  draft.data = data;
  draft.generation++;
  clearTimeout(draft.timer);
  draft.timer = setTimeout(() => flushDraft(key), 850);
  const obj = (type === "notes" ? getNotes() : getFiles()).find(
    (item) => String(item.id) === String(id),
  );
  if (obj) Object.assign(obj, data);
  if (label) label.textContent = "Сохраняем…";
}
function flushDraft(key) {
  const draft = drafts.get(key);
  if (!draft) return Promise.resolve();
  if (draft.running) return draft.promise;
  clearTimeout(draft.timer);
  draft.running = true;
  const generation = draft.generation;
  const payload = { ...draft.data };
  draft.promise = (async () => {
    try {
      if (state.authenticated)
        await api(`/api/${draft.type}/${draft.id}/`, "PATCH", payload);
      else persistLocal();
      if (generation === draft.generation) {
        drafts.delete(key);
        const obj = (draft.type === "notes" ? getNotes() : getFiles()).find(
          (item) => String(item.id) === String(draft.id),
        );
        if (obj) {
          obj.byte_size = new Blob([payload.content || ""]).size;
          obj.updated_at = new Date().toISOString();
        }
        if (draft.label?.isConnected)
          draft.label.textContent = state.authenticated
            ? "Сохранено на сервере"
            : "Сохранено в браузере";
        if (current === "files") renderFileGrid();
      } else draft.timer = setTimeout(() => flushDraft(key), 100);
    } catch (error) {
      if (draft.label?.isConnected)
        draft.label.textContent = "Не сохранено — нажмите «Сохранить»";
      toast(error.message);
    } finally {
      draft.running = false;
    }
  })();
  return draft.promise;
}
// Server refreshes must never overwrite an unsaved local edit.
const baseRefresh = refresh;
refresh = async function () {
  await baseRefresh();
  for (const draft of drafts.values()) {
    const obj = (draft.type === "notes" ? getNotes() : getFiles()).find(
      (item) => String(item.id) === String(draft.id),
    );
    if (obj) Object.assign(obj, draft.data);
  }
};
// The legacy explicit-save handler is replaced so it cannot race with autosave.
document.addEventListener(
  "submit",
  async (event) => {
    const form = event.target;
    if (form.id !== "edit-file-form") return;
    event.preventDefault();
    event.stopImmediatePropagation();
    const key = "files:" + form.dataset.id;
    queueSave(
      "files",
      form.dataset.id,
      {
        name: form.elements.name.value.trim() || "Без названия",
        content: form.elements.content.value,
      },
      form.querySelector("[data-autosave]"),
    );
    await flushDraft(key);
    if (drafts.has(key)) await flushDraft(key);
    if (drafts.has(key)) return;
    closeModal();
    if (current === "files") renderFileGrid();
    toast("Файл сохранён");
  },
  true,
);
window.addEventListener("beforeunload", (event) => {
  if (drafts.size) {
    event.preventDefault();
    event.returnValue = "";
  }
});
document.addEventListener("input", (event) => {
  const editor = event.target.closest(".note-editor");
  if (editor) {
    const root = editor.closest(".app-window");
    const win = [...windows.values()].find((item) => item.root === root);
    const id = win?.note ?? currentNote;
    if (id)
      queueSave(
        "notes",
        id,
        {
          title: editor.querySelector("input").value.trim() || "Без названия",
          content: editor.querySelector("textarea").value,
        },
        editor.querySelector(
          '#note-save-state,[data-canonical-id="note-save-state"]',
        ),
      );
  }
  const form = event.target.closest("#edit-file-form");
  if (form) {
    let label = form.querySelector("[data-autosave]");
    if (!label) {
      label = document.createElement("p");
      label.dataset.autosave = "";
      label.className = "settings-info";
      form.appendChild(label);
    }
    queueSave(
      "files",
      form.dataset.id,
      {
        name: form.elements.name.value.trim() || "Без названия",
        content: form.elements.content.value,
      },
      label,
    );
  }
});
saveNote = async function () {
  const key = "notes:" + currentNote;
  if (drafts.has(key)) await flushDraft(key);
  else toast("Изменения уже сохранены");
};
const baseEditFile = editFile;
editFile = function (id) {
  const file = getFiles().find((item) => String(item.id) === String(id));
  if (!file) return;
  if (file.blob) {
    const url = esc(file.url);
    let preview = "";
    if (file.media_type.startsWith("image/"))
      preview = `<img class="file-preview-image" src="${url}" alt="${esc(file.name)}">`;
    else if (file.media_type === "application/pdf")
      preview = `<iframe class="pdf-preview" src="${url}" title="${esc(file.name)}"></iframe>`;
    else if (file.media_type.startsWith("audio/"))
      preview = `<audio controls src="${url}"></audio>`;
    else if (file.media_type.startsWith("video/"))
      preview = `<video controls src="${url}"></video>`;
    modal(
      `<h2>${esc(file.name)}</h2>${preview || "<p>Этот формат можно скачать и открыть на компьютере.</p>"}<div class="modal-actions"><button class="secondary-btn" data-ws="share" data-id="${file.id}">Поделиться</button><a class="primary-btn" href="${url}?download=1">Скачать</a><button class="secondary-btn" data-action="close-modal">Закрыть</button></div>`,
    );
    return;
  }
  baseEditFile(id);
  const actions = $("#edit-file-form .modal-actions");
  if (state.authenticated)
    actions.insertAdjacentHTML(
      "beforebegin",
      `<div class="editor-tools"><button type="button" class="text-link" data-ws="versions" data-id="${file.id}">История версий</button><button type="button" class="text-link" data-ws="share" data-id="${file.id}">Поделиться</button></div>`,
    );
};
function decorateNoteEditor() {
  const editor = activeWindow.root.querySelector(".note-editor");
  if (!editor) return;
  editor.insertAdjacentHTML(
    "beforeend",
    '<div class="editor-tools"><button class="secondary-btn" data-ws="markdown-preview">Предпросмотр Markdown</button><span class="settings-info">Автосохранение включено</span></div><div class="markdown-preview hidden"></div>',
  );
}
const baseNotesView = notesView;
views.markdown = () => (state.authenticated ? baseNotesView() : loginPrompt());

// Files and nested logical directories. Uploads never map user paths onto server paths.
let currentFolder = "";
views.files = function () {
  return `${heading("ВАШЕ ХРАНИЛИЩЕ", "Мои файлы", state.storage ? `${formatSize(state.storage.used)} из ${formatSize(state.storage.limit)} · загрузка до ${formatSize(state.storage.upload_limit)}` : "Текстовые файлы в этом браузере.", `<button class="primary-btn" data-action="new-file">${icon("plus")} Файл</button>`)}<div class="workspace-file-toolbar"><label class="search-box">${icon("search")}<input id="file-search" placeholder="Найти файл…"></label><button class="secondary-btn" data-ws="folder-new">+ Папка</button><label class="secondary-btn upload-button">Загрузить<input id="workspace-upload" type="file" multiple hidden></label></div><div class="folder-breadcrumb"><button data-ws-folder="">Все файлы</button>${
    currentFolder
      ? currentFolder
          .split("/")
          .map(
            (part, index, parts) =>
              `<span>/</span><button data-ws-folder="${esc(parts.slice(0, index + 1).join("/"))}">${esc(part)}</button>`,
          )
          .join("")
      : ""
  }</div><div class="file-drop-hint">Перетащите файлы сюда для загрузки или на папку для перемещения</div><div id="files-grid" class="files-grid"></div>`;
};
newFile = function () {
  const folders = state.authenticated
    ? (state.folders || []).map((item) => item.path)
    : [...new Set(getFiles().map((item) => item.folder))];
  modal(
    `<h2>Новый файл</h2><form id="new-file-form"><label>Название</label><input class="field" name="name" maxlength="150" required placeholder="Мой документ.txt"><label>Папка</label><input class="field" name="folder" list="new-file-folders" value="${esc(currentFolder || "Документы")}" maxlength="240" required><datalist id="new-file-folders">${folders.map((path) => `<option value="${esc(path)}"></option>`).join("")}</datalist><div class="modal-actions"><button type="button" class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn">Создать файл</button></div></form>`,
  );
};
renderFileGrid = function (query = "") {
  const grid = $("#files-grid");
  if (!grid) return;
  const folders = state.authenticated
    ? state.folders || []
    : [...new Set(localFiles.map((file) => file.folder))].map((path, id) => ({
        id,
        path,
      }));
  const subfolders = folders.filter((item) => {
    const parent = item.path.includes("/")
      ? item.path.slice(0, item.path.lastIndexOf("/"))
      : "";
    return (
      parent === currentFolder &&
      item.path.toLowerCase().includes(query.toLowerCase())
    );
  });
  const files = getFiles().filter(
    (file) =>
      (!currentFolder || file.folder === currentFolder) &&
      file.name.toLowerCase().includes(query.toLowerCase()),
  );
  grid.innerHTML =
    subfolders
      .map(
        (item) =>
          `<div class="folder-tile" data-drop-folder="${esc(item.path)}"><button data-ws-folder="${esc(item.path)}"><span class="folder-big">${icon("folder")}</span><strong>${esc(item.path.split("/").pop())}</strong></button>${state.authenticated ? `<div class="tile-actions"><button data-ws="folder-rename" data-id="${item.id}" data-path="${esc(item.path)}" title="Переименовать">✎</button><button data-ws="folder-delete" data-id="${item.id}" title="Удалить папку">${icon("trash")}</button></div>` : ""}</div>`,
      )
      .join("") +
    files
      .map(
        (file) =>
          `<div class="file-tile" tabindex="0" role="button" draggable="${state.authenticated}" data-drag-file="${esc(file.id)}" data-file="${esc(file.id)}"><button class="file-tile-delete" data-delete-file="${esc(file.id)}" aria-label="Удалить файл">${icon("trash")}</button><span class="file-symbol">${icon(file.media_type?.startsWith("image/") ? "grid" : "file")}</span><strong>${esc(file.name)}</strong><small>${formatSize(file.byte_size ?? new Blob([file.content]).size)} · ${formatDate(file.updated_at)}</small>${state.authenticated ? `<div class="tile-actions"><button data-ws="move" data-id="${file.id}">Переместить</button><button data-ws="share" data-id="${file.id}">Ссылка</button></div>` : ""}</div>`,
      )
      .join("");
  if (!subfolders.length && !files.length)
    grid.innerHTML =
      '<div class="empty-state" style="grid-column:1/-1"><h2>Здесь пока тихо</h2><p>Создайте документ, папку или загрузите файл.</p></div>';
};
const originalNewFile = newFile;
newFile = function () {
  originalNewFile();
  const select = $("#new-file-form select");
  if (
    select &&
    currentFolder &&
    !Array.from(select.options).some((item) => item.value === currentFolder)
  ) {
    const option = new Option(currentFolder, currentFolder, true, true);
    select.add(option);
  }
  if (select && currentFolder) select.value = currentFolder;
};
const baseTrashView = trashView;
views.trash = function () {
  if (!state.authenticated) return baseTrashView();
  const trash = state.trash || { files: [], notes: [] };
  return `${heading("НИЧЕГО НЕ ПРОПАДАЕТ", "Корзина", "Файлы и заметки можно восстановить. Место освободится после окончательного удаления.")}<div class="trash-items">${
    [
      ["files", trash.files],
      ["notes", trash.notes],
    ]
      .flatMap(([kind, items]) =>
        items.map(
          (item) =>
            `<div class="trash-item"><span class="file-symbol">${icon(kind === "files" ? "file" : "note")}</span><div><strong>${esc(item.name || item.title)}</strong><small>${kind === "files" ? esc(item.folder) : "Заметка"}</small></div><button class="secondary-btn" data-ws="restore" data-kind="${kind}" data-id="${item.id}">Восстановить</button><button class="quiet-danger" data-ws="purge" data-kind="${kind}" data-id="${item.id}">Удалить</button></div>`,
        ),
      )
      .join("") ||
    '<div class="empty-state"><h2>Корзина пуста</h2><p>Здесь будут удалённые файлы и заметки.</p></div>'
  }</div>`;
};
confirmDelete = function (type, id) {
  modal(
    `<h2>Переместить в корзину?</h2><p>${state.authenticated ? "Файл или заметку можно будет восстановить." : "Гостевой файл попадёт в локальную корзину; заметка будет удалена."}</p><div class="modal-actions"><button class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn" data-confirm-delete="${type}" data-id="${esc(id)}">В корзину</button></div>`,
  );
};
async function uploadFiles(files, path = currentFolder || "Документы") {
  if (!state.authenticated) {
    toast("Для загрузки файлов войдите в аккаунт.");
    return;
  }
  for (const file of files) {
    const body = new FormData();
    body.append("file", file);
    body.append("folder", path);
    const response = await fetch("/api/upload/", {
      method: "POST",
      headers: { "X-CSRFToken": csrf() },
      body,
    });
    const data = await response
      .json()
      .catch(() => ({ error: "Не удалось обработать ответ сервера." }));
    if (!response.ok) throw Error(data.error || "Не удалось загрузить файл.");
  }
  await refresh();
  openApp("files");
  toast("Файлы загружены");
}
async function multipart(url, file) {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(url, {
    method: "POST",
    headers: { "X-CSRFToken": csrf() },
    body,
  });
  const data = await response
    .json()
    .catch(() => ({ error: "Не удалось обработать ответ сервера." }));
  if (!response.ok) throw Error(data.error || "Ошибка загрузки");
  return data;
}

// Personal app store, global search, gallery and player.
views.store = function () {
  return `${heading("НОВОЕ НА ВАШЕЙ ОРБИТЕ", "Магазин приложений", "Устанавливайте только то, что нужно вам.")}<label class="search-box"><input data-store-search placeholder="Найти приложение…"></label><div class="personal-store">${(catalogState.store || []).map((app) => `<article class="store-card" data-store-name="${esc(app.name.toLowerCase())}">${app.screenshot_url && safeWebUrl(app.screenshot_url, true) ? `<img src="${esc(app.screenshot_url)}" alt="Скриншот" loading="lazy" referrerpolicy="no-referrer">` : ""}<span class="store-kind">${app.kind === "python" ? "PYTHON · .py" : app.kind === "link" ? "ВНЕШНИЙ САЙТ" : "ORBIT ESSENTIALS"} · v${esc(app.version)}</span><h2>${esc(app.name)}</h2><p>${esc(app.description)}</p><details><summary>Что нового</summary><p>${esc(app.changelog || "Первый выпуск.")}</p></details><button class="${app.installed ? "secondary-btn" : "primary-btn"}" data-ws="app-install" data-app="${esc(app.slug)}" data-installed="${app.installed}">${app.installed ? "Убрать из моих приложений" : "Установить себе"}</button>${app.installed ? `<button class="text-link" data-open="${esc(app.slug)}">Открыть →</button>` : ""}</article>`).join("")}</div>`;
};
views.search = function () {
  return `${heading("ОДИН ПОИСК", "Найти в пространстве", "Файлы, заметки, приложения и опубликованные новости.")}<label class="search-box"><input data-global-search placeholder="Введите хотя бы два символа…" autofocus></label><div class="global-results"></div>${!state.authenticated ? loginPrompt() : ""}`;
};
views.gallery = function () {
  if (!state.authenticated) return loginPrompt();
  const pictures = getFiles().filter(
    (file) => file.blob && file.media_type.startsWith("image/"),
  );
  return `${heading("ВАШИ МОМЕНТЫ", "Галерея", "Изображения из личного хранилища.")}<div class="gallery-grid">${pictures.map((file) => `<button data-file="${file.id}"><img src="${esc(file.url)}" alt="${esc(file.name)}" loading="lazy"><span>${esc(file.name)}</span></button>`).join("") || '<p class="settings-info">Загрузите фотографии в «Мои файлы», чтобы увидеть их здесь.</p>'}</div>`;
};
views.player = function () {
  if (!state.authenticated) return loginPrompt();
  const media = getFiles().filter(
    (file) => file.blob && /^(audio|video)\//.test(file.media_type),
  );
  return `${heading("СВОЙ РИТМ", "Медиаплеер", "Личные аудио и видео.")}<div class="media-list">${media.map((file) => `<article><h2>${esc(file.name)}</h2>${file.media_type.startsWith("video/") ? `<video controls preload="metadata" src="${esc(file.url)}"></video>` : `<audio controls preload="metadata" src="${esc(file.url)}"></audio>`}</article>`).join("") || '<p class="settings-info">Загрузите MP3, OGG, WAV, MP4 или WebM в «Мои файлы».</p>'}</div>`;
};

// Calendar/tasks, grouped bookmarks, and private chat.
let calendarEntries = [],
  bookmarkItems = [],
  chatPeer = "",
  calendarDay = "";
views.calendar = () =>
  `${heading("ВАШЕ ВРЕМЯ", "Календарь и задачи", "Дела, события и напоминания в открытой вкладке.", `<button class="primary-btn" data-ws="event-new">+ Событие</button>`)}${state.authenticated ? '<div data-calendar-body><p class="settings-info">Загрузка…</p></div>' : loginPrompt()}`;
views.bookmarks = () =>
  `${heading("СОХРАНИТЬ НА ПОТОМ", "Закладки", "Ваши полезные места в интернете.", `<button class="primary-btn" data-ws="bookmark-new">+ Закладка</button>`)}${state.authenticated ? '<label class="search-box"><input data-bookmark-search placeholder="Найти ссылку или папку…"></label><div data-bookmarks-body></div>' : loginPrompt()}`;
views.chat = () =>
  `${heading("БЛИЖЕ ДРУГ К ДРУГУ", "Чат", "Личные сообщения внутри вашего сервера.")} ${state.authenticated ? '<div class="chat-app"><select class="field" data-chat-peer aria-label="Собеседник"></select><div class="chat-messages" data-chat-messages></div><form data-chat-form><input class="field" name="content" maxlength="2000" autocomplete="off" placeholder="Написать сообщение…" required><button class="primary-btn">Отправить</button></form></div>' : loginPrompt()}`;
async function loadWorkspaceApp(id) {
  if (!state.authenticated) return;
  try {
    if (id === "calendar") {
      calendarEntries = (await api("/api/calendar/")).entries;
      renderCalendar();
    }
    if (id === "bookmarks") {
      bookmarkItems = (await api("/api/bookmarks/")).bookmarks;
      renderBookmarks();
    }
    if (id === "chat") await loadChat();
  } catch (error) {
    toast(error.message);
  }
}
function renderCalendar() {
  const root = workspaceContent("calendar")?.querySelector(
    "[data-calendar-body]",
  );
  if (!root) return;
  const now = new Date(),
    year = now.getFullYear(),
    month = now.getMonth(),
    first = (new Date(year, month, 1).getDay() + 6) % 7,
    days = new Date(year, month + 1, 0).getDate();
  root.innerHTML = `<div class="calendar-month-title">${now.toLocaleDateString("ru-RU", { month: "long", year: "numeric" })}<button class="text-link" data-calendar-day="">Все события</button></div><div class="calendar-month">${["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((day) => `<span>${day}</span>`).join("")}${"<span></span>".repeat(first)}${Array.from(
    { length: days },
    (_, index) => {
      const date = `${year}-${String(month + 1).padStart(2, "0")}-${String(index + 1).padStart(2, "0")}`;
      const has = calendarEntries.some(
        (entry) => localDateKey(entry.starts_at) === date,
      );
      return `<button class="${index + 1 === now.getDate() ? "today" : ""} ${calendarDay === date ? "selected" : ""}" data-calendar-day="${date}">${index + 1}${has ? "<i></i>" : ""}</button>`;
    },
  ).join("")}</div><div class="calendar-events">${
    calendarEntries
      .filter(
        (entry) =>
          !calendarDay || localDateKey(entry.starts_at) === calendarDay,
      )
      .map(
        (entry) =>
          `<article class="calendar-event ${entry.completed ? "completed" : ""}"><button class="task-checkbox" data-ws="event-complete" data-id="${entry.id}">${entry.completed ? "✓" : entry.is_task ? "□" : "○"}</button><div><h3>${esc(entry.title)}</h3><small>${new Date(entry.starts_at).toLocaleString("ru-RU", { dateStyle: "medium", timeStyle: "short" })}${entry.reminder_at ? " · напоминание" : ""}</small>${entry.description ? `<p>${esc(entry.description)}</p>` : ""}</div><button class="text-link" data-ws="event-edit" data-id="${entry.id}">✎</button><button class="quiet-danger" data-ws="event-delete" data-id="${entry.id}">×</button></article>`,
      )
      .join("") ||
    '<p class="settings-info">На эту дату пока ничего не запланировано.</p>'
  }</div>`;
}
function localDateKey(value) {
  const date = new Date(value);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}
function dateInput(value) {
  if (!value) return "";
  const date = new Date(value);
  return `${localDateKey(date)}T${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}
function eventForm(id) {
  const entry = calendarEntries.find((item) => item.id === Number(id));
  modal(
    `<h2>${entry ? "Изменить" : "Новое"} событие</h2><form data-event-form data-id="${entry?.id || ""}"><label>Название</label><input class="field" name="title" value="${esc(entry?.title || "")}" maxlength="160" required><label>Дата и время</label><input class="field" type="datetime-local" name="starts_at" value="${dateInput(entry?.starts_at || new Date())}" required><label>Напомнить (пока открыта вкладка)</label><input class="field" type="datetime-local" name="reminder_at" value="${dateInput(entry?.reminder_at)}"><label><input name="is_task" type="checkbox" ${entry?.is_task ? "checked" : ""}> Это задача</label><label>Описание</label><textarea class="field" name="description" rows="3">${esc(entry?.description || "")}</textarea><div class="modal-actions"><button type="button" class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn">Сохранить</button></div></form>`,
  );
}
function renderBookmarks(query = "") {
  const root = workspaceContent("bookmarks")?.querySelector(
    "[data-bookmarks-body]",
  );
  if (!root) return;
  const items = bookmarkItems.filter((item) =>
    (item.title + " " + item.category + " " + item.url)
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  const categories = [...new Set(items.map((item) => item.category))];
  root.innerHTML =
    categories
      .map(
        (category) =>
          `<h2 class="bookmark-category">${esc(category)}</h2><div class="bookmark-grid">${items
            .filter((item) => item.category === category)
            .map(
              (item) =>
                `<article><a href="${safeWebUrl(item.url) ? esc(item.url) : "#"}" target="_blank" rel="noopener noreferrer"><strong>${esc(item.title)}</strong><small>${esc(item.url)}</small></a><button class="text-link" data-ws="bookmark-edit" data-id="${item.id}">Изменить</button><button class="quiet-danger" data-ws="bookmark-delete" data-id="${item.id}">Удалить</button></article>`,
            )
            .join("")}</div>`,
      )
      .join("") ||
    '<div class="empty-state"><h2>Сохраните полезную ссылку</h2><p>Закладки можно распределять по папкам.</p></div>';
}
function bookmarkForm(id) {
  const item = bookmarkItems.find((entry) => entry.id === Number(id));
  modal(
    `<h2>${item ? "Изменить" : "Новая"} закладка</h2><form data-bookmark-form data-id="${item?.id || ""}"><label>Название</label><input class="field" name="title" value="${esc(item?.title || "")}" maxlength="150" required><label>Адрес HTTP / HTTPS</label><input class="field" name="url" type="url" value="${esc(item?.url || "https://")}" required><label>Папка</label><input class="field" name="category" value="${esc(item?.category || "Избранное")}" maxlength="80"><div class="modal-actions"><button type="button" class="secondary-btn" data-action="close-modal">Отмена</button><button class="primary-btn">Сохранить</button></div></form>`,
  );
}
let chatLoading = false;
async function loadChat() {
  if (chatLoading) return;
  const root = workspaceContent("chat");
  if (!root || !state.authenticated) return;
  chatLoading = true;
  try {
    const data = await api(
      "/api/chat/" + (chatPeer ? "?with=" + encodeURIComponent(chatPeer) : ""),
    );
    const select = root.querySelector("[data-chat-peer]");
    if (!select) return;
    const valid = data.users.some((user) => String(user.id) === chatPeer);
    if (!valid) chatPeer = String(data.users[0]?.id || "");
    select.innerHTML =
      data.users
        .map(
          (user) =>
            `<option value="${user.id}" ${String(user.id) === chatPeer ? "selected" : ""}>${esc(user.name)}</option>`,
        )
        .join("") || "<option>Пока нет собеседников</option>";
    const box = root.querySelector("[data-chat-messages]");
    const atBottom = box.scrollTop + box.clientHeight >= box.scrollHeight - 40;
    box.innerHTML =
      data.messages
        .map(
          (message) =>
            `<div class="chat-bubble ${message.sender_id === data.self ? "own" : ""}"><p>${esc(message.content)}</p><small>${new Date(message.created_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</small></div>`,
        )
        .join("") ||
      '<p class="settings-info">Начните разговор. Сообщения доступны только вам, собеседнику и администраторам базы.</p>';
    if (atBottom) box.scrollTop = box.scrollHeight;
    if (!valid && chatPeer) {
      chatLoading = false;
      await loadChat();
    }
  } finally {
    chatLoading = false;
  }
}
setInterval(() => {
  if (
    !document.hidden &&
    windows.get("chat") &&
    !windows.get("chat").root.classList.contains("closed")
  )
    loadChat().catch(() => {});
}, 5000);

const originalSettingsView = views.settings;
views.settings = function () {
  return (
    originalSettingsView() +
    `<section class="settings-section"><h2>Внешний вид</h2><div class="appearance-row"><button class="secondary-btn" data-ws="appearance" data-mode="light">☼ Светлая</button><button class="secondary-btn" data-ws="appearance" data-mode="dark">☾ Тёмная</button><label>Акцент <input type="color" data-accent value="${esc(state.accent || "#9876bd")}"></label></div><div class="appearance-row"><label class="secondary-btn upload-button">Свои обои<input type="file" data-wallpaper-upload accept="image/png,image/jpeg,image/webp" hidden></label>${state.custom_wallpaper ? '<button class="secondary-btn" data-ws="wallpaper-clear">Убрать обои</button>' : ""}</div></section><section class="settings-section"><h2>Безопасность и уведомления</h2><p>Пароль, почта и двухфакторная проверка на отдельной защищённой странице.</p><a class="primary-btn" href="/account/security/">Безопасность аккаунта</a> <button class="secondary-btn" data-ws="notifications-permission">Включить напоминания браузера</button></section>`
  );
};
function decorateSettings() {}
async function setAppearance(data) {
  if (state.authenticated) {
    await api("/api/settings/", "PATCH", data);
    Object.assign(state, data);
  } else {
    const value = readLocal("orbit-appearance", {});
    Object.assign(value, data);
    localStorage.setItem("orbit-appearance", JSON.stringify(value));
  }
  applyCatalog();
}
let searchTimer;
document.addEventListener("input", (event) => {
  if (event.target.matches("[data-store-search]")) {
    const query = event.target.value.toLowerCase();
    workspaceContent("store")
      .querySelectorAll("[data-store-name]")
      .forEach((card) =>
        card.classList.toggle(
          "hidden",
          !card.dataset.storeName.includes(query),
        ),
      );
  }
  if (event.target.matches("[data-bookmark-search]"))
    renderBookmarks(event.target.value);
  if (event.target.matches("[data-global-search]")) {
    clearTimeout(searchTimer);
    const query = event.target.value;
    searchTimer = setTimeout(async () => {
      if (!state.authenticated) return;
      try {
        const data = await api("/api/search/?q=" + encodeURIComponent(query));
        const root =
          workspaceContent("search")?.querySelector(".global-results");
        if (!root) return;
        root.innerHTML =
          `${data.files.length ? "<h2>Файлы</h2>" : ""}${data.files.map((item) => `<button data-ws="search-file" data-id="${item.id}">${icon("file")}<span>${esc(item.name)}<small>${esc(item.folder)}</small></span></button>`).join("")}${data.notes.length ? "<h2>Заметки</h2>" : ""}${data.notes.map((item) => `<button data-ws="search-note" data-id="${item.id}">${icon("note")}${esc(item.title)}</button>`).join("")}${data.apps.length ? "<h2>Приложения</h2>" : ""}${data.apps.map((item) => `<button data-open="${isAvailable(item.slug) ? esc(item.slug) : "store"}">${icon("apps")}${esc(item.name)}</button>`).join("")}${data.news.length ? "<h2>Новости</h2>" : ""}${data.news.map((item) => `<button data-open="${isAvailable("news") ? "news" : "store"}">${icon("file")}${esc(item.title)}</button>`).join("")}` ||
          '<p class="settings-info">Ничего не найдено.</p>';
      } catch (error) {
        toast(error.message);
      }
    }, 300);
  }
});
document.addEventListener("change", async (event) => {
  try {
    if (event.target.id === "workspace-upload")
      await uploadFiles(event.target.files);
    if (event.target.matches("[data-accent]"))
      await setAppearance({ accent: event.target.value });
    if (event.target.matches("[data-wallpaper-upload]")) {
      if (!state.authenticated) {
        toast("Войдите для загрузки обоев.");
        return;
      }
      await multipart("/api/wallpaper/", event.target.files[0]);
      await refresh();
      toast("Обои обновлены");
    }
    if (event.target.matches("[data-chat-peer]")) {
      chatPeer = event.target.value;
      await loadChat();
    }
  } catch (error) {
    toast(error.message);
  }
});
document.addEventListener("dragstart", (event) => {
  const tile = event.target.closest("[data-drag-file]");
  if (tile)
    event.dataTransfer.setData(
      "application/x-orbit-file",
      tile.dataset.dragFile,
    );
});
document.addEventListener("dragover", (event) => {
  if (
    event.target.closest(".app-window .files-grid") ||
    event.target.closest("[data-drop-folder]")
  )
    event.preventDefault();
});
document.addEventListener("drop", async (event) => {
  const grid = event.target.closest(".app-window .files-grid");
  if (!grid) return;
  event.preventDefault();
  try {
    const path =
      event.target.closest("[data-drop-folder]")?.dataset.dropFolder ||
      currentFolder ||
      "Документы";
    const id = event.dataTransfer.getData("application/x-orbit-file");
    if (id) {
      await api(`/api/files/${id}/`, "PATCH", { folder: path });
      await refresh();
      openApp("files");
    } else if (event.dataTransfer.files.length)
      await uploadFiles(event.dataTransfer.files, path);
  } catch (error) {
    toast(error.message);
  }
});

async function shareModal(id) {
  const data = await api(`/api/files/${id}/shares/`);
  modal(
    `<h2>Поделиться файлом</h2><p>Ссылку сможет открыть любой, у кого она есть. После истечения срока или отзыва доступ закроется.</p><form data-share-form data-id="${id}"><label>Срок</label><select name="hours" class="field"><option value="1">1 час</option><option value="24" selected>24 часа</option><option value="168">7 дней</option><option value="720">30 дней</option></select><button class="primary-btn" style="margin-top:12px">Создать ссылку</button></form><div class="share-links">${data.links.map((link) => `<div><input class="field" readonly value="${esc(location.origin + link.url)}" aria-label="Ссылка для общего доступа"><small>До ${new Date(link.expires_at).toLocaleString("ru-RU")}</small><button class="text-link" data-ws="share-revoke" data-token="${link.token}" data-id="${id}">Отозвать</button></div>`).join("")}</div><div class="modal-actions"><button class="secondary-btn" data-action="close-modal">Закрыть</button></div>`,
  );
}
async function versionsModal(id) {
  await flushDraft("files:" + id);
  if (drafts.has("files:" + id)) {
    toast("Дождитесь сохранения текущей версии и повторите.");
    return;
  }
  const data = await api(`/api/files/${id}/versions/`);
  modal(
    `<h2>История версий</h2><p>Храним до 20 предыдущих версий. История занимает место в вашей квоте.</p><div class="version-list">${data.versions.map((version) => `<article><b>${new Date(version.created_at).toLocaleString("ru-RU")}</b><p>${esc(version.content.slice(0, 160))}</p><button class="secondary-btn" data-ws="version-restore" data-id="${id}" data-version="${version.id}">Восстановить</button></article>`).join("") || "<p>Предыдущих версий пока нет.</p>"}</div><div class="modal-actions"><button class="secondary-btn" data-ws="versions-clear" data-id="${id}">Очистить историю</button><button class="primary-btn" data-action="close-modal">Закрыть</button></div>`,
  );
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest(
    "[data-ws],[data-ws-folder],[data-calendar-day]",
  );
  if (!button) return;
  try {
    if (button.hasAttribute("data-ws-folder")) {
      currentFolder = button.dataset.wsFolder;
      openApp("files");
      return;
    }
    if (button.hasAttribute("data-calendar-day")) {
      calendarDay = button.dataset.calendarDay;
      renderCalendar();
      return;
    }
    const id = button.dataset.id;
    switch (button.dataset.ws) {
      case "arrange": {
        const visible = [...windows.values()].filter(
          (win) => !win.root.classList.contains("closed"),
        );
        const cols = innerWidth > 900 ? Math.min(2, visible.length) : 1;
        visible.forEach((win, index) => {
          win.root.classList.remove("maximized");
          Object.assign(win.root.style, {
            left: 12 + ((index % cols) * (innerWidth - 24)) / cols + "px",
            top: 18 + Math.floor(index / cols) * 24 + "px",
            width: (innerWidth - 36) / cols + "px",
            height: Math.min(690, innerHeight - 180) + "px",
            transform: "none",
          });
        });
        saveLayout();
        break;
      }
      case "pin": {
        let pins =
          (state.authenticated
            ? state.pinned_apps
            : readLocal("orbit-pins", [])) || [];
        if (!pins.length)
          pins = ["home", "files", "notes", "settings", "store"];
        pins = pins.includes(button.dataset.app)
          ? pins.filter((item) => item !== button.dataset.app)
          : [...pins, button.dataset.app];
        if (!pins.length) {
          toast("Оставьте хотя бы одно приложение на панели задач.");
          break;
        }
        if (pins.length > 16) {
          toast("На панели задач может быть до 16 закреплённых приложений.");
          break;
        }
        if (state.authenticated) {
          await api("/api/settings/", "PATCH", { pinned_apps: pins });
          state.pinned_apps = pins;
        } else localStorage.setItem("orbit-pins", JSON.stringify(pins));
        renderDock();
        $("#launcher-apps").innerHTML = appTiles(availableApps());
        if (
          typeof renderStart === "function" &&
          !$("#launcher").classList.contains("hidden")
        )
          renderStart($("#app-search").value);
        break;
      }
      case "appearance":
        await setAppearance({ theme_mode: button.dataset.mode });
        break;
      case "wallpaper-clear":
        await api("/api/wallpaper/", "DELETE");
        await refresh();
        openApp("settings");
        break;
      case "notifications-permission":
        if ("Notification" in window) {
          const result = await Notification.requestPermission();
          toast(
            result === "granted"
              ? "Напоминания браузера разрешены."
              : "Можно продолжить с уведомлениями внутри Orbit OS.",
          );
        } else toast("Этот браузер не поддерживает уведомления.");
        break;
      case "folder-new":
        if (!state.authenticated) {
          toast("Папки доступны после входа.");
          break;
        }
        modal(
          `<h2>Новая папка</h2><form data-folder-form><label>Путь</label><input class="field" name="path" value="${esc(currentFolder ? currentFolder + "/" : "")}" placeholder="Документы/Проект" required><div class="modal-actions"><button class="primary-btn">Создать</button></div></form>`,
        );
        break;
      case "folder-rename":
        modal(
          `<h2>Переименовать / переместить папку</h2><form data-folder-form data-id="${id}"><input class="field" name="path" value="${esc(button.dataset.path)}" required><div class="modal-actions"><button class="primary-btn">Сохранить</button></div></form>`,
        );
        break;
      case "folder-delete":
        if (confirm("Удалить папку и переместить все её файлы в корзину?")) {
          await api(`/api/folders/${id}/`, "DELETE");
          await refresh();
          currentFolder = "";
          openApp("files");
        }
        break;
      case "move": {
        const file = getFiles().find((item) => String(item.id) === id);
        modal(
          `<h2>Переместить файл</h2><form data-move-form data-id="${id}"><label>Папка назначения</label><input class="field" name="folder" value="${esc(file.folder)}" list="folder-paths" required><datalist id="folder-paths">${(state.folders || []).map((item) => `<option value="${esc(item.path)}">`).join("")}</datalist><div class="modal-actions"><button class="primary-btn">Переместить</button></div></form>`,
        );
        break;
      }
      case "restore":
        await api(`/api/trash/${button.dataset.kind}/${id}/`, "POST", {});
        await refresh();
        openApp("trash");
        break;
      case "purge":
        if (
          confirm(
            "Удалить безвозвратно? Восстановить этот объект будет нельзя.",
          )
        ) {
          await api(`/api/trash/${button.dataset.kind}/${id}/`, "DELETE");
          await refresh();
          openApp("trash");
        }
        break;
      case "share":
        if (!state.authenticated) {
          toast("Ссылки доступны после входа.");
          break;
        }
        await shareModal(id);
        break;
      case "share-revoke":
        await api(`/api/shares/${button.dataset.token}/`, "DELETE");
        await shareModal(id);
        break;
      case "versions":
        await versionsModal(id);
        break;
      case "version-restore":
        await api(`/api/files/${id}/versions/`, "POST", {
          id: Number(button.dataset.version),
        });
        await refresh();
        editFile(id);
        toast("Версия восстановлена");
        break;
      case "versions-clear":
        if (confirm("Удалить все предыдущие версии?")) {
          await api(`/api/files/${id}/versions/`, "DELETE");
          await versionsModal(id);
        }
        break;
      case "markdown-preview": {
        const editor = button.closest(".note-editor");
        const preview = editor.querySelector(".markdown-preview");
        const data = await api("/api/markdown/", "POST", {
          content: editor.querySelector("textarea").value,
        });
        preview.innerHTML = data.html;
        preview.classList.toggle("hidden");
        preview.querySelectorAll("a").forEach((link) => {
          link.target = "_blank";
          link.rel = "noopener noreferrer";
        });
        break;
      }
      case "app-install":
        if (!state.authenticated) {
          toast("Для личной установки войдите в аккаунт.");
          break;
        }
        await api(
          `/api/store/${encodeURIComponent(button.dataset.app)}/`,
          "POST",
          {
            action:
              button.dataset.installed === "true" ? "uninstall" : "install",
          },
        );
        await refresh();
        openApp("store");
        break;
      case "search-file":
        openApp("files");
        editFile(id);
        break;
      case "search-note":
        currentNote = Number(id);
        openApp("notes");
        break;
      case "event-new":
        if (state.authenticated) eventForm();
        else toast("Войдите в аккаунт.");
        break;
      case "event-edit":
        eventForm(id);
        break;
      case "event-delete":
        if (confirm("Удалить событие?")) {
          await api(`/api/calendar/${id}/`, "DELETE");
          await loadWorkspaceApp("calendar");
        }
        break;
      case "event-complete": {
        const entry = calendarEntries.find((item) => item.id === Number(id));
        await api(`/api/calendar/${id}/`, "PATCH", {
          completed: !entry.completed,
        });
        await loadWorkspaceApp("calendar");
        break;
      }
      case "bookmark-new":
        if (state.authenticated) bookmarkForm();
        else toast("Войдите в аккаунт.");
        break;
      case "bookmark-edit":
        bookmarkForm(id);
        break;
      case "bookmark-delete":
        if (confirm("Удалить закладку?")) {
          await api(`/api/bookmarks/${id}/`, "DELETE");
          await loadWorkspaceApp("bookmarks");
        }
        break;
    }
  } catch (error) {
    toast(error.message);
  }
});
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (
    !form.matches(
      "[data-event-form],[data-bookmark-form],[data-chat-form],[data-folder-form],[data-move-form],[data-share-form]",
    )
  )
    return;
  event.preventDefault();
  try {
    const data = Object.fromEntries(new FormData(form));
    const id = form.dataset.id;
    if (form.matches("[data-event-form]")) {
      data.starts_at = new Date(data.starts_at).toISOString();
      data.reminder_at = data.reminder_at
        ? new Date(data.reminder_at).toISOString()
        : "";
      data.is_task = form.elements.is_task.checked;
      await api(
        "/api/calendar/" + (id ? id + "/" : ""),
        id ? "PATCH" : "POST",
        data,
      );
      closeModal();
      await loadWorkspaceApp("calendar");
    }
    if (form.matches("[data-bookmark-form]")) {
      await api(
        "/api/bookmarks/" + (id ? id + "/" : ""),
        id ? "PATCH" : "POST",
        data,
      );
      closeModal();
      await loadWorkspaceApp("bookmarks");
    }
    if (form.matches("[data-chat-form]")) {
      if (!chatPeer) throw Error("Выберите собеседника.");
      await api("/api/chat/", "POST", {
        recipient: Number(chatPeer),
        content: data.content,
      });
      form.reset();
      await loadChat();
    }
    if (form.matches("[data-folder-form]")) {
      await api(
        "/api/folders/" + (id ? id + "/" : ""),
        id ? "PATCH" : "POST",
        data,
      );
      closeModal();
      await refresh();
      openApp("files");
    }
    if (form.matches("[data-move-form]")) {
      await api(`/api/files/${id}/`, "PATCH", data);
      closeModal();
      await refresh();
      openApp("files");
    }
    if (form.matches("[data-share-form]")) {
      await api(`/api/files/${id}/shares/`, "POST", {
        hours: Number(data.hours),
      });
      await shareModal(id);
    }
  } catch (error) {
    toast(error.message);
  }
});
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    openApp("search");
  }
});
let reminderBusy = false;
async function pollReminders() {
  if (!state.authenticated || document.hidden || reminderBusy) return;
  reminderBusy = true;
  try {
    const data = await api("/api/reminders/");
    for (const entry of data.entries) {
      toast("Напоминание: " + entry.title);
      if ("Notification" in window && Notification.permission === "granted")
        new Notification("Orbit OS — напоминание", { body: entry.title });
    }
    if (data.entries.length)
      await api("/api/reminders/", "POST", {
        ids: data.entries.map((entry) => entry.id),
      });
  } catch {
  } finally {
    reminderBusy = false;
  }
}
setInterval(pollReminders, 30000);

// Desktop icon positions are owned preferences, not paths or executable commands.
function initDesktopIcons() {
  const nav = $(".desktop-shortcuts");
  const positions = state.authenticated
    ? state.icon_positions
    : readLocal("orbit-icon-positions", {});
  [...nav.children].forEach((button, index) => {
    const key = button.dataset.open || button.dataset.action;
    button.draggable = true;
    button.style.position = "absolute";
    button.style.width = "85px";
    button.style.left = (positions?.[key]?.[0] || 0) + "px";
    button.style.top = (positions?.[key]?.[1] ?? index * 103) + "px";
    button.addEventListener("dragend", (event) => {
      if (event.clientX <= 0 && event.clientY <= 0) return;
      const rect = nav.getBoundingClientRect();
      const next = {
        ...(state.authenticated
          ? state.icon_positions
          : readLocal("orbit-icon-positions", {})),
        [key]: [
          Math.max(
            0,
            Math.min(innerWidth - 120, event.clientX - rect.left - 40),
          ),
          Math.max(
            0,
            Math.min(innerHeight - 190, event.clientY - rect.top - 25),
          ),
        ],
      };
      button.style.left = next[key][0] + "px";
      button.style.top = next[key][1] + "px";
      if (state.authenticated) {
        state.icon_positions = next;
        api("/api/settings/", "PATCH", { icon_positions: next }).catch(
          (error) => toast(error.message),
        );
      } else localStorage.setItem("orbit-icon-positions", JSON.stringify(next));
    });
  });
}
(async () => {
  const startupWindowSerial = windowSerial;
  try {
    await refresh();
    renderDock();
    initDesktopIcons();
    const layout = state.authenticated
      ? state.workspace
      : readLocal("orbit-layout", []);
    if (
      windowSerial === startupWindowSerial &&
      current === "home" &&
      Array.isArray(layout) &&
      layout.length
    ) {
      for (const item of layout) {
        if (!views[item.app] || !isAvailable(item.app)) continue;
        openApp(item.app);
        const root = activeWindow.root;
        if (item.w > 200 && item.h > 200 && innerWidth > 650)
          Object.assign(root.style, {
            left: Math.max(0, Math.min(innerWidth - 180, item.x)) + "px",
            top: Math.max(0, Math.min(innerHeight - 180, item.y)) + "px",
            width: Math.min(innerWidth - 20, item.w) + "px",
            height: Math.min(innerHeight - 150, item.h) + "px",
          });
      }
    }
    setTimeout(pollReminders, 2000);
  } catch (error) {
    toast(error.message);
  } finally {
    document.body.dataset.workspaceReady = "true";
  }
})();

document.addEventListener("click", (event) => {
  const reload = event.target.closest("[data-python-reload]");
  if (reload) {
    const frame = reload.closest(".python-app-frame").querySelector("iframe");
    frame.src = frame.getAttribute("src");
  }
});
