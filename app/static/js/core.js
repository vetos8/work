/* Общие утилиты: HTTP-клиент с CSRF, экранирование, уведомления. */
(function () {
  "use strict";

  function csrf() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  async function api(method, url, body, isForm) {
    const opts = { method, headers: { "X-CSRF-Token": csrf() }, credentials: "same-origin" };
    if (body !== undefined && body !== null) {
      if (isForm) {
        opts.body = body;
      } else {
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(body);
      }
    }
    const res = await fetch(url, opts);
    const ct = res.headers.get("Content-Type") || "";
    const data = ct.includes("application/json") ? await res.json() : null;
    if (!res.ok || (data && data.ok === false)) {
      const message = (data && data.error) || `Ошибка ${res.status}`;
      const err = new Error(message);
      err.status = res.status;
      throw err;
    }
    return data || {};
  }

  const http = {
    get: (url) => api("GET", url),
    post: (url, body) => api("POST", url, body ?? {}),
    put: (url, body) => api("PUT", url, body ?? {}),
    del: (url) => api("DELETE", url),
    form: (url, formData) => api("POST", url, formData, true),
  };

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function toast(message, isError) {
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = message;
    if (isError) el.style.borderLeftColor = "#e81123";
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 3200);
  }

  function formatSize(bytes) {
    if (bytes < 1024) return bytes + " Б";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " КБ";
    return (bytes / 1024 / 1024).toFixed(1) + " МБ";
  }

  function formatDate(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    return d.toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
  }

  window.WebOS = { http, esc, toast, formatSize, formatDate };
})();
