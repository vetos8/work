"use strict";
window.showStep = function (step) {
  document
    .querySelectorAll(".setup-step")
    .forEach((el) =>
      el.classList.toggle("hidden", Number(el.dataset.step) !== step),
    );
  document
    .querySelectorAll("[data-step-label]")
    .forEach((el) =>
      el.classList.toggle("active", Number(el.dataset.stepLabel) === step),
    );
  document.getElementById("step-counter").textContent = `Шаг ${step} из 3`;
  document
    .querySelectorAll(".setup-step input")
    .forEach(
      (el) =>
        (el.disabled = el.closest(".setup-step").classList.contains("hidden")),
    );
  if (step === 3) {
    document.getElementById("summary-system").textContent =
      document.getElementById("system-name").value;
    document.getElementById("summary-user").textContent =
      document.getElementById("username").value;
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
};
document.querySelectorAll("[data-next]").forEach((button) =>
  button.addEventListener("click", () => {
    const next = Number(button.dataset.next);
    if (
      next === 2 &&
      button.closest('[data-step="1"]') &&
      !document.getElementById("system-name").reportValidity()
    )
      return;
    if (next === 3) {
      const inputs = document.querySelectorAll('[data-step="2"] input');
      for (const input of inputs) if (!input.reportValidity()) return;
      const password = document.getElementById("password"),
        confirm = document.getElementById("confirm-password");
      if (password.value !== confirm.value) {
        document.getElementById("password-error").textContent =
          "Пароли не совпадают. Попробуйте ещё раз.";
        confirm.focus();
        return;
      }
      document.getElementById("password-error").textContent = "";
    }
    showStep(next);
  }),
);
document.getElementById("install-form").addEventListener("submit", (e) => {
  const visible = document.querySelector(".setup-step:not(.hidden)");
  if (visible.dataset.step !== "3") {
    e.preventDefault();
    visible.querySelector("[data-next]")?.click();
    return;
  }
  document
    .querySelectorAll("#install-form input")
    .forEach((el) => (el.disabled = false));
  const button = document.getElementById("install-submit");
  button.disabled = true;
  button.textContent = "Создаём ваше пространство…";
});
showStep(1);
