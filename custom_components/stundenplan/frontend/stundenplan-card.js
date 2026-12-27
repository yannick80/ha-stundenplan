/**
 * Stundenplan Card – shows a child's timetable from the Stundenplan integration:
 * the week (Monday to Friday of the shown day) or the shown day only, with the
 * current lesson marked, subject colours, rooms and things to take along.
 * https://github.com/yannick80/ha-stundenplan
 *
 * Plain custom element, no build step and no dependencies. It only reads the
 * attributes of sensor.<child>_stundenplan; the timetable itself is maintained
 * in the integration's options. Served and loaded by the integration.
 */

(function () {
"use strict";

const VERSION = "0.3.0";
const VIEWS = ["week", "day"];

const DEFAULTS = {
  view: "week",
  show_times: true,
  show_rooms: true,
  show_teachers: false,
  show_items: true,
  show_header: true,
};

const STRINGS = {
  de: {
    week: "KW",
    week_letter: "{l}-Woche",
    lesson: "Std.",
    items: "Mitbringen",
    free_day: "frei",
    no_lessons: "Kein Unterricht",
    no_timetable: "Noch kein Stundenplan. Trage ihn unter Einstellungen › Geräte & Dienste › Stundenplan › Konfigurieren ein.",
    no_entity: "Wähle einen Stundenplan-Sensor aus.",
    not_found: "Entität nicht gefunden: {e}",
    wrong_entity: "{e} ist kein Stundenplan-Sensor der Stundenplan-Integration.",
    editor: {
      entity: "Stundenplan-Sensor",
      title: "Titel (leer = Name des Kindes)",
      view: "Ansicht",
      view_week: "Woche",
      view_day: "Tag",
      show_header: "Kopfzeile zeigen",
      show_times: "Uhrzeiten zeigen",
      show_rooms: "Räume zeigen",
      show_teachers: "Lehrer zeigen",
      show_items: "Mitbringen zeigen",
    },
  },
  en: {
    week: "CW",
    week_letter: "week {l}",
    lesson: "lessons",
    items: "Take along",
    free_day: "no school",
    no_lessons: "No lessons",
    no_timetable: "No timetable yet. Add it under Settings › Devices & services › Stundenplan › Configure.",
    no_entity: "Pick a Stundenplan sensor.",
    not_found: "Entity not found: {e}",
    wrong_entity: "{e} is not a timetable sensor of the Stundenplan integration.",
    editor: {
      entity: "Timetable sensor",
      title: "Title (empty = the child's name)",
      view: "View",
      view_week: "Week",
      view_day: "Day",
      show_header: "Show header",
      show_times: "Show times",
      show_rooms: "Show rooms",
      show_teachers: "Show teachers",
      show_items: "Show things to take along",
    },
  },
};

function strings(hass) {
  const lang = String((hass && (hass.locale && hass.locale.language)) || (hass && hass.language) || "en");
  return lang.toLowerCase().indexOf("de") === 0 ? STRINGS.de : STRINGS.en;
}

function fmt(text, values) {
  return String(text).replace(/\{(\w+)\}/g, (m, k) => (values[k] === undefined ? m : values[k]));
}

function esc(value) {
  return String(value === undefined || value === null ? "" : value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const COLOR_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;

function safeColor(value) {
  return COLOR_RE.test(String(value || "")) ? String(value) : "";
}

function list(value) {
  return Array.isArray(value) ? value : [];
}

function isoWeek(isoDate) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoDate || ""));
  if (!m) return null;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const start = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil(((d - start) / 86400000 + 1) / 7);
}

function shortDate(isoDate) {
  const m = /^\d{4}-(\d{2})-(\d{2})$/.exec(String(isoDate || ""));
  return m ? `${+m[2]}.${+m[1]}.` : "";
}

function childName(state) {
  const name = String((state.attributes && state.attributes.friendly_name) || "");
  // "Mia Stundenplan" / "Mia Timetable" → "Mia"
  return name.replace(/\s+(Stundenplan|Timetable)$/i, "") || name;
}

// ------------------------------------------------------------ model

/** Everything the card shows, from the sensor state and the card config. */
function model(state, config) {
  const cfg = { ...DEFAULTS, ...(config || {}) };
  const a = (state && state.attributes) || {};
  const days = list(a.week_days);
  const periods = list(a.periods);
  const hasTimetable = days.length > 0;
  const shownDate = a.date || null;
  const rows = Math.max(0, ...days.map((d) => list(d.lessons).length), a.lessons ? list(a.lessons).length : 0);
  const period = (i) => {
    const p = periods[i];
    return p && p.start && p.end ? { start: p.start, end: p.end } : null;
  };
  const lesson = (l) => ({
    number: l.number,
    subject: String(l.subject || ""),
    room: String(l.room || ""),
    teacher: String(l.teacher || ""),
    start: l.start || null,
    end: l.end || null,
    color: safeColor(l.color),
    state: l.state === "now" || l.state === "past" ? l.state : "",
  });
  return {
    config: cfg,
    title: cfg.title !== undefined && cfg.title !== null && cfg.title !== "" ? String(cfg.title) : childName(state || {}),
    label: String((state && state.state) || ""),
    hasTimetable,
    shownDate,
    week: a.week || "",
    weekNumber: isoWeek(shownDate || (days[0] && days[0].date)),
    summary: String(a.summary || ""),
    items: String(a.items || ""),
    rows,
    periods: Array.from({ length: rows }, (_, i) => period(i)),
    days: days.map((d) => ({
      date: d.date,
      weekday: d.weekday || "",
      label: d.label || "",
      schoolDay: d.school_day !== false,
      shown: d.date === shownDate,
      lessons: list(d.lessons).map(lesson),
    })),
    lessons: list(a.lessons).map(lesson),
  };
}

// ------------------------------------------------------------ rendering

function cellStyle(color) {
  if (!color) return "";
  return ` style="--sp-subject:${color}"`;
}

function lessonDetails(l, cfg) {
  const parts = [];
  if (cfg.show_rooms && l.room) parts.push(esc(l.room));
  if (cfg.show_teachers && l.teacher) parts.push(esc(l.teacher));
  return parts.length ? `<div class="meta">${parts.join(" · ")}</div>` : "";
}

function headerHtml(m, t) {
  if (!m.config.show_header) return "";
  const bits = [];
  if (m.weekNumber) bits.push(`${t.week} ${m.weekNumber}`);
  if (m.week) bits.push(esc(fmt(t.week_letter, { l: m.week })));
  return `<div class="head">
      <div class="title">${esc(m.title)}</div>
      <div class="sub">${bits.join(" · ")}</div>
    </div>`;
}

function itemsHtml(m, t) {
  if (!m.config.show_items || !m.items) return "";
  return `<div class="items"><ha-icon icon="mdi:bag-personal-outline"></ha-icon><span><b>${esc(t.items)}:</b> ${esc(m.items)}</span></div>`;
}

function weekHtml(m, t) {
  const cfg = m.config;
  const head = m.days
    .map((d) => {
      const cls = ["day"];
      if (d.shown) cls.push("shown");
      if (!d.schoolDay) cls.push("off");
      return `<th class="${cls.join(" ")}"><span class="wd">${esc(d.weekday)}</span><span class="dt">${esc(shortDate(d.date))}</span></th>`;
    })
    .join("");
  let body = "";
  for (let i = 0; i < m.rows; i++) {
    const p = m.periods[i];
    const time = cfg.show_times && p ? `<span class="tm">${esc(p.start)}<br>${esc(p.end)}</span>` : "";
    let row = `<th class="num"><span class="n">${i + 1}</span>${time}</th>`;
    m.days.forEach((d) => {
      if (!d.schoolDay) {
        row += i === 0 ? `<td class="off" rowspan="${m.rows}"><span>${esc(t.free_day)}</span></td>` : "";
        return;
      }
      const l = d.lessons[i];
      if (!l || !l.subject) {
        row += `<td class="empty${d.shown ? " shown" : ""}"></td>`;
        return;
      }
      const cls = ["lesson"];
      if (l.color) cls.push("colored");
      if (l.state) cls.push(l.state);
      if (d.shown) cls.push("shown");
      row += `<td class="${cls.join(" ")}"${cellStyle(l.color)}><div class="subj">${esc(l.subject)}</div>${lessonDetails(l, cfg)}</td>`;
    });
    body += `<tr>${row}</tr>`;
  }
  return `<table class="week"><thead><tr><th class="num"></th>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function dayHtml(m, t) {
  const cfg = m.config;
  const lessons = m.lessons;
  const head = `<div class="dayhead"><span class="lbl">${esc(m.label)}</span>${
    m.shownDate ? `<span class="dt">${esc(shortDate(m.shownDate))}</span>` : ""
  }</div>`;
  // a long break has no shown day: its summary says when school starts again
  if (!lessons.some((l) => l.subject)) return `${head}<div class="hint">${esc(!m.shownDate && m.summary ? m.summary : t.no_lessons)}</div>`;
  const rows = lessons
    .map((l) => {
      const cls = ["row"];
      if (!l.subject) cls.push("gap");
      if (l.color) cls.push("colored");
      if (l.state) cls.push(l.state);
      const time = cfg.show_times && l.start ? `<span class="tm">${esc(l.start)}–${esc(l.end)}</span>` : "";
      return `<div class="${cls.join(" ")}"${cellStyle(l.color)}>
          <span class="n">${esc(l.number)}</span>
          <div class="main"><div class="subj">${esc(l.subject || "–")}</div>${lessonDetails(l, cfg)}</div>
          ${time}
        </div>`;
    })
    .join("");
  return `${head}<div class="list">${rows}</div>`;
}

function cardHtml(state, config, t) {
  const m = model(state, config);
  if (!m.hasTimetable) return `${headerHtml(m, t)}<div class="hint">${esc(t.no_timetable)}</div>`;
  const body = m.config.view === "day" ? dayHtml(m, t) : weekHtml(m, t);
  return `${headerHtml(m, t)}${body}${itemsHtml(m, t)}`;
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 14px 14px 12px; overflow: hidden; container-type: inline-size; cursor: pointer;
    --sp-now: var(--primary-color, #03a9f4); }
  .head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
  .title { font-size: 16px; font-weight: 500; color: var(--primary-text-color); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
  .hint { color: var(--secondary-text-color); font-size: 14px; line-height: 1.5; }
  .error { color: var(--error-color, #db4437); font-size: 14px; }

  table.week { width: 100%; border-collapse: separate; border-spacing: 3px; table-layout: fixed; margin: -3px; width: calc(100% + 6px); }
  .week th.num { width: 44px; font-weight: 400; text-align: left; vertical-align: middle; padding: 0 2px; }
  .week th.num .n { display: block; font-size: 13px; font-weight: 500; color: var(--primary-text-color); }
  .week th.num .tm { display: block; font-size: 10px; line-height: 1.25; color: var(--secondary-text-color); }
  .week th.day { font-weight: 400; padding: 2px 0 4px; border-radius: 8px; }
  .week th.day .wd { display: block; font-size: 13px; font-weight: 500; color: var(--primary-text-color); }
  .week th.day .dt { display: block; font-size: 11px; color: var(--secondary-text-color); }
  .week th.day.shown { background: color-mix(in srgb, var(--sp-now) 14%, transparent); }
  .week th.day.shown .wd { color: var(--sp-now); }
  .week th.day.off .wd { color: var(--secondary-text-color); }
  .week td { height: 40px; padding: 4px 5px; border-radius: 8px; vertical-align: middle; text-align: center;
    background: rgba(127,127,127,0.08); overflow: hidden; }
  .week td.empty { background: transparent; }
  .week td.empty.shown { background: color-mix(in srgb, var(--sp-now) 5%, transparent); }
  .week td.colored { background: color-mix(in srgb, var(--sp-subject) 22%, transparent); }
  .week td.past { opacity: 0.45; }
  .week td.now { box-shadow: inset 0 0 0 2px var(--sp-now); }
  .week td.off { background: repeating-linear-gradient(135deg, rgba(127,127,127,0.07) 0 6px, transparent 6px 12px);
    color: var(--secondary-text-color); font-size: 12px; }
  .week td.off span { writing-mode: vertical-rl; transform: rotate(180deg); }
  .subj { font-size: 13px; font-weight: 500; color: var(--primary-text-color); line-height: 1.2;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta { font-size: 10px; color: var(--secondary-text-color); line-height: 1.25; margin-top: 1px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .dayhead { display: flex; align-items: baseline; gap: 8px; margin-bottom: 8px; }
  .dayhead .lbl { font-size: 14px; font-weight: 500; color: var(--sp-now); }
  .dayhead .dt { font-size: 12px; color: var(--secondary-text-color); }
  .list { display: flex; flex-direction: column; gap: 4px; }
  .row { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border-radius: 10px;
    background: rgba(127,127,127,0.08); border-left: 4px solid transparent; }
  .row.colored { border-left-color: var(--sp-subject); background: color-mix(in srgb, var(--sp-subject) 12%, transparent); }
  .row.gap { background: transparent; }
  .row.gap .subj { color: var(--secondary-text-color); font-weight: 400; }
  .row.past { opacity: 0.45; }
  .row.now { box-shadow: inset 0 0 0 2px var(--sp-now); }
  .row .n { flex: none; width: 18px; font-size: 13px; font-weight: 500; color: var(--secondary-text-color); text-align: center; }
  .row .main { flex: 1 1 auto; min-width: 0; }
  .row .subj { font-size: 14px; }
  .row .meta { font-size: 12px; }
  .row .tm { flex: none; font-size: 12px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }

  .items { display: flex; align-items: center; gap: 6px; margin-top: 10px; font-size: 13px; color: var(--primary-text-color); }
  .items ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); flex: none; }
  .items b { font-weight: 500; }

  @container (max-width: 380px) {
    .week th.num { width: 22px; }
    .week th.num .tm { display: none; }
    .week td { padding: 3px 2px; height: 34px; }
    .subj { font-size: 11px; }
    .meta { display: none; }
  }
`;

// ------------------------------------------------------------ card

class StundenplanCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("stundenplan-card-editor");
  }

  static getStubConfig(hass) {
    const id = Object.keys((hass && hass.states) || {}).find((e) => isTimetable(hass.states[e]));
    return id ? { entity: id } : {};
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._signature = "";
  }

  setConfig(config) {
    if (config === null || config === undefined) config = {};
    if (typeof config !== "object") throw new Error("Invalid configuration");
    if (config.entity && String(config.entity).indexOf("sensor.") !== 0) {
      throw new Error("'entity' must be a sensor of the Stundenplan integration");
    }
    if (config.view !== undefined && VIEWS.indexOf(config.view) < 0) {
      throw new Error("'view' must be week or day");
    }
    this._config = { ...config };
    this._signature = "";
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    return this._config && this._config.view === "day" ? 5 : 7;
  }

  getGridOptions() {
    return this._config && this._config.view === "day"
      ? { columns: 6, min_columns: 4, rows: "auto" }
      : { columns: 12, min_columns: 6, rows: "auto" };
  }

  _update() {
    if (!this._config || !this._hass) return;
    const t = strings(this._hass);
    const id = this._config.entity;
    const state = id ? this._hass.states[id] : undefined;
    const signature = JSON.stringify([this._config, state && state.state, state && state.attributes, t === STRINGS.de]);
    if (signature === this._signature) return;
    this._signature = signature;
    let inner;
    if (!id) inner = `<div class="hint">${esc(t.no_entity)}</div>`;
    else if (!state) inner = `<div class="error">${esc(fmt(t.not_found, { e: id }))}</div>`;
    else if (!isTimetable(state)) {
      inner = `<div class="error">${esc(fmt(t.wrong_entity, { e: id }))}</div>`;
    } else inner = cardHtml(state, this._config, t);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${inner}</ha-card>`;
    const card = this.shadowRoot.querySelector("ha-card");
    if (card && id) card.addEventListener("click", () => this._moreInfo(id));
  }

  _moreInfo(entityId) {
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }
}

function isTimetable(state) {
  return !!(state && state.attributes && Array.isArray(state.attributes.week_days) && "display" in state.attributes);
}

// ------------------------------------------------------------ editor

class StundenplanCardEditor extends HTMLElement {
  constructor() {
    super();
    this._config = {};
  }

  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  connectedCallback() {
    this._ensureForm();
  }

  async _ensureForm() {
    if (customElements.get("ha-form")) return;
    // ha-form is loaded lazily by HA; loading the editor of a built-in card pulls it in.
    try {
      const helpers = await window.loadCardHelpers();
      const card = await helpers.createCardElement({ type: "button", entity: "sun.sun" });
      if (card && card.constructor && card.constructor.getConfigElement) {
        await card.constructor.getConfigElement();
      }
    } catch (e) {
      /* ignore – the form will appear once ha-form is defined */
    }
    await customElements.whenDefined("ha-form");
    this._render();
  }

  _schema() {
    const e = strings(this._hass).editor;
    const toggle = (name) => ({ name, selector: { boolean: {} } });
    return [
      { name: "entity", selector: { entity: { filter: [{ integration: "stundenplan", domain: "sensor" }] } } },
      { name: "title", selector: { text: {} } },
      {
        name: "view",
        selector: { select: { mode: "dropdown", options: [{ value: "week", label: e.view_week }, { value: "day", label: e.view_day }] } },
      },
      { type: "grid", name: "", schema: [toggle("show_header"), toggle("show_items")] },
      { type: "grid", name: "", schema: [toggle("show_times"), toggle("show_rooms")] },
      toggle("show_teachers"),
    ];
  }

  _render() {
    if (!this._hass || !customElements.get("ha-form")) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => strings(this._hass).editor[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => this._onFormValue(ev.detail.value));
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = this._schema();
    this._form.data = { ...DEFAULTS, ...this._config };
  }

  _onFormValue(value) {
    const config = editorConfig(value, this._config.type);
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }
}

/** Form value → card config without defaults, so the YAML stays short. */
function editorConfig(value, type) {
  const config = {};
  if (type) config.type = type;
  Object.keys(value || {}).forEach((k) => {
    const v = value[k];
    if (v === "" || v === undefined || v === null) return;
    if (DEFAULTS[k] !== undefined && DEFAULTS[k] === v) return;
    config[k] = v;
  });
  return config;
}

if (!customElements.get("stundenplan-card")) customElements.define("stundenplan-card", StundenplanCard);
if (!customElements.get("stundenplan-card-editor")) customElements.define("stundenplan-card-editor", StundenplanCardEditor);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "stundenplan-card")) {
  window.customCards.push({
    type: "stundenplan-card",
    name: "Stundenplan Card",
    description: "A child's timetable from the Stundenplan integration: week or day, current lesson, colours",
    preview: true,
    documentationURL: "https://github.com/yannick80/ha-stundenplan",
  });
}

console.info(`%c stundenplan-card %c ${VERSION} `, "color:#fff;background:#555;font-weight:700", "color:#555;background:#eee");

// Test hook: only active when evaluated with a CommonJS-style `module` (node tests)
if (typeof module !== "undefined" && module && module.exports) {
  module.exports = {
    StundenplanCard,
    StundenplanCardEditor,
    cardHtml,
    editorConfig,
    esc,
    isoWeek,
    model,
    safeColor,
    strings,
    STRINGS,
    VERSION,
  };
}
})();
