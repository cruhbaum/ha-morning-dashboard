/*
 * Morgen-Card für das Morgen-Dashboard (Home Assistant)
 *
 * Konfiguration:
 *   type: custom:morgen-card
 *   entity: sensor.max_status        # Pflicht: der Status-Sensor des Kindes
 *   title: Schulranzen               # optional
 *   ring_minutes: 60                 # optional: Länge des Countdown-Rings
 *   show_skip: true                  # optional: Knopf "Keine Schule"
 *   layout: side                     # optional: side (Uhr links, Liste rechts) | stacked (untereinander)
 */
const MORGEN_CARD_VERSION = "0.1.0";
const RING_RADIUS = 52;
const RING_LENGTH = 2 * Math.PI * RING_RADIUS;

const STATUS_COLOR = {
  ok: "var(--success-color, #43a047)",
  soon: "var(--warning-color, #ffa000)",
  urgent: "var(--error-color, #db4437)",
  departed: "var(--error-color, #db4437)",
  off: "var(--disabled-text-color, #9e9e9e)",
};

const STYLE = `
  :host { display: block; }
  ha-card { display: block; padding: 20px; container: card / inline-size; }
  .wrap { display: flex; flex-wrap: nowrap; gap: 20px 28px; align-items: flex-start; }

  /* Uhr (links) */
  .clock {
    flex: 0 0 clamp(124px, 34%, 176px); min-width: 0; text-align: center;
    container: clock / inline-size;
  }
  .ring { position: relative; width: 100%; aspect-ratio: 1; }
  .ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
  .ring circle { fill: none; stroke-width: 9; }
  .ring .track { stroke: color-mix(in srgb, var(--primary-text-color) 10%, transparent); }
  .ring .bar {
    stroke: var(--ring-color); stroke-linecap: round;
    stroke-dasharray: ${RING_LENGTH.toFixed(2)};
    transition: stroke-dashoffset 1s linear, stroke 0.4s;
  }
  .readout {
    position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 2px;
  }
  .big {
    font-size: clamp(26px, 23cqw, 40px); font-weight: 300; line-height: 1; letter-spacing: -0.5px;
    font-variant-numeric: tabular-nums; color: var(--primary-text-color);
  }
  .big.word { font-size: clamp(22px, 19cqw, 34px); font-weight: 400; }
  .unit { font-size: clamp(10.5px, 7.5cqw, 13px); color: var(--secondary-text-color); text-align: center; }
  .depart {
    margin-top: 12px; padding: 6px 12px; border: 0; border-radius: 10px; cursor: pointer;
    background: none; color: var(--primary-text-color); font: inherit; font-size: 15px; font-weight: 500;
  }
  .depart:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  .sub { margin-top: 2px; font-size: 13px; color: var(--secondary-text-color); min-height: 1.2em; }
  .skip {
    margin-top: 12px; padding: 8px 14px; border-radius: 10px; cursor: pointer; font: inherit; font-size: 13px;
    color: var(--secondary-text-color); background: none;
    border: 1px solid var(--divider-color);
  }
  .skip:hover { color: var(--primary-text-color); border-color: var(--secondary-text-color); }

  /* Checkliste */
  /* Checkliste (rechts) */
  .pack { flex: 1 1 0; min-width: 0; }
  .pack header { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
  h2 { margin: 0; font-size: 20px; font-weight: 500; color: var(--primary-text-color); }
  .count { font-size: 14px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  .count.complete { color: var(--success-color, #43a047); font-weight: 500; }
  .meter {
    height: 6px; margin: 10px 0 14px; border-radius: 3px; overflow: hidden;
    background: color-mix(in srgb, var(--primary-text-color) 10%, transparent);
  }
  .meter i {
    display: block; height: 100%; width: 0; border-radius: 3px;
    background: var(--primary-color); transition: width 0.3s ease, background 0.3s;
  }
  .meter.complete i { background: var(--success-color, #43a047); }
  h3 { margin: 16px 0 6px; font-size: 13px; font-weight: 500; color: var(--secondary-text-color); }
  h3:first-child { margin-top: 0; }
  .group { display: flex; flex-direction: column; gap: 6px; }

  .row {
    display: flex; align-items: center; gap: 14px; width: 100%; min-height: 54px;
    padding: 8px 14px 8px 10px; border: 0; border-radius: 14px; cursor: pointer; text-align: left;
    font: inherit; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--primary-text-color) 5%, transparent);
    transition: background 0.15s, opacity 0.2s;
  }
  .row:hover { background: color-mix(in srgb, var(--primary-text-color) 9%, transparent); }
  .row:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .box {
    flex: 0 0 auto; width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
    border: 2px solid var(--secondary-text-color); color: transparent; --mdc-icon-size: 20px;
    transition: background 0.15s, border-color 0.15s, color 0.15s;
  }
  .row.done .box { background: var(--success-color, #43a047); border-color: var(--success-color, #43a047); color: #fff; }
  .row.done { opacity: 0.62; }
  .row.done .name { text-decoration: line-through; }
  .txt { display: flex; flex-direction: column; min-width: 0; flex: 1 1 auto; }
  .name { font-size: 17px; line-height: 1.25; overflow-wrap: anywhere; }
  .why { font-size: 12.5px; color: var(--secondary-text-color); }
  .ico { flex: 0 0 auto; color: var(--secondary-text-color); --mdc-icon-size: 24px; }

  .note { padding: 14px 4px; color: var(--secondary-text-color); font-size: 14px; }
  .note.error { color: var(--error-color, #db4437); }

  /* Sehr schmale Karten (oder layout: stacked): untereinander */
  @container card (max-width: 400px) {
    .wrap { flex-wrap: wrap; justify-content: center; }
    .clock { flex: 0 0 176px; }
    .pack { flex: 1 1 100%; }
  }
  .wrap.stacked { flex-wrap: wrap; justify-content: center; }
  .wrap.stacked .clock { flex: 0 0 176px; }
  .wrap.stacked .pack { flex: 1 1 100%; }

  @media (prefers-reduced-motion: reduce) {
    .ring .bar, .meter i, .row, .box { transition: none; }
  }
`;

const pad = (n) => String(n).padStart(2, "0");
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

class MorgenCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._pending = {};
    this._signature = "";
    this._timer = null;
    this._build();
  }

  static getStubConfig(hass) {
    const found = Object.keys(hass.states).find(
      (id) => id.startsWith("sensor.") && hass.states[id].attributes.todo_entity !== undefined
    );
    return { entity: found || "sensor.max_status" };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Bitte 'entity' angeben (der Status-Sensor des Kindes, z. B. sensor.max_status).");
    }
    this._config = { ring_minutes: 60, show_skip: true, title: "Schulranzen", layout: "side", ...config };
    this._el?.wrap.classList.toggle("stacked", this._config.layout === "stacked");
    this._signature = "";
    if (this._hass) this._update();
  }

  getCardSize() {
    return 6;
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  connectedCallback() {
    if (!this._timer) this._timer = setInterval(() => this._tick(), 1000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
  }

  // ---------------------------------------------------------------- DOM
  _build() {
    const root = this.shadowRoot;
    root.innerHTML = `
      <style>${STYLE}</style>
      <ha-card>
        <div class="wrap">
          <section class="clock" aria-label="Restzeit bis zur Abfahrt">
            <div class="ring" role="timer">
              <svg viewBox="0 0 120 120" aria-hidden="true">
                <circle class="track" cx="60" cy="60" r="${RING_RADIUS}"></circle>
                <circle class="bar" cx="60" cy="60" r="${RING_RADIUS}"></circle>
              </svg>
              <div class="readout"><span class="big"></span><span class="unit"></span></div>
            </div>
            <button class="depart" type="button" title="Abfahrtszeit ändern"></button>
            <div class="sub"></div>
            <button class="skip" type="button" hidden></button>
          </section>
          <section class="pack">
            <header><h2></h2><span class="count"></span></header>
            <div class="meter" role="progressbar" aria-valuemin="0"><i></i></div>
            <div class="lists"></div>
          </section>
        </div>
      </ha-card>`;
    this._el = {
      wrap: root.querySelector(".wrap"),
      ring: root.querySelector(".ring"),
      bar: root.querySelector(".bar"),
      big: root.querySelector(".big"),
      unit: root.querySelector(".unit"),
      depart: root.querySelector(".depart"),
      sub: root.querySelector(".sub"),
      skip: root.querySelector(".skip"),
      title: root.querySelector("h2"),
      count: root.querySelector(".count"),
      meter: root.querySelector(".meter"),
      lists: root.querySelector(".lists"),
    };
    this._el.lists.addEventListener("click", (ev) => {
      const row = ev.target.closest(".row");
      if (row) this._toggle(row.dataset.id);
    });
    this._el.depart.addEventListener("click", () => this._moreInfo(this._attrs()?.time_entity));
    this._el.skip.addEventListener("click", () => this._toggleSkip());
  }

  _attrs() {
    const st = this._hass && this._config ? this._hass.states[this._config.entity] : null;
    return st ? st.attributes : null;
  }

  // ------------------------------------------------------------ Update
  _update() {
    if (!this._hass || !this._config) return;
    const st = this._hass.states[this._config.entity];
    this._el.title.textContent = this._config.title;
    if (!st) {
      this._el.lists.replaceChildren(this._note(`Entität nicht gefunden: ${this._config.entity}`, true));
      return;
    }
    if (st.state === "unavailable") {
      this._el.lists.replaceChildren(this._note("Das Morgen-Dashboard ist gerade nicht verfügbar.", true));
      return;
    }
    const a = st.attributes;

    // Optimistische Haken verwerfen, sobald HA sie bestätigt (oder nach 5 s).
    const items = a.items || [];
    for (const [id, p] of Object.entries(this._pending)) {
      const real = items.find((i) => i.id === id);
      if (!real || real.checked === p.value || Date.now() - p.ts > 5000) delete this._pending[id];
    }
    const view = items.map((i) => ({ ...i, checked: id_in(this._pending, i.id) ? this._pending[i.id].value : i.checked }));
    const done = view.filter((i) => i.checked).length;
    const total = view.length;

    // Kopf und Fortschritt
    const complete = total > 0 && done === total;
    this._el.count.textContent = a.skipped ? "" : total === 0 ? "Nichts zu packen" : complete ? "Alles drin" : `${done} von ${total}`;
    this._el.count.classList.toggle("complete", complete);
    this._el.meter.classList.toggle("complete", complete);
    this._el.meter.setAttribute("aria-valuemax", String(total));
    this._el.meter.setAttribute("aria-valuenow", String(done));
    this._el.meter.firstElementChild.style.width = total ? `${(done / total) * 100}%` : "0";
    this._el.meter.hidden = !!a.skipped;

    // Skip-Knopf
    const showSkip = this._config.show_skip !== false && a.switch_entity;
    this._el.skip.hidden = !showSkip;
    if (showSkip) {
      this._el.skip.textContent = a.skipped
        ? "Schule findet doch statt"
        : a.focus_label === "heute" ? "Heute keine Schule" : `${cap(a.focus_label)} keine Schule`;
    }

    // Liste nur neu aufbauen, wenn sich etwas geändert hat
    const sig = JSON.stringify([view, a.skipped, a.focus_label, a.schedule_state]);
    if (sig !== this._signature) {
      this._signature = sig;
      this._renderList(view, a);
    }
    this._tick();
  }

  _renderList(view, a) {
    const focused = this.shadowRoot.activeElement?.dataset?.id;
    const out = [];
    if (a.skipped) {
      out.push(this._note(`${cap(a.focus_label)} ist schulfrei. Es muss nichts gepackt werden.`));
    } else if (!view.length) {
      out.push(this._note("Die Liste ist leer. Punkte lassen sich in den Integrations-Optionen anlegen."));
    } else {
      const extras = view.filter((i) => i.kind !== "perm");
      const perm = view.filter((i) => i.kind === "perm");
      const both = extras.length && perm.length;
      if (extras.length) out.push(this._group(`Zusätzlich für ${a.focus_label}`, extras, both));
      if (perm.length) out.push(this._group("Immer dabei", perm, both));
    }
    this._el.lists.replaceChildren(...out);
    if (focused) this.shadowRoot.querySelector(`.row[data-id="${CSS.escape(focused)}"]`)?.focus();
  }

  _group(title, items, withHeading) {
    const frag = document.createDocumentFragment();
    if (withHeading) {
      const h = document.createElement("h3");
      h.textContent = title;
      frag.append(h);
    }
    const group = document.createElement("div");
    group.className = "group";
    for (const item of items) group.append(this._row(item));
    frag.append(group);
    return frag;
  }

  _row(item) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = `row${item.checked ? " done" : ""}`;
    row.dataset.id = item.id;
    row.setAttribute("role", "checkbox");
    row.setAttribute("aria-checked", String(!!item.checked));

    const box = document.createElement("span");
    box.className = "box";
    const check = document.createElement("ha-icon");
    check.setAttribute("icon", "mdi:check");
    box.append(check);

    const txt = document.createElement("span");
    txt.className = "txt";
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = item.text;
    txt.append(name);
    if (item.reason) {
      const why = document.createElement("span");
      why.className = "why";
      why.textContent = item.reason;
      txt.append(why);
    }
    row.append(box, txt);
    if (item.icon) {
      const ico = document.createElement("ha-icon");
      ico.className = "ico";
      ico.setAttribute("icon", item.icon);
      row.append(ico);
    }
    return row;
  }

  _note(text, error = false) {
    const el = document.createElement("div");
    el.className = `note${error ? " error" : ""}`;
    el.textContent = text;
    return el;
  }

  // -------------------------------------------------------------- Uhr
  _tick() {
    const a = this._attrs();
    if (!a) return;
    const depart = new Date(a.departure);
    const remaining = (depart.getTime() - Date.now()) / 1000;
    const warn = (a.warn_minutes ?? 15) * 60;
    const urgent = (a.urgent_minutes ?? 5) * 60;

    let status = "ok";
    if (a.skipped) status = "off";
    else if (remaining < 0) status = "departed";
    else if (remaining <= urgent) status = "urgent";
    else if (remaining <= warn) status = "soon";

    const hhmm = `${pad(depart.getHours())}:${pad(depart.getMinutes())}`;
    const today = a.focus_label === "heute";
    let big, unit, frac;
    this._el.big.classList.remove("word");

    if (status === "off") {
      big = "Frei"; unit = "keine Schule"; frac = 0;
      this._el.big.classList.add("word");
    } else if (status === "departed") {
      big = "Los!"; unit = "Zeit ist um"; frac = 0;
      this._el.big.classList.add("word");
    } else if (!today) {
      big = hhmm; unit = "Uhr"; frac = 1;
    } else {
      const s = Math.max(0, Math.floor(remaining));
      const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
      if (h >= 1) { big = `${h}:${pad(m)}`; unit = "Std."; }
      else { big = `${m}:${pad(sec)}`; unit = "Min."; }
      frac = Math.min(1, remaining / ((this._config.ring_minutes || 60) * 60));
    }

    this._el.ring.style.setProperty("--ring-color", STATUS_COLOR[status]);
    this._el.bar.style.strokeDashoffset = String(RING_LENGTH * (1 - frac));
    this._el.big.textContent = big;
    this._el.unit.textContent = unit;
    this._el.ring.setAttribute("aria-label", status === "off" ? "Keine Schule" : `${big} ${unit}`);

    this._el.depart.hidden = status === "off";
    this._el.depart.textContent = `Abfahrt ${hhmm} Uhr`;
    const source = { override: "heute geändert", auto: "nach Stundenplan", weekday: "für diesen Wochentag" }[a.departure_source];
    this._el.sub.textContent = [a.weekday, source].filter(Boolean).join(", ");
  }

  // ----------------------------------------------------------- Aktionen
  _toggle(id) {
    const a = this._attrs();
    if (!a || !a.todo_entity) return;
    const item = (a.items || []).find((i) => i.id === id);
    if (!item) return;
    const current = id_in(this._pending, id) ? this._pending[id].value : item.checked;
    const next = !current;
    this._pending[id] = { value: next, ts: Date.now() };
    this._signature = "";
    this._update();
    this._hass
      .callService("todo", "update_item", { item: id, status: next ? "completed" : "needs_action" }, { entity_id: a.todo_entity })
      .catch(() => {
        delete this._pending[id];
        this._signature = "";
        this._update();
      });
  }

  _toggleSkip() {
    const a = this._attrs();
    if (!a || !a.switch_entity) return;
    this._hass.callService("switch", a.skipped ? "turn_off" : "turn_on", {}, { entity_id: a.switch_entity });
  }

  _moreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }
}

function id_in(map, id) {
  return Object.prototype.hasOwnProperty.call(map, id);
}

if (!customElements.get("morgen-card")) customElements.define("morgen-card", MorgenCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "morgen-card",
  name: "Morgen-Card",
  description: "Restzeit bis zur Abfahrt und Checkliste für den Schulranzen",
});
console.info(`%c MORGEN-CARD %c ${MORGEN_CARD_VERSION} `, "background:#43a047;color:#fff", "");
