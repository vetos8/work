"use strict";
// Desktop shell only. Existing theme, wallpaper and account preferences stay unchanged.
apps.push({
  id: "computer",
  name: "Этот компьютер",
  icon: "monitor",
  cls: "computer-icon",
});
const shellPins = () => {
  const pins = state.authenticated
    ? state.pinned_apps
    : readLocal("orbit-pins", []);
  return pins?.length ? pins : ["files", "notes", "settings", "store"];
};
function shellAppIcon(app) {
  return `<span class="dock-icon ${esc(app.cls || "folder-icon")}">${icon(app.icon)}</span>`;
}
function renderStart(query = "") {
  const all = availableApps()
    .filter((app) => app.name.toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => a.name.localeCompare(b.name, "ru"));
  let letter = "";
  $("#start-all-apps").innerHTML =
    all
      .map((app) => {
        const initial = app.name[0].toUpperCase();
        const group =
          initial === letter
            ? ""
            : `<div class="start-letter">${esc(initial)}</div>`;
        letter = initial;
        return `${group}<button data-open="${esc(app.id)}">${shellAppIcon(app)}<span>${esc(app.name)}</span></button>`;
      })
      .join("") || '<p class="start-empty">Приложения не найдены</p>';
  const pins = shellPins();
  $("#launcher-apps").innerHTML = appTiles(
    all.filter((app) => pins.includes(app.id)),
  );
  if (!$("#launcher-apps").children.length)
    $("#launcher-apps").innerHTML =
      '<p class="start-empty">Закрепите приложения звёздочкой в разделе «Приложения».</p>';
}
function syncStartButton() {
  $(".start-button").setAttribute(
    "aria-expanded",
    String(!$("#launcher").classList.contains("hidden")),
  );
}
function toggleStart() {
  const launcher = $("#launcher");
  const opening = launcher.classList.contains("hidden");
  closeShellPanels();
  if (opening) {
    $("#app-search").value = "";
    renderStart();
    launcher.classList.remove("hidden");
    $("#app-search").focus();
  } else $(".start-button").focus();
  syncStartButton();
}
function closeShellPanels() {
  for (const selector of [
    "#launcher",
    "#desktop-context",
    "#task-switcher",
    "#notification-panel",
  ])
    $(selector).classList.add("hidden");
  $(".calendar-popup")?.remove();
  syncStartButton();
}
renderDock = function () {
  const pinned = shellPins();
  const running = [...windows.values()].filter(
    (win) => !win.root.classList.contains("closed") || win.minimized,
  );
  const ids = [...new Set([...pinned, ...running.map((win) => win.app)])];
  $(".dock").innerHTML = ids
    .map((id) => {
      const app = apps.find((item) => item.id === id);
      if (!app || !isAvailable(id)) return "";
      const win = running.find((item) => item.app === id);
      const active =
        win === activeWindow && !win?.root.classList.contains("closed");
      return `<button class="dock-item taskbar-app ${win ? "is-running" : ""} ${active ? "is-active" : ""}" data-shell="taskbar-app" data-app="${esc(id)}" title="${esc(app.name)}${win?.minimized ? " (свёрнуто)" : ""}" aria-label="${esc(app.name)}${win?.minimized ? " — восстановить окно" : ""}" aria-pressed="${!!active}">${shellAppIcon(app)}<span class="taskbar-app-label">${esc(app.name)}</span></button>`;
    })
    .join("");
  if (!$("#launcher").classList.contains("hidden"))
    renderStart($("#app-search").value);
  syncStartButton();
};
const workspaceFocusWindow = focusWindow;
focusWindow = function (win) {
  workspaceFocusWindow(win);
  $("#task-switcher").classList.add("hidden");
  syncStartButton();
};
const workspaceOpenApp = openApp;
openApp = function (id) {
  workspaceOpenApp(id);
  if (activeWindow) {
    activeWindow.root.dataset.app = activeWindow.app;
    if (id === "files") rememberFolder();
  }
  renderDock();
};
function hideWindow(win, minimized = true) {
  win.minimized = minimized;
  win.root.classList.add("closed");
  const next = [...windows.values()]
    .filter((item) => item !== win && !item.root.classList.contains("closed"))
    .sort(
      (a, b) => Number(b.root.style.zIndex) - Number(a.root.style.zIndex),
    )[0];
  if (next) focusWindow(next);
  renderDock();
  saveLayout();
}
let desktopHiddenWindows = [];
function toggleDesktop() {
  const visible = [...windows.values()].filter(
    (win) => !win.root.classList.contains("closed"),
  );
  if (visible.length) {
    desktopHiddenWindows = visible;
    visible.forEach((win) => {
      win.minimized = true;
      win.root.classList.add("closed");
    });
  } else {
    desktopHiddenWindows = desktopHiddenWindows.filter((win) => win.minimized);
    desktopHiddenWindows.forEach((win) => focusWindow(win));
    desktopHiddenWindows = [];
  }
  closeShellPanels();
  renderDock();
  saveLayout();
}
function taskView() {
  const panel = $("#task-switcher"),
    opening = panel.classList.contains("hidden");
  closeShellPanels();
  if (!opening) return;
  panel.innerHTML =
    '<h2>Открытые окна</h2><div class="task-view-grid">' +
    [...windows.values()]
      .filter((win) => !win.root.classList.contains("closed") || win.minimized)
      .map((win) => {
        const app = apps.find((app) => app.id === win.app);
        return `<button data-shell="restore-window" data-app="${esc(win.app)}">${icon(app?.icon || "apps")}<strong>${esc(app?.name || win.app)}</strong><small>${win.minimized ? "Свёрнуто" : "Открыто"}</small></button>`;
      })
      .join("") +
    '</div><button class="secondary-btn" data-ws="arrange">Расположить окна рядом</button>';
  panel.classList.remove("hidden");
}

// Explorer uses the same private file APIs, grid and drag/drop handlers as before.
let explorerView = readLocal("orbit-explorer-view", "details");
let folderHistory = [""],
  folderHistoryIndex = 0,
  replayingFolder = false;
function rememberFolder() {
  if (replayingFolder) {
    replayingFolder = false;
    return;
  }
  if (folderHistory[folderHistoryIndex] !== currentFolder) {
    folderHistory = folderHistory.slice(0, folderHistoryIndex + 1);
    folderHistory.push(currentFolder);
    folderHistoryIndex++;
  }
}
function shellFolders() {
  return state.authenticated
    ? state.folders || []
    : [...new Set(getFiles().map((file) => file.folder))].map((path, id) => ({
        path,
        id,
      }));
}
function explorerNavigation() {
  return `<nav class="explorer-navigation" aria-label="Папки"><h2>Быстрый доступ</h2><button data-shell-folder="" class="${currentFolder === "" ? "selected" : ""}">${icon("drive")} Все файлы</button>${[...new Set(["Документы", "Проекты", ...shellFolders().map((item) => item.path)])].map((path) => `<button data-shell-folder="${esc(path)}" class="${currentFolder === path ? "selected" : ""}" style="--folder-depth:${Math.min(3, path.split("/").length - 1)}">${icon("folder")}<span>${esc(path.split("/").pop())}</span></button>`).join("")}<h2>Расположения</h2><button data-open="computer">${icon("monitor")} Этот компьютер</button><button data-open="trash">${icon("trash")} Корзина</button></nav>`;
}
views.files = function () {
  return `<section class="explorer"><div class="explorer-ribbon"><span>Файл</span><button data-action="new-file">${icon("plus")} Новый файл</button><button data-ws="folder-new">${icon("folder")} Новая папка</button><label class="upload-button">${icon("download")} Загрузить<input id="workspace-upload" type="file" multiple hidden></label><button data-shell="explorer-view" title="Сменить вид">${icon("grid")} Вид</button></div><div class="explorer-toolbar"><button data-shell="folder-back" title="Назад" aria-label="Назад">←</button><button data-shell="folder-forward" title="Вперёд" aria-label="Вперёд">→</button><button data-shell="folder-up" title="На уровень вверх" aria-label="На уровень вверх">↑</button><form data-shell-address class="explorer-address">${icon("folder")}<input name="path" aria-label="Адрес папки" value="${esc(currentFolder || "Все файлы")}" autocomplete="off"></form><label class="search-box">${icon("search")}<input id="file-search" aria-label="Поиск файлов" placeholder="Поиск в папке"></label></div><div class="explorer-layout">${explorerNavigation()}<div class="explorer-main"><div class="folder-breadcrumb"><button data-ws-folder="">Этот компьютер</button>${currentFolder
    .split("/")
    .filter(Boolean)
    .map(
      (part, index, parts) =>
        `<span>›</span><button data-ws-folder="${esc(parts.slice(0, index + 1).join("/"))}">${esc(part)}</button>`,
    )
    .join(
      "",
    )}</div><div class="explorer-columns"><span>Имя</span><span>Дата изменения</span><span>Тип</span><span>Размер</span></div><div id="files-grid" class="files-grid"></div><div class="file-drop-hint">Перетащите файлы сюда для загрузки. Двойной щелчок — открыть; правая кнопка — действия.</div></div></div><footer class="explorer-status"><span data-explorer-count></span><span>${state.storage ? `${formatSize(state.storage.used)} из ${formatSize(state.storage.limit)}` : "Гостевой режим · локальные файлы"}</span></footer></section>`;
};
const workspaceRenderFileGrid = renderFileGrid;
renderFileGrid = function (query = "") {
  workspaceRenderFileGrid(query);
  const root = $("#app-content .explorer");
  if (!root) return;
  root.classList.toggle("explorer-details", explorerView === "details");
  root.querySelectorAll(".file-tile").forEach((tile) => {
    const file = getFiles().find(
      (file) => String(file.id) === tile.dataset.file,
    );
    if (!file) return;
    tile.insertAdjacentHTML(
      "beforeend",
      `<span class="explorer-cell cell-date">${esc(formatDate(file.updated_at))}</span><span class="explorer-cell cell-type">${esc(file.blob ? file.media_type.split("/").pop() : "Текстовый документ")}</span><span class="explorer-cell cell-size">${formatSize(file.byte_size ?? new Blob([file.content]).size)}</span>`,
    );
    tile.setAttribute("aria-label", file.name);
  });
  root.querySelectorAll(".folder-tile").forEach((tile) => {
    tile.tabIndex = 0;
    tile.setAttribute("role", "button");
    tile.insertAdjacentHTML(
      "beforeend",
      '<span class="explorer-cell cell-date">—</span><span class="explorer-cell cell-type">Папка</span><span class="explorer-cell cell-size"></span>',
    );
  });
  root.querySelector("[data-explorer-count]").textContent =
    `Элементов: ${root.querySelectorAll(".file-tile,.folder-tile").length}`;
};
views.computer = function () {
  const used = state.storage?.used || 0,
    limit = state.storage?.limit || 0;
  return `${heading("ORBIT OS", "Этот компьютер", "Ваши файлы и папки на сервере Orbit.")}<h2 class="computer-section-title">Папки</h2><div class="computer-folders">${["Документы", "Проекты"].map((path) => `<button data-shell-folder="${path}">${icon("folder")}<span>${path}</span></button>`).join("")}</div><h2 class="computer-section-title">Личное хранилище</h2><button class="computer-drive" data-shell-folder="">${icon("drive")}<span><strong>Файлы Orbit</strong><span class="storage-track"><span style="width:${limit ? Math.min(100, (used / limit) * 100) : 0}%"></span></span><small>${limit ? `${formatSize(Math.max(0, limit - used))} свободно из ${formatSize(limit)}` : "Для серверного хранилища войдите в аккаунт"}</small></span></button><p class="settings-info">Это хранилище Orbit OS, а не физические диски вашего компьютера.</p>`;
};
function navigateFolder(path) {
  currentFolder = path;
  openApp("files");
}
function selectedExplorerRow(row) {
  row
    .closest(".files-grid")
    .querySelectorAll(".shell-selected")
    .forEach((item) => item.classList.remove("shell-selected"));
  row.classList.add("shell-selected");
  row.focus({ preventScroll: true });
}

function menuButton(label, command, extra = "") {
  return `<button role="menuitem" data-shell="${command}" ${extra}>${label}</button>`;
}
function showContext(event, markup) {
  event.preventDefault();
  closeShellPanels();
  const menu = $("#desktop-context");
  menu.innerHTML = markup;
  menu.classList.remove("hidden");
  const rect = menu.getBoundingClientRect();
  menu.style.left =
    Math.max(4, Math.min(event.clientX, innerWidth - rect.width - 4)) + "px";
  menu.style.top =
    Math.max(4, Math.min(event.clientY, innerHeight - rect.height - 52)) + "px";
  menu.querySelector("button")?.focus({ preventScroll: true });
}
document.addEventListener("contextmenu", (event) => {
  if (event.target.closest("input,textarea,[contenteditable]")) return;
  const task = event.target.closest(".taskbar-app");
  if (task) {
    const id = task.dataset.app,
      win = windows.get(id);
    showContext(
      event,
      menuButton(
        "Открыть / восстановить",
        "restore-window",
        `data-app="${esc(id)}"`,
      ) +
        menuButton(
          shellPins().includes(id)
            ? "Открепить от панели задач"
            : "Закрепить на панели задач",
          "pin-task",
          `data-app="${esc(id)}"`,
        ) +
        (win
          ? menuButton("Закрыть окно", "close-window", `data-app="${esc(id)}"`)
          : ""),
    );
    return;
  }
  const file = event.target.closest(".file-tile");
  if (file) {
    selectedExplorerRow(file);
    const id = esc(file.dataset.file);
    showContext(
      event,
      menuButton("Открыть", "file-open", `data-id="${id}"`) +
        menuButton("Переименовать", "file-rename", `data-id="${id}"`) +
        (state.authenticated
          ? menuButton("Переместить…", "file-move", `data-id="${id}"`) +
            menuButton("Поделиться…", "file-share", `data-id="${id}"`)
          : "") +
        "<hr>" +
        menuButton("Удалить", "file-delete", `data-id="${id}"`),
    );
    return;
  }
  const folderTile = event.target.closest(".folder-tile");
  if (folderTile) {
    const path = folderTile.dataset.dropFolder;
    const folder = shellFolders().find((item) => item.path === path);
    showContext(
      event,
      menuButton("Открыть", "folder-open", `data-path="${esc(path)}"`) +
        (state.authenticated
          ? `<button role="menuitem" data-ws="folder-rename" data-id="${folder.id}" data-path="${esc(path)}">Переименовать / переместить…</button><button role="menuitem" data-ws="folder-delete" data-id="${folder.id}">Удалить папку</button>`
          : ""),
    );
    return;
  }
  if (event.target.closest(".explorer-main")) {
    showContext(
      event,
      menuButton("Новый текстовый файл", "new-file") +
        menuButton("Новая папка", "new-folder") +
        menuButton("Сменить вид", "explorer-view") +
        menuButton("Обновить", "refresh"),
    );
    return;
  }
  const shortcut = event.target.closest(".desktop-shortcuts button");
  if (shortcut) {
    const id = shortcut.dataset.open;
    showContext(
      event,
      id
        ? menuButton("Открыть", "shortcut-open", `data-app="${esc(id)}"`) +
            menuButton(
              "Закрепить / открепить",
              "pin-task",
              `data-app="${esc(id)}"`,
            )
        : '<button role="menuitem" data-action="admin">Открыть админ-панель</button>',
    );
  } else if (
    event.target.closest(".desktop") &&
    !event.target.closest(".app-window")
  ) {
    showContext(
      event,
      menuButton("Обновить", "refresh") +
        menuButton("Упорядочить значки", "sort-icons") +
        menuButton("Новый файл в Orbit…", "new-file") +
        "<hr>" +
        menuButton("Параметры экрана", "display-settings") +
        menuButton("Персонализация", "personalize"),
    );
  }
});

document.addEventListener(
  "click",
  async (event) => {
    const shortcut = event.target.closest(".desktop-shortcuts>button");
    if (shortcut && event.detail > 0) {
      event.preventDefault();
      event.stopImmediatePropagation();
      document
        .querySelectorAll(".desktop-selected")
        .forEach((item) => item.classList.remove("desktop-selected"));
      shortcut.classList.add("desktop-selected");
      shortcut.focus();
      return;
    }
    const row = event.target.closest(
      ".explorer .file-tile,.explorer .folder-tile",
    );
    if (row && !event.target.closest("[data-ws],[data-delete-file]")) {
      event.preventDefault();
      event.stopImmediatePropagation();
      selectedExplorerRow(row);
      return;
    }
    const folder = event.target.closest("[data-shell-folder]");
    if (folder) {
      event.preventDefault();
      event.stopImmediatePropagation();
      navigateFolder(folder.dataset.shellFolder);
      return;
    }
    const button = event.target.closest(
      '[data-shell],[data-action="launcher"]',
    );
    if (!button) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    const command = button.dataset.shell || "start",
      id = button.dataset.app;
    $("#desktop-context").classList.add("hidden");
    try {
      switch (command) {
        case "start":
          toggleStart();
          break;
        case "search":
          openApp("search");
          $("#app-content [data-global-search]")?.focus();
          break;
        case "task-view":
          taskView();
          break;
        case "desktop":
          toggleDesktop();
          break;
        case "taskbar-app": {
          const win = windows.get(id);
          if (
            win &&
            win === activeWindow &&
            !win.root.classList.contains("closed")
          )
            hideWindow(win);
          else if (
            win &&
            (!win.root.classList.contains("closed") || win.minimized)
          ) {
            focusWindow(win);
            renderDock();
            saveLayout();
          } else openApp(id);
          break;
        }
        case "restore-window":
        case "shortcut-open": {
          const win = windows.get(id);
          if (
            win &&
            (!win.root.classList.contains("closed") || win.minimized)
          ) {
            focusWindow(win);
            renderDock();
            saveLayout();
          } else openApp(id);
          break;
        }
        case "close-window":
          if (windows.has(id)) hideWindow(windows.get(id), false);
          break;
        case "pin-task": {
          const pins = shellPins();
          const next = pins.includes(id)
            ? pins.filter((app) => app !== id)
            : [...pins, id];
          if (!next.length || next.length > 16)
            throw Error("На панели можно закрепить от 1 до 16 приложений.");
          if (state.authenticated) {
            await api("/api/settings/", "PATCH", { pinned_apps: next });
            state.pinned_apps = next;
          } else localStorage.setItem("orbit-pins", JSON.stringify(next));
          renderDock();
          break;
        }
        case "session":
          modal(
            `<h2>Завершение сеанса</h2><p>Это веб-приложение: выход завершит ваш сеанс Orbit OS, но не выключит компьютер.</p><div class="modal-actions"><button class="secondary-btn" data-action="close-modal">Отмена</button>${state.authenticated ? '<button class="primary-btn" data-action="logout">Выйти из Orbit OS</button>' : '<a class="primary-btn" href="/login/">Войти</a>'}</div>`,
          );
          closeShellPanels();
          break;
        case "folder-back":
        case "folder-forward": {
          const next =
            folderHistoryIndex + (command === "folder-back" ? -1 : 1);
          if (next >= 0 && next < folderHistory.length) {
            folderHistoryIndex = next;
            replayingFolder = true;
            navigateFolder(folderHistory[next]);
          }
          break;
        }
        case "folder-up":
          navigateFolder(
            currentFolder.includes("/")
              ? currentFolder.slice(0, currentFolder.lastIndexOf("/"))
              : "",
          );
          break;
        case "folder-open":
          navigateFolder(button.dataset.path);
          break;
        case "explorer-view":
          explorerView = explorerView === "details" ? "icons" : "details";
          localStorage.setItem(
            "orbit-explorer-view",
            JSON.stringify(explorerView),
          );
          renderFileGrid($("#file-search")?.value || "");
          break;
        case "file-open":
          editFile(button.dataset.id);
          break;
        case "file-rename":
          renameExplorerFile(button.dataset.id);
          break;
        case "file-delete":
          confirmDelete("file", button.dataset.id);
          break;
        case "file-share":
          await shareModal(button.dataset.id);
          break;
        case "file-move": {
          const file = getFiles().find(
            (file) => String(file.id) === button.dataset.id,
          );
          modal(
            `<h2>Переместить файл</h2><form data-move-form data-id="${esc(file.id)}"><label>Папка назначения</label><input class="field" name="folder" value="${esc(file.folder)}" required><div class="modal-actions"><button class="primary-btn">Переместить</button></div></form>`,
          );
          break;
        }
        case "new-file":
          if (current !== "files") openApp("files");
          newFile();
          break;
        case "new-folder":
          if (current !== "files") openApp("files");
          $('#app-content [data-ws="folder-new"]')?.click();
          break;
        case "personalize":
        case "display-settings":
          openApp("settings");
          break;
        case "refresh":
          await refresh();
          if (current === "files") renderFileGrid();
          toast("Рабочий стол обновлён");
          break;
        case "sort-icons": {
          const positions = {};
          document
            .querySelectorAll(".desktop-shortcuts>button")
            .forEach((item, index) => {
              const key = item.dataset.open || item.dataset.action;
              const perColumn = Math.max(
                1,
                Math.floor((innerHeight - 100) / 96),
              );
              positions[key] = [
                Math.floor(index / perColumn) * 96,
                (index % perColumn) * 96,
              ];
              item.style.left = positions[key][0] + "px";
              item.style.top = positions[key][1] + "px";
            });
          if (state.authenticated) {
            await api("/api/settings/", "PATCH", { icon_positions: positions });
            state.icon_positions = positions;
          } else
            localStorage.setItem(
              "orbit-icon-positions",
              JSON.stringify(positions),
            );
          break;
        }
      }
    } catch (error) {
      toast(error.message);
    }
  },
  true,
);
function renameExplorerFile(id) {
  const file = getFiles().find((file) => String(file.id) === String(id));
  if (!file) return;
  modal(
    `<h2>Переименовать файл</h2><form data-shell-rename data-id="${esc(id)}"><input class="field" name="name" aria-label="Новое имя файла" value="${esc(file.name)}" maxlength="150" required><div class="modal-actions"><button class="primary-btn">Сохранить</button></div></form>`,
  );
}
document.addEventListener("submit", async (event) => {
  if (event.target.matches("[data-shell-address]")) {
    event.preventDefault();
    const path = event.target.elements.path.value
      .trim()
      .replace(/^\/+|\/+$/g, "");
    if (!path || path === "Все файлы" || path === "Этот компьютер")
      navigateFolder("");
    else if (
      shellFolders().some((folder) => folder.path === path) ||
      ["Документы", "Проекты"].includes(path)
    )
      navigateFolder(path);
    else toast("Папка не найдена. Создайте её через «Новая папка».");
  }
  if (event.target.matches("[data-shell-rename]")) {
    event.preventDefault();
    const form = event.target,
      id = form.dataset.id,
      name = form.elements.name.value.trim();
    if (!name) return;
    try {
      const key = "files:" + id;
      await flushDraft(key);
      if (drafts.has(key)) throw Error("Сначала сохраните изменения файла.");
      if (state.authenticated) {
        await api(`/api/files/${id}/`, "PATCH", { name });
        await refresh();
      } else {
        const file = localFiles.find((file) => String(file.id) === id);
        file.name = name;
        persistLocal();
      }
      closeModal();
      renderFileGrid();
    } catch (error) {
      toast(error.message);
    }
  }
});
document.addEventListener(
  "dblclick",
  (event) => {
    const shortcut = event.target.closest(".desktop-shortcuts>button");
    if (shortcut) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (shortcut.dataset.open) openApp(shortcut.dataset.open);
      else
        action(shortcut.dataset.action).catch((error) => toast(error.message));
      return;
    }
    const row = event.target.closest(
      ".explorer .file-tile,.explorer .folder-tile",
    );
    if (!row || event.target.closest("[data-ws],[data-delete-file]")) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (row.dataset.file) editFile(row.dataset.file);
    else navigateFolder(row.dataset.dropFolder);
  },
  true,
);
document.addEventListener(
  "input",
  (event) => {
    if (event.target.id === "app-search") {
      event.stopImmediatePropagation();
      renderStart(event.target.value);
    }
  },
  true,
);
document.addEventListener("pointerdown", (event) => {
  if (!event.target.closest(".shell-context"))
    $("#desktop-context").classList.add("hidden");
  if (!event.target.closest('.task-switcher,[data-shell="task-view"]'))
    $("#task-switcher").classList.add("hidden");
});
document.addEventListener("click", (event) => {
  if (event.target.closest('[data-ws="arrange"]')) closeShellPanels();
  if (!$("#desktop-context").classList.contains("hidden"))
    $("#desktop-context").classList.add("hidden");
  syncStartButton();
});
document.addEventListener(
  "keydown",
  (event) => {
    if (event.ctrlKey && event.key === "Escape") {
      event.preventDefault();
      event.stopImmediatePropagation();
      toggleStart();
      return;
    }
    if (event.key === "Escape") {
      closeShellPanels();
      return;
    }
    const menu = event.target.closest(".shell-context");
    if (menu && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const items = [...menu.querySelectorAll("button")],
        index = items.indexOf(document.activeElement);
      items[
        (index + (event.key === "ArrowDown" ? 1 : -1) + items.length) %
          items.length
      ]?.focus();
      return;
    }
    const row = event.target.closest(".file-tile,.folder-tile");
    if (row && !event.target.closest("input,textarea")) {
      if (event.key === "F2" && row.dataset.file) {
        event.preventDefault();
        renameExplorerFile(row.dataset.file);
      }
      if (event.key === "Delete" && row.dataset.file) {
        event.preventDefault();
        confirmDelete("file", row.dataset.file);
      }
      if (event.key === "Enter") {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (row.dataset.file) editFile(row.dataset.file);
        else navigateFolder(row.dataset.dropFolder);
      }
    }
  },
  true,
);
new MutationObserver(syncStartButton).observe($("#launcher"), {
  attributes: true,
  attributeFilter: ["class"],
});
function taskbarClock() {
  const now = new Date();
  $("#top-date").innerHTML =
    `<span>${now.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span><span>${now.toLocaleDateString("ru-RU")}</span>`;
}
// Keep the original clock's session and desktop updates, then render the tray clock.
const desktopClock = clock;
clock = function () {
  desktopClock();
  taskbarClock();
};
setInterval(taskbarClock, 1000);
renderDock();
taskbarClock();
hydrate();
