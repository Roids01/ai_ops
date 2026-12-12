(() => {
  const cls = ["gd-ok", "gd-hot", "gd-cold", "gd-stale"];
  const set = (el, s) => { el.classList.remove(...cls); if (s) el.classList.add(s); };

  const apply = () => {
    document.querySelectorAll(".services-group").forEach((g) => {
      const h2 = g.querySelector("h2");
      if (!h2 || h2.textContent.trim().toLowerCase() !== "garden") return;

      g.querySelectorAll(".service-block").forEach((b) => {
        const lbl = (b.querySelector(".service-block-label")?.textContent || "").trim().toLowerCase();
        const v = b.querySelector(".service-block-value");
        if (!v) return;
        const txt = v.textContent.trim();
        const num = parseFloat(txt);

        if (lbl === "reservoir" || lbl === "reservoir water") {
          if (!Number.isNaN(num)) set(b, num > 72 ? "gd-hot" : num < 60 ? "gd-cold" : "gd-ok");
        } else if (lbl === "air") {
          if (!Number.isNaN(num)) set(b, num > 90 ? "gd-hot" : num < 55 ? "gd-cold" : "gd-ok");
        } else if (lbl === "updated") {
          const full = /\d{4}-\d{2}-\d{2}/.test(txt) ? txt : (v.dataset.raw || txt);
          const m = full.match(/(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(?::\d{2})?/);
          if (m) {
            v.dataset.raw = full;
            v.title = full;
            if (txt !== m[2]) v.textContent = m[2];
            const ageMin = (Date.now() - new Date(`${m[1]}T${m[2]}:00`).getTime()) / 60000;
            set(b, ageMin > 30 ? "gd-stale" : "");
          }
        }
      });
    });
  };

  new MutationObserver(apply).observe(document.body, { childList: true, subtree: true, characterData: true });
  setInterval(apply, 60000);
  apply();
})();

/* === skynet-polish v1 BEGIN (Garden states, MBTA boards, tabs) === */
(() => {
  // ---------- config ----------
  const GARDEN_CARDS = ["Air & Light", "Hydro & Peppers"];
  const GARDEN_RULES = {           // label: [okLo, okHi, warnLo, warnHi]
    "air": [60, 85, 55, 90],
    "reservoir": [65, 72, 60, 76],
    "humidity": [40, 70, 30, 80],
  };
  const GARDEN_NEUTRAL = ["light", "pepper soil"];
  const STALE_MIN = 30, SKEW_MIN = 2;

  const COMMUTE_CARD = "Chelsea ⇄ Brigham Circle";
  const RAIL_CARD = "Commuter Rail";
  const STATIONS_CARD = "My Stations";
  const BUS_CARD = "Buses";

  const STATION_LINES = {
    "Malden Center": ["orange"], "Wellington": ["orange"], "Assembly": ["orange"],
    "Chinatown": ["orange"], "Back Bay": ["orange"],
    "North Station": ["orange", "green"], "Haymarket": ["orange", "green"],
    "Park Street": ["red", "green"],
    "Boylston": ["green"], "Longwood Medical": ["green"], "Brigham Circle": ["green"],
  };
  const HEADSIGN_LINE = {
    "Oak Grove": "orange", "Forest Hills": "orange",
    "Alewife": "red", "Ashmont": "red", "Braintree": "red",
    "BC": "green", "Clev Cir": "green", "Riverside": "green", "Heath St": "green",
    "Medford": "green", "Union Sq": "green", "Gov Ctr": "green", "Park St": "green",
    "North": "green", "Kenmore": "green", "Lechmere": "green",
    "Haymarket": "green", "Copley": "green", "Babcock St": "green", "St. Mary's St": "green", "Brookline Hills": "green",
  };

  // ---------- helpers ----------
  const card = (name) => document.querySelector(`[data-name="${CSS.escape(name)}"]`);
  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };
  const STATES = ["sk-ok", "sk-warn", "sk-bad", "sk-neutral"];
  const setState = (node, state) => {
    if (!node) return;
    STATES.forEach((s) => node.classList.toggle(s, s === state));
    node.classList.add("sk-state");
  };

  // Rows of a customapi "list" card: [{row, label, valueBox, text}]
  // Found by label text, so no Tailwind class names are assumed.
  const listRows = (c, labels) => {
    const out = [];
    if (!c) return out;
    const leaves = [...c.querySelectorAll(".service-container *")]
      .filter((n) => !n.closest(".sk-render") && n.children.length === 0);
    for (const label of leaves) {
      const t = label.textContent.trim();
      if (labels && !labels.includes(t)) continue;
      const row = label.parentElement;
      if (!row || row.children.length < 2) continue;
      const valueBox = [...row.children].find((ch) => ch !== label && !ch.classList.contains("sk-render"));
      if (!valueBox) continue;
      out.push({ row, label, valueBox, text: valueBox.textContent.trim(), name: t });
    }
    return out;
  };

  // Render our own copy of a value next to React's (hidden) one. React keeps
  // updating its node; we re-render only when the raw text changes.
  const render = (r, kind, build) => {
    r.row.classList.add("sk-row", `sk-row-${kind}`);
    r.label.classList.add("sk-label");
    r.valueBox.classList.add("sk-src");
    let out = r.row.querySelector(":scope > .sk-render");
    if (out && out.dataset.raw === r.text) return;
    if (!out) {
      out = el("div", "sk-render");
      r.row.appendChild(out);
    }
    out.dataset.raw = r.text;
    out.replaceChildren(...build(r.text));
  };

  const timeSpan = (tok) => {
    const sched = tok.endsWith("*");
    return el("span", "sk-time" + (sched ? " sk-sched" : ""), tok);
  };
  const minutesValue = (text) => {
    if (/suspend/i.test(text)) return [el("span", "sk-flag sk-bad-text", text)];
    const m = text.match(/^(.*?)\s*min$/);
    if (!m) return [el("span", "sk-muted", text)];
    const parts = [];
    m[1].split(/,\s*/).forEach((tok, i) => {
      if (i) parts.push(el("span", "sk-sep", ","));
      parts.push(timeSpan(tok));
    });
    parts.push(el("span", "sk-unit", "min"));
    return parts;
  };

  // ---------- Garden ----------
  const ageMinutes = (hhmm) => {
    const m = hhmm.match(/^(\d{1,2}):(\d{2})$/);
    if (!m) return null;
    const now = new Date();
    let age = now.getHours() * 60 + now.getMinutes() - (+m[1] * 60 + +m[2]);
    if (age < -SKEW_MIN) age += 1440;   // later than now => yesterday
    return Math.max(age, 0);
  };
  const garden = () => {
    for (const name of GARDEN_CARDS) {
      const c = card(name);
      if (!c) continue;
      c.querySelectorAll(".service-block").forEach((b) => {
        const label = (b.querySelector(".service-block-label")?.textContent || "").trim().toLowerCase();
        const valueText = (b.querySelector(".service-block-value")?.textContent || "").trim();
        if (GARDEN_RULES[label]) {
          const v = parseFloat(valueText);
          if (isNaN(v)) return setState(b, "sk-neutral");
          const [ol, oh, wl, wh] = GARDEN_RULES[label];
          setState(b, v >= ol && v <= oh ? "sk-ok" : v >= wl && v <= wh ? "sk-warn" : "sk-bad");
        } else if (GARDEN_NEUTRAL.includes(label)) {
          setState(b, "sk-neutral");
        } else if (label === "updated") {
          const age = ageMinutes(valueText);
          setState(b, age != null && age > STALE_MIN ? "sk-bad" : "sk-neutral");
          b.title = age == null ? "" : `Last reading ${age} min ago`;
        }
      });
    }
  };

  // ---------- Transit ----------
  const commute = () => {
    const c = card(COMMUTE_CARD);
    if (!c) return;
    c.classList.add("sk-board");
    for (const r of listRows(c)) {
      if (r.name === "Service") {
        const good = /^good service$/i.test(r.text);
        r.row.classList.toggle("sk-alert", !good);
        render(r, "service", (t) => [el("span", good ? "sk-pill sk-ok-text" : "sk-alert-text", t)]);
      } else if (r.name === "Updated") {
        render(r, "plain", (t) => [el("span", "sk-muted", t)]);
      } else {
        render(r, "times", minutesValue);
      }
    }
  };

  const rail = () => {
    const c = card(RAIL_CARD);
    if (!c) return;
    c.classList.add("sk-board", "sk-rail");
    for (const r of listRows(c)) {
      render(r, "times", (t) => {
        if (!/\d/.test(t)) return [el("span", "sk-muted", t)];
        const parts = [];
        t.split(/,\s*/).forEach((tok, i) => {
          if (i) parts.push(el("span", "sk-sep", ","));
          if (/cancel/i.test(tok)) return parts.push(el("span", "sk-flag sk-bad-text", "cancelled"));
          const late = /\(late\)/i.test(tok);
          parts.push(el("span", "sk-time", tok.replace(/\s*\(late\)/i, "")));
          if (late) parts.push(el("span", "sk-flag sk-warn-text", "late"));
        });
        return parts;
      });
    }
  };

  const stations = () => {
    const c = card(STATIONS_CARD);
    if (!c) return;
    c.classList.add("sk-board", "sk-stations");
    for (const r of listRows(c, Object.keys(STATION_LINES))) {
      const lines = STATION_LINES[r.name];
      r.label.dataset.lines = lines.join(" ");
      const greenOnly = lines.length === 1 && lines[0] === "green";
      r.row.classList.toggle("sk-empty", !/\d|now/.test(r.text));
      render(r, "station", (t) => {
        if (!/\d|now/.test(t)) return [el("span", "sk-muted sk-dash", t || "—")];
        return t.split(/\s*·\s*/).map((part) => {
          const m = part.match(/^(.*\S)\s+(now|\d+)$/);
          const sign = m ? m[1] : part;
          const line = HEADSIGN_LINE[sign] || (greenOnly ? "green" : "unknown");
          const chip = el("span", "sk-chip");
          chip.append(el("span", `sk-dot sk-line-${line}`), el("span", "sk-sign", sign));
          if (m) chip.append(el("span", "sk-time", m[2]));
          return chip;
        });
      });
    }
  };

  const buses = () => {   // future Buses card: rows like "111" -> "4, 14 min"
    const c = card(BUS_CARD);
    if (!c) return;
    c.classList.add("sk-board", "sk-buses");
    for (const r of listRows(c)) render(r, "times", minutesValue);
  };

  // ---------- Tabs ----------
  const tabs = () => {
    const names = ["Commute", "Ops", "Garden"]; // must match tab: values in settings.yaml
    const hash = decodeURIComponent(location.hash.replace("#", "")).toLowerCase();
    document.querySelectorAll("button, a").forEach((b) => {
      const t = b.textContent.trim();
      // Skip cards and group headings: "Commute"/"Garden" are also group names.
      if (!names.includes(t) || b.closest(".service-card, .services-group")) return;
      b.classList.add("sk-tab");
      const active = hash ? hash === t.toLowerCase() : t === names[0];
      b.classList.toggle("sk-tab-active", active);
    });
  };

  // ---------- run ----------
  const apply = () => {
    for (const f of [garden, commute, rail, stations, buses, tabs]) {
      try { f(); } catch (e) { console.warn("skynet-polish:", f.name, e); }
    }
  };
  let queued = false;
  const schedule = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; apply(); });
  };
  new MutationObserver(schedule).observe(document.body, {
    childList: true, subtree: true, characterData: true,
  });
  window.addEventListener("hashchange", schedule);
  setInterval(apply, 30000);   // "Updated" goes stale with no DOM change
  apply();
})();
/* === skynet-polish v1 END === */
