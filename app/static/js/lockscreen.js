(function () {
  "use strict";
  const { http, toast } = window.WebOS;

  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  function tick() {
    const now = new Date();
    document.getElementById("lock-time").textContent = now.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
    document.getElementById("lock-date").textContent = now.toLocaleDateString("ru-RU", { weekday: "long", day: "numeric", month: "long" });
  }
  tick();
  setInterval(tick, 1000);

  function showLogin() {
    registerForm.hidden = true;
    loginForm.hidden = false;
    loginForm.elements.login.focus();
  }
  function showRegister() {
    loginForm.hidden = true;
    registerForm.hidden = false;
    registerForm.elements.username.focus();
  }

  document.getElementById("show-register").addEventListener("click", (e) => { e.preventDefault(); showRegister(); });
  document.getElementById("show-login").addEventListener("click", (e) => { e.preventDefault(); showLogin(); });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("login-error");
    errorEl.textContent = "";
    const body = { login: loginForm.elements.login.value.trim(), password: loginForm.elements.password.value };
    try {
      await http.post("/api/auth/login", body);
      window.location.href = "/desktop";
    } catch (err) {
      errorEl.textContent = err.message;
      loginForm.elements.password.value = "";
      loginForm.elements.password.focus();
    }
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("register-error");
    errorEl.textContent = "";
    const f = registerForm.elements;
    try {
      await http.post("/api/auth/register", {
        username: f.username.value.trim(),
        email: f.email.value.trim(),
        password: f.password.value,
        password_confirm: f.password_confirm.value,
      });
      toast("Учётная запись создана. Войдите в систему.");
      registerForm.reset();
      showLogin();
    } catch (err) {
      errorEl.textContent = err.message;
    }
  });

  // Пользователь, пришедший с уже действующей сессией, сразу попадает на рабочий стол.
  http.get("/api/auth/me").then(() => { window.location.href = "/desktop"; }).catch(() => {
    loginForm.hidden = false;
    loginForm.elements.login.focus();
  });
})();
