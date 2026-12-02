// NEXUS front-end helpers: dialogs, auto-submitting filters, live refresh and recovery countdowns.
(function () {
  "use strict";

  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  document.addEventListener("DOMContentLoaded", () => {
    // dialogs
    $$("[data-open]").forEach((btn) =>
      btn.addEventListener("click", () => document.getElementById(btn.dataset.open)?.showModal())
    );
    $$("[data-close]").forEach((btn) => btn.addEventListener("click", () => btn.closest("dialog")?.close()));

    // sidebar on small screens
    $$("[data-toggle]").forEach((btn) =>
      btn.addEventListener("click", () => document.getElementById(btn.dataset.toggle)?.classList.toggle("open"))
    );

    // filters submit as soon as they change
    $$("[data-auto]").forEach((el) => el.addEventListener("change", () => el.form?.submit()));

    // clickable table rows
    $$("tr[data-href]").forEach((row) =>
      row.addEventListener("click", (event) => {
        if (event.target.closest("a, button, input, select, form")) return;
        window.location.href = row.dataset.href;
      })
    );

    // confirmations
    $$("form[data-confirm]").forEach((form) =>
      form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) event.preventDefault();
      })
    );

    // SITREP copy / print
    $$("[data-copy]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const raw = document.getElementById(btn.dataset.copy + "-raw");
        if (raw && navigator.clipboard) navigator.clipboard.writeText(raw.value);
      })
    );
    $$("[data-print]").forEach((btn) => btn.addEventListener("click", () => window.print()));

    countdowns();
    pulse();
  });

  // Recovery progress is derived from timestamps, so it can tick locally every second.
  function countdowns() {
    const items = $$(".live[data-len]");
    if (!items.length) return;
    const tick = () => {
      const now = Date.now();
      items.forEach((el) => {
        const length = Number(el.dataset.len) || 1;
        const started = Date.parse(el.dataset.started || "") || 0;
        const running = el.dataset.running === "1" && started > 0;
        const elapsed = Math.min(length, (Number(el.dataset.acc) || 0) + (running ? Math.max(0, now - started) : 0));
        const pct = Math.min(100, Math.round((elapsed / length) * 100));
        const left = Math.max(0, Math.round((length - elapsed) / 1000));
        const fill = el.querySelector(".fill");
        if (fill) fill.setAttribute("width", String(pct));
        const p = el.querySelector(".pct");
        if (p) p.textContent = pct + "%";
        const l = el.querySelector(".left");
        if (l) l.textContent = String(Math.floor(left / 60)).padStart(2, "0") + ":" + String(left % 60).padStart(2, "0");
      });
    };
    tick();
    setInterval(tick, 1000);
  }

  // Polls the server; reloads when shared data changed and the operator is not typing.
  function pulse() {
    const every = Number(document.body.dataset.pulse || 0);
    if (!every) return;
    let seen = null;
    const busy = () => {
      const el = document.activeElement;
      return (el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) || document.querySelector("dialog[open], details[open]");
    };
    const check = async () => {
      try {
        const res = await fetch("/api/pulse", { headers: { Accept: "application/json" }, credentials: "same-origin" });
        if (res.status === 401) return window.location.reload();
        if (!res.ok) return;
        const { revision } = await res.json();
        if (seen !== null && revision !== seen && !busy() && !document.hidden) window.location.reload();
        seen = revision;
      } catch (e) {
        /* offline for a moment: try again on the next tick */
      }
    };
    check();
    setInterval(check, every);
  }
})();
