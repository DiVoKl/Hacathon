// Live operational map (Leaflet + OpenStreetMap tiles).
// Marker data comes from a JSON block on the page; every text is set with textContent.
// Without the map library the schematic SVG map stays; without tiles (offline) the country outline is drawn.
(function () {
  "use strict";

  const SEV = { critical: "#ff4d5e", severe: "#ff6f45", high: "#ff9a3c", medium: "#f2c84b", moderate: "#b9d35a", low: "#4fc27c" };
  const CAT = {
    electricity: "#f2c84b", water: "#3fa7ff", communications: "#9b6cf0", healthcare: "#e0609f",
    transportation: "#4fc27c", cybersecurity: "#ff4d5e", municipal: "#8496ad", emergency: "#ff9a3c",
  };
  const UNIT = { available: "#4fc27c", unavailable: "#8496ad" };
  const STATE = { base: "#4fc27c", ready: "#f2c84b", en_route: "#3fa7ff", on_site: "#ff9a3c", returning: "#9b6cf0", off: "#8496ad" };
  const ISRAEL = [[29.4, 34.2], [33.4, 35.7]];

  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function card(rows, dir) {
    const box = node("div", "mapcard");
    box.dir = dir;
    rows.forEach(([cls, text]) => { if (text) box.appendChild(node("div", cls, text)); });
    return box;
  }

  function init(box) {
    if (!window.L) return;
    const source = document.getElementById(box.dataset.source);
    if (!source) return;
    const data = JSON.parse(source.textContent);
    const dir = data.lang === "he" ? "rtl" : "ltr";
    const fallback = box.querySelector("svg.map");
    const host = node("div", "leafhost");
    box.appendChild(host);
    if (fallback) fallback.classList.add("hidden");  // the schematic map stays only when scripts are off

    const map = L.map(host, { zoomControl: false, scrollWheelZoom: data.big, worldCopyJump: true, zoomSnap: 0.25 });
    L.control.zoom({ position: "topright" }).addTo(map);
    if (data.big) L.control.scale({ position: "bottomright", imperial: false }).addTo(map);
    // Map pictures: OpenStreetMap first (darkened by CSS in dark theme), then CARTO's dark
    // basemap, then — with no internet at all — just the country outline under the markers.
    // OSM refuses requests without a Referer (HTTP 403), so tiles send the site origin only.
    const PROVIDERS = [
      { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", className: "tiles",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' },
      { url: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", subdomains: "abcd", className: "tiles flat",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>' },
    ];
    let current = null;
    function useProvider(index) {
      if (current) map.removeLayer(current);
      const p = PROVIDERS[index];
      if (!p) {
        box.classList.add("offline");
        L.polygon(data.outline, { color: "#3fa7ff", weight: 1.2, fillColor: "#3fa7ff", fillOpacity: 0.08, interactive: false }).addTo(map).bringToBack();
        current = null;
        return;
      }
      let loaded = false;
      let errors = 0;
      current = L.tileLayer(p.url, {
        maxZoom: 18, subdomains: p.subdomains || "abc", className: p.className, attribution: p.attribution,
        referrerPolicy: "strict-origin-when-cross-origin", crossOrigin: false,
      });
      current.on("tileload", () => { loaded = true; });
      current.on("tileerror", () => {
        errors += 1;
        if (!loaded && errors >= 3) useProvider(index + 1);
      });
      current.addTo(map);
    }
    map.fitBounds(data.focus ? data.focus.bounds : ISRAEL, { padding: [16, 16] });
    useProvider(0);

    // one region in focus (regional command center): draw its border
    if (data.focus) {
      L.polygon(data.focus.polygon, { color: "#3fa7ff", weight: 2, dashArray: "6 4", fill: false, interactive: false }).addTo(map);
    }

    // national map: regions around the main cities, coloured by their worst open incident; click = regional command center
    const TONE = { critical: "#ff4d5e", severe: "#ff6f45", high: "#ff9a3c", medium: "#f2c84b", moderate: "#b9d35a", low: "#4fc27c" };
    const labels = [];
    (data.regions || []).forEach((r) => {
      const color = TONE[r.worst] || "#3fa7ff";
      const shape = L.polygon(r.polygon, { color, weight: 1.5, fillColor: color, fillOpacity: r.worst ? 0.14 : 0.04, className: "region" }).addTo(map);
      shape.on("mouseover", () => shape.setStyle({ fillOpacity: 0.3, weight: 2.5 }));
      shape.on("mouseout", () => shape.setStyle({ fillOpacity: r.worst ? 0.14 : 0.04, weight: 1.5 }));
      shape.on("click", () => { window.location.href = r.href; });
      shape.bindTooltip(card([["t", r.name], ["s", r.places],
        ["s", `${r.incidents} ${data.text.incidents} · ${r.critical} ${data.text.critical.toLowerCase()} · ${r.tasks} ${data.text.tasks}`],
        ["s", `${r.free}/${r.teams} ${data.text.teams}`], ["c", data.text.open + " →"]], dir), { sticky: true, className: "hover" });

      const label = node("a", "regionlabel " + (r.worst || "quiet"));
      label.href = r.href;
      label.appendChild(node("b", "", r.name));
      if (r.incidents) label.appendChild(node("span", "count", `⚠ ${r.incidents}`));
      if (r.critical) label.appendChild(node("span", "count crit", `● ${r.critical}`));
      if (r.tasks) label.appendChild(node("span", "count", `☑ ${r.tasks}`));
      L.marker([r.lat, r.lng], { icon: L.divIcon({ html: label, className: "regionpin", iconSize: null }), keyboard: false, zIndexOffset: -500 }).addTo(map);
      labels.push({ el: label, rank: r.critical * 100 + r.incidents * 10 + r.tasks });
    });

    // keep region labels readable: where they overlap, the busier region wins; zooming in reveals the rest
    function declutter() {
      const placed = [];
      labels.slice().sort((a, b) => b.rank - a.rank).forEach((item) => {
        item.el.classList.remove("hiddenlabel");
        const box = item.el.getBoundingClientRect();
        const hit = placed.some((p) => !(box.right < p.left || box.left > p.right || box.bottom < p.top || box.top > p.bottom));
        if (hit) item.el.classList.add("hiddenlabel");
        else placed.push(box);
      });
    }
    if (labels.length) {
      map.on("zoomend moveend", declutter);
      setTimeout(declutter, 120);
    }

    // cities
    data.cities.forEach((c) => {
      L.circleMarker([c.lat, c.lng], { radius: 3, color: "#dbe4ef", weight: 1, fillColor: "#0b1017", fillOpacity: 0.9, interactive: false })
        .bindTooltip(c.name, { permanent: true, direction: "top", offset: [0, -4], className: "city" })
        .addTo(map);
    });

    // critical infrastructure (simulated landmarks)
    data.assets.forEach((a) => {
      const color = CAT[a.category] || "#3fa7ff";
      L.circleMarker([a.lat, a.lng], { radius: 7, color, weight: 1.5, dashArray: "3 2", fillColor: color, fillOpacity: 0.28 })
        .bindTooltip(card([["t", a.name], ["s", [a.city, a.catlabel].filter(Boolean).join(" · ")],
          ["s", `${data.text.status}: ${a.status}`], ["m", a.sim ? data.text.simulated : ""]], dir), { direction: "top", offset: [0, -6], className: "hover" })
        .addTo(map);
    });

    // response units at their live position; teams on the road keep moving between page loads
    const moving = [];
    data.units.forEach((u) => {
      const color = STATE[u.state] || UNIT[u.status] || "#f2c84b";
      if (u.leg) {
        L.polyline([u.leg.from, u.leg.to], { color, weight: 1.5, opacity: 0.6, dashArray: "4 4", interactive: false }).addTo(map);
      }
      const dot = L.circleMarker([u.lat, u.lng], { radius: u.state === "base" || u.state === "off" ? 7 : 9, color,
        weight: u.lent ? 3 : 1.5, fillColor: color, fillOpacity: u.state === "base" || u.state === "off" ? 0 : 0.85 })
        .bindTooltip(card([["t", u.name], ["s", [u.org, u.kind].filter(Boolean).join(" · ")],
          ["s", u.statuslabel + (u.incident ? " · " + u.incident : "")]], dir), { direction: "top", offset: [0, -6], className: "hover" })
        .addTo(map);
      if (u.incident) dot.on("click", () => { window.location.href = "/incidents/" + encodeURIComponent(u.incident); });
      if (u.leg && (u.state === "en_route" || u.state === "returning" || u.state === "ready")) moving.push({ dot, leg: u.leg });
    });
    const step = () => {
      const t = Date.now();
      moving.forEach(({ dot, leg }) => {
        const f = Math.max(0, Math.min(1, (t - leg.start) / leg.ms));
        dot.setLatLng([leg.from[0] + (leg.to[0] - leg.from[0]) * f, leg.from[1] + (leg.to[1] - leg.from[1]) * f]);
      });
    };
    if (moving.length) setInterval(step, 100); // smooth: the dot glides along its route

    // incidents on top, critical ones pulsing
    data.incidents.sort((a, b) => a.score - b.score).forEach((i) => {
      const color = SEV[i.severity] || "#3fa7ff";
      const critical = i.severity === "critical" || i.severity === "severe";
      if (critical) {
        L.circleMarker([i.lat, i.lng], { radius: 16, color, weight: 2, fill: false, interactive: false, className: "ring" }).addTo(map);
      }
      L.circleMarker([i.lat, i.lng], { radius: critical ? 10 : 8, color: "#0b1017", weight: 2, fillColor: color, fillOpacity: 0.95 })
        .bindTooltip(card([["c", `${i.code} · ${i.sevlabel}`], ["t", i.title], ["s", i.place],
          ["s", `${data.text.risk}: ${i.score} · ${i.status}`], ["s", `${data.text.team}: ${i.team}`]], dir),
          { direction: "top", offset: [0, -10], className: "hover" })
        .on("click", () => { window.location.href = "/incidents/" + encodeURIComponent(i.code); })
        .addTo(map);
    });

    // legend + counter
    const legend = L.control({ position: "bottomleft" });
    legend.onAdd = () => {
      const el = node("div", "maplegend");
      el.dir = dir;
      el.appendChild(node("b", "", data.text.legend));
      ["critical", "severe", "high", "medium", "moderate", "low"].forEach((s) => {
        const row = node("div");
        const dot = node("i", "dot " + s);
        row.appendChild(dot);
        row.appendChild(document.createTextNode(data.text.sev[s]));
        el.appendChild(row);
      });
      const infra = node("div");
      infra.appendChild(node("i", "ring-key"));
      infra.appendChild(document.createTextNode(data.text.infra));
      el.appendChild(infra);
      el.appendChild(node("small", "", `${data.incidents.length} ${data.text.active}`));
      return el;
    };
    if (data.big) {
      legend.addTo(map);
    } else {
      const count = L.control({ position: "bottomleft" });
      count.onAdd = () => node("div", "maplegend", `${data.incidents.length} ${data.text.active}`);
      count.addTo(map);
    }

    // the map is created inside a laid-out grid; make sure it measures itself
    setTimeout(() => map.invalidateSize(), 50);
  }

  // Report page: the report, other reports of the same event, and the nearest teams with distance / ETA
  function spot(box) {
    if (!window.L) return;
    const src = document.getElementById(box.dataset.source);
    if (!src) return;
    const data = JSON.parse(src.textContent);
    const dir = data.lang === "he" ? "rtl" : "ltr";
    const map = L.map(box, { zoomControl: true, scrollWheelZoom: false });
    let tries = 0;
    const layer = () => {
      const urls = ["https://tile.openstreetmap.org/{z}/{x}/{y}.png", "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"];
      const tl = L.tileLayer(urls[tries], { maxZoom: 18, subdomains: "abcd", referrerPolicy: "strict-origin-when-cross-origin",
        className: tries ? "tiles flat" : "tiles", attribution: "&copy; OpenStreetMap" + (tries ? " &copy; CARTO" : "") });
      let ok = false, bad = 0;
      tl.on("tileload", () => { ok = true; });
      tl.on("tileerror", () => { bad += 1; if (!ok && bad >= 3 && tries < 1) { map.removeLayer(tl); tries += 1; layer(); } });
      tl.addTo(map);
    };
    layer();
    const r = data.report;
    const pts = [[r.lat, r.lng]];
    L.circle([r.lat, r.lng], { radius: 250, color: "#3fa7ff", weight: 1, dashArray: "4 4", fillOpacity: 0.05, interactive: false }).addTo(map);
    L.circleMarker([r.lat, r.lng], { radius: 10, color: "#0b1017", weight: 2, fillColor: r.verdict === "false" ? "#8496ad" : "#ff4d5e", fillOpacity: 0.95 })
      .bindTooltip(card([["c", `${r.code} · ${r.kind}`], ["t", r.claim]], dir), { direction: "top", className: "hover", permanent: true, offset: [0, -10] })
      .addTo(map);
    data.others.forEach((o) => {
      pts.push([o.lat, o.lng]);
      L.circleMarker([o.lat, o.lng], { radius: 7, color: "#ff9a3c", weight: 2, fillColor: "#ff9a3c", fillOpacity: 0.5 })
        .bindTooltip(card([["c", o.code], ["s", o.claim]], dir), { direction: "top", className: "hover" }).addTo(map);
    });
    data.teams.forEach((u, n) => {
      pts.push([u.lat, u.lng]);
      L.circleMarker([u.lat, u.lng], { radius: 8, color: n === 0 ? "#4fc27c" : "#3fa7ff", weight: 2, fillOpacity: 0 })
        .bindTooltip(card([["t", u.name], ["s", `${u.km} km · ETA ${u.eta} min`]], dir), { direction: "bottom", className: "hover" })
        .addTo(map);
      if (n === 0) L.polyline([[r.lat, r.lng], [u.lat, u.lng]], { color: "#4fc27c", weight: 2, dashArray: "6 6", interactive: false }).addTo(map);
    });
    map.fitBounds(L.latLngBounds(pts.slice(0, 3)).pad(0.6), { maxZoom: 15 });
    setTimeout(() => map.invalidateSize(), 50);
  }

  // City map: named infrastructure, every report (click = report page), the events and the teams around them
  const ICON = { healthcare: "✚", ems: "🚑", fire: "🚒", police: "🚓", municipal: "🏛", electricity: "⚡", solar: "☀", water: "💧",
                 sewage: "🚰", traffic: "🚦", transportation: "🚉", communications: "📡", cybersecurity: "🛡", emergency: "⚠" };
  const STATUS = { operational: "#4fc27c", restored: "#4fc27c", at_risk: "#f2c84b", degraded: "#ff9a3c", disrupted: "#ff4d5e", under_repair: "#3fa7ff" };
  const VERDICT = { pending: "#f2c84b", real: "#ff4d5e", false: "#8496ad" };
  function city(box) {
    if (!window.L) return;
    const src = document.getElementById(box.dataset.source);
    if (!src) return;
    const data = JSON.parse(src.textContent);
    const dir = data.lang === "he" ? "rtl" : "ltr";
    const map = L.map(box, { zoomControl: false, scrollWheelZoom: true, zoomSnap: 0.25 });
    L.control.zoom({ position: "topright" }).addTo(map);
    L.control.scale({ position: "bottomright", imperial: false }).addTo(map);
    let tries = 0;
    const layer = () => {
      const urls = ["https://tile.openstreetmap.org/{z}/{x}/{y}.png", "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"];
      const tl = L.tileLayer(urls[tries], { maxZoom: 19, subdomains: "abcd", referrerPolicy: "strict-origin-when-cross-origin",
        className: tries ? "tiles flat" : "tiles", attribution: "&copy; OpenStreetMap" + (tries ? " &copy; CARTO" : "") });
      let ok = false, bad = 0;
      tl.on("tileload", () => { ok = true; });
      tl.on("tileerror", () => { bad += 1; if (!ok && bad >= 3 && tries < 1) { map.removeLayer(tl); tries += 1; layer(); } });
      tl.addTo(map);
    };
    layer();

    const infra = L.layerGroup(), reports = L.layerGroup(), events = L.layerGroup(), teams = L.layerGroup();
    const pts = [];
    data.assets.forEach((a) => {
      const pin = node("span", "cpin", ICON[a.category] || "●");
      pin.style.borderColor = STATUS[a.status] || "#3fa7ff";
      if (a.status !== "operational" && a.status !== "restored") pin.classList.add("down");
      L.marker([a.lat, a.lng], { icon: L.divIcon({ html: pin, className: "cpinwrap", iconSize: [26, 26], iconAnchor: [13, 13] }) })
        .bindTooltip(card([["t", a.name], ["s", `${a.catlabel} · ${a.statuslabel}`], ["s", a.owner ? `${data.text.owner}: ${a.owner}` : ""],
          ["s", a.about], ["c", a.incidents.join(" · ")]], dir), { direction: "top", offset: [0, -12], className: "hover" })
        .on("click", () => { if (a.incidents.length) window.location.href = "/incidents/" + encodeURIComponent(a.incidents[0]); })
        .addTo(infra);
      pts.push([a.lat, a.lng]);
    });
    data.reports.forEach((r) => {
      const color = VERDICT[r.verdict] || "#f2c84b";
      L.circleMarker([r.lat, r.lng], { radius: 6 + Math.min(4, r.merged * 2), color: "#0b1017", weight: 1.5, fillColor: color, fillOpacity: 0.9 })
        .bindTooltip(card([["c", `${r.code} · ${r.time} · ${r.verdictlabel}`], ["t", r.claim], ["s", r.org],
          ["s", r.merged ? `⧉ ${r.merged + 1} ${data.text.merged}` : ""], ["c", data.text.open + " →"]], dir), { direction: "top", className: "hover" })
        .on("click", () => { window.location.href = "/reports/" + r.id; })
        .addTo(reports);
    });
    const SEVC = { critical: "#ff4d5e", severe: "#ff6f45", high: "#ff9a3c", medium: "#f2c84b", moderate: "#b9d35a", low: "#4fc27c" };
    data.incidents.forEach((i) => {
      const color = i.state === "false" ? "#8496ad" : SEVC[i.severity] || "#3fa7ff";
      L.circle([i.lat, i.lng], { radius: 250, color, weight: 1.5, dashArray: i.state === "false" ? "3 5" : null, fillColor: color, fillOpacity: 0.12 })
        .bindTooltip(card([["c", `${i.code} · ${i.sevlabel} ${i.score} · ${i.statelabel}`], ["t", i.title], ["s", i.place], ["s", i.team], ["c", data.text.open + " →"]], dir),
          { direction: "top", className: "hover" })
        .on("click", () => { window.location.href = "/incidents/" + encodeURIComponent(i.code); })
        .addTo(events);
      pts.push([i.lat, i.lng]);
    });
    const moving = [];
    const UCOL = { base: "#4fc27c", ready: "#f2c84b", en_route: "#3fa7ff", on_site: "#ff9a3c", returning: "#9b6cf0", off: "#8496ad" };
    data.units.forEach((u) => {
      const color = UCOL[u.state] || "#3fa7ff";
      if (u.leg) L.polyline([u.leg.from, u.leg.to], { color, weight: 1.5, opacity: 0.6, dashArray: "4 4", interactive: false }).addTo(teams);
      const dot = L.circleMarker([u.lat, u.lng], { radius: 7, color, weight: u.lent ? 3 : 1.5, fillColor: color, fillOpacity: u.state === "base" ? 0.15 : 0.85 })
        .bindTooltip(card([["t", u.name], ["s", u.org], ["s", u.statuslabel + (u.incident ? " · " + u.incident : "")]], dir), { direction: "top", className: "hover" })
        .addTo(teams);
      if (u.leg && (u.state === "en_route" || u.state === "returning" || u.state === "ready")) moving.push({ dot, leg: u.leg });
    });
    if (moving.length) setInterval(() => {
      const t = Date.now();
      moving.forEach(({ dot, leg }) => {
        const f = Math.max(0, Math.min(1, (t - leg.start) / leg.ms));
        dot.setLatLng([leg.from[0] + (leg.to[0] - leg.from[0]) * f, leg.from[1] + (leg.to[1] - leg.from[1]) * f]);
      });
    }, 100);
    [infra, events, teams, reports].forEach((g) => g.addTo(map));
    const overlays = {};
    overlays[data.text.infra] = infra; overlays[data.text.incidents] = events; overlays[data.text.reports] = reports; overlays[data.text.teams] = teams;
    L.control.layers(null, overlays, { position: "topleft", collapsed: false }).addTo(map);

    const legend = L.control({ position: "bottomleft" });
    legend.onAdd = () => {
      const el = node("div", "maplegend");
      el.dir = dir;
      [["#4fc27c", "operational"], ["#f2c84b", "at_risk"], ["#ff9a3c", "degraded"], ["#ff4d5e", "disrupted"]].forEach(([c, k]) => {
        const row = node("div"); const i = node("i", "dot"); i.style.background = c; row.appendChild(i);
        const sample = data.assets.find((a) => a.status === k);
        row.appendChild(document.createTextNode(sample ? sample.statuslabel : k)); el.appendChild(row);
      });
      return el;
    };
    legend.addTo(map);
    // frame the city core (within ~6 km of the center); outlying sites stay one pan away
    const core = pts.filter((q) => map.distance(q, data.center) <= 6000);
    map.fitBounds(core.length > 1 ? L.latLngBounds(core).pad(0.12) : L.latLng(data.center).toBounds(9000), { maxZoom: 15 });
    setTimeout(() => map.invalidateSize(), 50);
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".livemap").forEach(init);
    document.querySelectorAll(".spotmap").forEach(spot);
    document.querySelectorAll(".citymap").forEach(city);
  });
})();
