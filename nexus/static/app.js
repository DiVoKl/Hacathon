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

    taskform();
    cityfill();
    countdowns();
    timers();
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

  // Report form: picking a city fills in its coordinates (the street can be typed over them)
  function cityfill() {
    const pick = document.getElementById("repcity");
    if (!pick) return;
    pick.addEventListener("change", () => {
      const opt = pick.options[pick.selectedIndex];
      if (!opt || !opt.dataset.lat) return;
      document.getElementById("replat").value = opt.dataset.lat;
      document.getElementById("replng").value = opt.dataset.lng;
      const place = document.getElementById("repplace");
      if (place && !place.value) place.value = opt.dataset.name;
    });
  }

  // Task form: show the chosen problem's open headers and offer only teams that share one.
  function taskform() {
    const pick = document.getElementById("taskincident");
    const teams = document.getElementById("taskteam");
    const box = document.getElementById("taskheads");
    const src = document.getElementById("taskmap");
    if (!pick || !teams || !box || !src) return;
    const map = JSON.parse(src.textContent);
    const fits = document.getElementById("taskfits");
    if (teams.value) teams.dataset.kept = teams.value;
    const chip = (text, cls) => {
      const el = document.createElement("span");
      el.className = cls;
      el.textContent = text;
      return el;
    };
    const update = () => {
      const code = pick.value;
      const need = code ? map.incidents[code] || [] : null;
      box.replaceChildren();
      if (need === null) box.appendChild(chip(map.text.pick, "muted small"));
      else if (!need.length) box.appendChild(chip(map.text.closed, "okay small"));
      else need.forEach((h) => box.appendChild(chip(map.labels[h] || h, "hchip")));
      let count = 0;
      const reach = code && map.reach ? map.reach[code] || {} : null;
      Array.from(teams.options).forEach((opt) => {
        if (!opt.value) return;
        if (!opt.dataset.label) opt.dataset.label = opt.textContent;
        const mine = (opt.dataset.heads || "").split(" ").filter(Boolean);
        const minutes = reach ? reach[opt.value] : null;
        const busy = minutes === -1;
        const near = minutes === null || minutes === undefined || (!busy && minutes <= map.limit);
        const kept = teams.dataset.kept === opt.value;
        const ok = ((need === null || mine.some((h) => need.includes(h))) && near) || kept;
        opt.hidden = !ok;
        opt.disabled = !ok;
        opt.textContent = opt.dataset.label + (busy ? ` · ${map.text.busy}` : reach && minutes !== null && minutes !== undefined ? ` · ${minutes} ${map.text.min}` : "");
        if (ok) count += 1;
      });
      const current = teams.options[teams.selectedIndex];
      if (current && current.disabled) teams.value = "";
      if (fits) fits.textContent = need === null ? "" : count ? `(${count} ${map.text.fits})` : `(${map.text.none})`;
    };
    pick.addEventListener("change", update);
    update();
  }

  // Lifecycle / handling timers: elapsed = accumulated + (now - start) while running.
  function timers() {
    const items = $$(".timer[data-running='1']");
    if (!items.length) return;
    const fmt = (ms) => {
      const s = Math.max(0, Math.floor(ms / 1000));
      return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, "0")).join(":");
    };
    const tick = () => {
      const now = Date.now();
      items.forEach((el) => {
        const start = Date.parse(el.dataset.from || "") || now;
        el.textContent = fmt((Number(el.dataset.acc) || 0) + Math.max(0, now - start));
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
