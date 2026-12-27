// Card tests: `node --test tests/*.mjs` – no npm dependencies.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const SOURCE = readFileSync(
  new URL("../custom_components/stundenplan/frontend/stundenplan-card.js", import.meta.url),
  "utf8"
);

function load() {
  const defined = {};
  const sandbox = {
    module: { exports: {} },
    console: { info() {} },
    window: {},
    HTMLElement: class {
      attachShadow() {
        this.shadowRoot = { innerHTML: "", querySelector: () => null };
        return this.shadowRoot;
      }
      dispatchEvent() {}
    },
    customElements: { get: (n) => defined[n], define: (n, c) => (defined[n] = c) },
    CustomEvent: class {},
  };
  vm.runInNewContext(SOURCE, sandbox);
  return { lib: sandbox.module.exports, defined, window: sandbox.window };
}

const { lib, defined, window } = load();
const T = lib.STRINGS.de;

const lesson = (number, subject, extra = {}) => ({
  number, subject, room: "", teacher: "", start: null, end: null, color: "", state: "", ...extra,
});

function day(date, weekday, lessons, extra = {}) {
  return { date, weekday, label: weekday, school_day: true, lessons, items: [], count: lessons.length, ...extra };
}

const STATE = {
  entity_id: "sensor.mia_stundenplan",
  state: "Heute",
  attributes: {
    friendly_name: "Mia Stundenplan",
    date: "2026-12-07",
    week: "A",
    items: "Turnbeutel",
    summary: "Heute · 3 Std. bis 10:40",
    display: "",
    periods: [
      { start: "08:00", end: "08:45" },
      { start: "08:50", end: "09:35" },
      { start: "09:55", end: "10:40" },
    ],
    lessons: [
      lesson(1, "Deutsch", { start: "08:00", end: "08:45", state: "past" }),
      lesson(2, "Mathe", { room: "A1", color: "#1e88e5", start: "08:50", end: "09:35", state: "now" }),
      lesson(3, "Sport", { start: "09:55", end: "10:40" }),
    ],
    week_days: [
      day("2026-12-07", "Mo", [
        lesson(1, "Deutsch", { state: "past" }),
        lesson(2, "Mathe", { room: "A1", color: "#1e88e5", state: "now" }),
        lesson(3, "<b>Sport</b>"),
      ]),
      day("2026-12-08", "Di", [lesson(1, "Deutsch"), lesson(2, ""), lesson(3, "Musik")]),
      day("2026-12-09", "Mi", [], { school_day: false }),
      day("2026-12-10", "Do", [lesson(1, "Mathe")]),
      day("2026-12-11", "Fr", [lesson(1, "Kunst")]),
    ],
  },
};

test("registers card, editor and picker entry", () => {
  assert.ok(defined["stundenplan-card"]);
  assert.ok(defined["stundenplan-card-editor"]);
  assert.equal(window.customCards[0].type, "stundenplan-card");
});

test("model: title, week number, rows and shown day", () => {
  const m = lib.model(STATE, {});
  assert.equal(m.title, "Mia");
  assert.equal(m.weekNumber, 50);
  assert.equal(m.rows, 3);
  assert.equal(JSON.stringify(m.periods[1]), JSON.stringify({ start: "08:50", end: "09:35" }));
  assert.equal(m.days[0].shown, true);
  assert.equal(m.days[2].schoolDay, false);
  assert.equal(lib.model(STATE, { title: "Lena" }).title, "Lena");
});

test("week view marks the current lesson, colours and escapes", () => {
  const html = lib.cardHtml(STATE, {}, T);
  assert.match(html, /class="lesson colored now shown" style="--sp-subject:#1e88e5"/);
  assert.match(html, /class="lesson past shown"/);
  assert.match(html, /&lt;b&gt;Sport&lt;\/b&gt;/);
  assert.doesNotMatch(html, /<b>Sport/);
  assert.match(html, /rowspan="3"><span>frei<\/span>/);
  assert.match(html, /08:50<br>09:35/);
  assert.match(html, /KW 50 · A-Woche/);
  assert.match(html, /Mitbringen:<\/b> Turnbeutel/);
  assert.match(html, /<div class="meta">A1<\/div>/);
});

test("options hide times, rooms, header and items", () => {
  const html = lib.cardHtml(STATE, { show_times: false, show_rooms: false, show_header: false, show_items: false }, T);
  assert.doesNotMatch(html, /08:50<br>/);
  assert.doesNotMatch(html, /class="meta"/);
  assert.doesNotMatch(html, /class="head"/);
  assert.doesNotMatch(html, /Mitbringen/);
});

test("day view lists the shown day", () => {
  const html = lib.cardHtml(STATE, { view: "day" }, T);
  assert.match(html, /<span class="lbl">Heute<\/span><span class="dt">7\.12\.<\/span>/);
  assert.match(html, /class="row colored now"/);
  assert.match(html, /08:50–09:35/);
});

test("no timetable shows a hint", () => {
  const empty = { state: "Kein Stundenplan", attributes: { friendly_name: "Mia Stundenplan", week_days: [], display: "" } };
  assert.match(lib.cardHtml(empty, {}, T), /Noch kein Stundenplan/);
});

test("bad colours never reach the style attribute", () => {
  assert.equal(lib.safeColor("#abc"), "#abc");
  assert.equal(lib.safeColor("red;background:url(x)"), "");
});

test("setConfig validates entity and view", () => {
  const card = new defined["stundenplan-card"]();
  assert.throws(() => card.setConfig({ entity: "calendar.x" }), /sensor/);
  assert.throws(() => card.setConfig({ view: "month" }), /week or day/);
  card.setConfig({ entity: "sensor.mia_stundenplan" });
  card.hass = { language: "de", states: { "sensor.mia_stundenplan": STATE } };
  assert.match(card.shadowRoot.innerHTML, /Mathe/);
  card.hass = { language: "de", states: { "sensor.mia_stundenplan": { state: "1", attributes: {} } } };
  assert.match(card.shadowRoot.innerHTML, /kein Stundenplan-Sensor/);
});

test("stub config picks a timetable sensor", () => {
  const hass = { states: { "sensor.x": { attributes: {} }, "sensor.mia_stundenplan": STATE } };
  assert.equal(defined["stundenplan-card"].getStubConfig(hass).entity, "sensor.mia_stundenplan");
});

test("editor drops defaults", () => {
  const config = lib.editorConfig(
    { entity: "sensor.mia_stundenplan", view: "week", show_rooms: true, show_teachers: true, title: "" },
    "custom:stundenplan-card"
  );
  assert.equal(JSON.stringify(config), JSON.stringify({ type: "custom:stundenplan-card", entity: "sensor.mia_stundenplan", show_teachers: true }));
});
