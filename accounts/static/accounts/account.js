(() => {
  "use strict";

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    const input = document.getElementById(button.dataset.passwordToggle);
    if (!input) return;
    button.hidden = false;
    button.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-pressed", String(show));
      button.textContent = show ? "Hide password" : "Show password";
    });
  });

  document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.matches("[data-account-form]")) return;
    if (!window.fetch || !window.FormData) return;
    event.preventDefault();
    if (form.dataset.pending === "true") return;
    form.dataset.pending = "true";
    const body = new FormData(form);
    const buttons = [...form.querySelectorAll("button[type=submit]")];
    buttons.forEach((button) => { button.disabled = true; });
    const status = form.querySelector("[data-account-status]");
    if (status) { status.textContent = "Saving…"; status.setAttribute("role", "status"); }
    form.querySelectorAll("[data-ajax-error]").forEach((error) => error.remove());
    form.querySelectorAll("[aria-invalid]").forEach((input) => {
      input.removeAttribute("aria-invalid");
      const ids = (input.getAttribute("aria-describedby") || "").split(" ").filter((id) => !id.endsWith("_ajax_error"));
      if (ids.length) input.setAttribute("aria-describedby", ids.join(" "));
      else input.removeAttribute("aria-describedby");
    });
    try {
      const response = await fetch(form.action, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-Jobindex-Action": "1", "Accept": "application/json" },
        body,
      });
      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error(response.redirected ? "Your session may have expired. Reload the page and log in again." : "Your change could not be saved. Reload the page and try again.");
      }
      const data = await response.json();
      if (!response.ok || !data.ok) {
        if (data.errors) {
          Object.entries(data.errors).forEach(([name, messages]) => {
            const input = form.elements.namedItem(name);
            if (!(input instanceof HTMLElement)) return;
            const error = document.createElement("div");
            error.className = "field-errors";
            error.dataset.ajaxError = "";
            error.id = `${input.id}_ajax_error`;
            error.setAttribute("role", "alert");
            error.textContent = messages.join(" ");
            input.setAttribute("aria-invalid", "true");
            input.setAttribute("aria-describedby", `${input.getAttribute("aria-describedby") || ""} ${error.id}`.trim());
            (input.closest("[data-field]") || input.parentElement).append(error);
          });
          form.querySelector("[aria-invalid=true]")?.focus();
        }
        throw new Error(data.message || "Your change could not be saved.");
      }
      if (status) status.textContent = data.message;
      window.jobindexToast?.(data.message, "success");
      if (form.hasAttribute("data-account-alerts")) {
        const badge = form.closest("[data-account-item]")?.querySelector("[data-alert-state]");
        if (badge) badge.textContent = data.alerts_enabled ? "Search alerts enabled" : "Search alerts off";
      }
      if (form.hasAttribute("data-account-remove")) {
        const section = form.closest(".account-panel");
        form.closest("[data-account-item]")?.remove();
        if (section && !section.querySelector("[data-account-item]")) {
          const empty = section.querySelector("[data-account-empty]");
          if (empty) empty.hidden = false;
        }
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Your change could not be saved. Try again.";
      if (status) { status.textContent = message; status.setAttribute("role", "alert"); }
      window.jobindexToast?.(message, "error");
    } finally {
      delete form.dataset.pending;
      buttons.forEach((button) => { button.disabled = false; });
    }
  });
})();
