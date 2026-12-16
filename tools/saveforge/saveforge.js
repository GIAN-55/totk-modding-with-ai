#!/usr/bin/env node
/**
 * saveforge.js — headless TOTK progress.sav editor.
 *
 * Wraps the vendored Marc Robledo savegame-editor (MIT, see
 * vendor/PROVENANCE.md) so fixture saves can be built per mod project
 * without the GUI and without touching the user's real save.
 *
 * Usage:
 *   node tools/saveforge/saveforge.js inspect <progress.sav>
 *   node tools/saveforge/saveforge.js build <base.sav> <profile.json> -o <out.sav>
 *
 * profile.json example:
 *   {
 *     "position": {"x": 1978.9, "y": 2088.8, "z": 1894.5},
 *     "stats": {"rupees": 500, "max_hearts": 20, "max_stamina": 3},
 *     "items": {"weapons": [{"id": "Weapon_Sword_044", "qty": 1}]},
 *     "flags": {"PlayerStatus.SavePos": [1978.9, 1894.5, 2118.8]}
 *   }
 */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const VENDOR = path.join(__dirname, "vendor");

// ---------- minimal browser stubs ----------
function makeEl() {
  const el = {
    style: {}, children: [], dataset: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    appendChild(c) { this.children.push(c); return c; },
    removeChild() {}, insertBefore() {},
    addEventListener() {}, removeEventListener() {}, attachEvent() {},
    setAttribute() {}, getAttribute: () => null, removeAttribute() {},
    querySelector: () => makeEl(), querySelectorAll: () => [],
    getElementsByTagName: () => [],
    focus() {}, blur() {}, click() {}, scrollIntoView() {}, scrollTo() {},
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 0, height: 0 }),
    offsetWidth: 0, offsetHeight: 0,
    innerHTML: "", textContent: "", value: "", checked: false,
    className: "", id: "",
  };
  return el;
}
const anyFn = new Proxy(function () {}, {
  get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : anyFn),
  apply: () => anyFn,
  set: () => true,
});

const sandbox = {
  console, setTimeout, clearTimeout, setInterval, clearInterval,
  Uint8Array, Uint16Array, Uint32Array, Int8Array, Int16Array, Int32Array,
  Float32Array, Float64Array, ArrayBuffer, DataView, Promise, JSON, Math,
  Date, RegExp, Error, TypeError, Object, Array, String, Number, Boolean,
  parseInt, parseFloat, isNaN, isFinite, encodeURIComponent, decodeURIComponent,
  escape, unescape, btoa: (s) => Buffer.from(s, "binary").toString("base64"),
  atob: (s) => Buffer.from(s, "base64").toString("binary"),
  navigator: { userAgent: "saveforge-node", language: "en", languages: ["en"] },
  location: { protocol: "file:", href: "file:///saveforge", hash: "", search: "" },
  history: { pushState() {}, replaceState() {}, go() {}, back() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  Blob: class { constructor(parts, opts) { this._parts = parts; this.type = (opts && opts.type) || ""; } },
  FileReader: class { readAsArrayBuffer() { throw new Error("saveforge: FileReader not supported, use loadSav()"); } },
  saveAs: () => {},
  Image: class {},
  document: {
    getElementById: () => makeEl(),
    createElement: () => makeEl(),
    createElementNS: () => makeEl(),
    createTextNode: (t) => ({ textContent: t }),
    querySelector: () => makeEl(), querySelectorAll: () => [],
    getElementsByTagName: () => [], getElementsByClassName: () => [],
    body: makeEl(), documentElement: makeEl(), head: makeEl(),
    addEventListener() {}, removeEventListener() {},
    cookie: "", hidden: false, visibilityState: "visible",
  },
  $: () => anyFn,
  jQuery: () => anyFn,
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
sandbox.self = sandbox;
sandbox.addEventListener = () => {};
sandbox.removeEventListener = () => {};
sandbox.URL = { createObjectURL: () => "blob:saveforge", revokeObjectURL() {} };
sandbox.webkitURL = sandbox.URL;
sandbox.fflate = new Proxy({}, { get: () => { throw new Error("saveforge: fflate not vendored (not needed for progress.sav)"); } });

vm.createContext(sandbox);
function load(f) {
  vm.runInContext(fs.readFileSync(path.join(VENDOR, f), "utf8"), sandbox, { filename: f });
}
load("lib/murmurhash3js.min.js");
load("lib/cash.min.js");
load("savegame-editor.js");
load("zelda-totk/zelda-totk.js");
load("zelda-totk/zelda-totk.locale.js");
load("zelda-totk/zelda-totk.variables.js");
// index.html script order (dependencies matter: Item before Equipment etc.)
const ORDER = [
  "zelda-totk.class.pouch.js",
  "zelda-totk.class.item.js",
  "zelda-totk.class.equipment.js",
  "zelda-totk.class.armor.js",
  "zelda-totk.class.horse.js",
  "zelda-totk.class.autobuilder.js",
  "zelda-totk.completism.js",
  "zelda-totk.coordinates.js",
  "zelda-totk.exp-calculator.js",
  "zelda-totk.master.js",
];
for (const f of ORDER) load(`zelda-totk/${f}`);

const g = sandbox;
if (!g.SavegameEditor || !g.MarcFile) {
  console.error("saveforge: editor globals missing after load");
  process.exit(2);
}

function loadSav(file) {
  const buf = fs.readFileSync(file);
  const mf = new g.MarcFile(buf.length);
  mf._u8array = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
  mf._dataView = new DataView(mf._u8array.buffer, mf._u8array.byteOffset, mf._u8array.byteLength);
  mf.fileName = "progress.sav";
  mf.littleEndian = true;
  g.tempFile = mf;
  const ok = g.SavegameEditor.checkValidSavegame();
  if (!ok) throw new Error(`saveforge: ${file} is not a valid progress.sav`);
  // SavegameEditor.load() is UI-bound; replicate only its data portion:
  // pouches + map pins (offsets were resolved by checkValidSavegame).
  const SE = g.SavegameEditor;
  SE.pouches = {
    weapons: new g.Pouch("weapons"), bows: new g.Pouch("bows"),
    shields: new g.Pouch("shields"), armors: new g.Pouch("armors"),
    arrows: new g.Pouch("arrows"), materials: new g.Pouch("materials"),
    food: new g.Pouch("food"), devices: new g.Pouch("devices"),
    key: new g.Pouch("key"), horses: new g.Pouch("horses"),
  };
  SE.mapPins = g.MapPin.readAll();
  return mf;
}

function saveSav(mf, out) {
  fs.writeFileSync(out, Buffer.from(mf._u8array.buffer, mf._u8array.byteOffset, mf._u8array.byteLength));
}

// ---------- profile application ----------
function applyProfile(profile) {
  const SE = g.SavegameEditor;
  const set = (k, v) => { if (g.document.getElementById(k)) g.document.getElementById(k).value = v; };

  if (profile.position) {
    // UI coords: pos-x=x, pos-y=-z, pos-z=y-105 ; SavePos vector = {x, z:-posY, y:posZ+105}
    const p = profile.position;
    SE.writeVector3F("PlayerStatus.SavePos", null, { x: p.x, y: p.y, z: p.z });
  }
  if (profile.stats) {
    const s = profile.stats;
    if (s.rupees != null) SE.writeU32("PlayerStatus.CurrentRupee", null, s.rupees);
    if (s.max_hearts != null) SE.writeU32("PlayerStatus.MaxLife", null, s.max_hearts);
    if (s.max_stamina != null) SE.writeU32("PlayerStatus.MaxStamina", null, s.max_stamina);
    if (s.max_energy != null) SE.writeF32("PlayerStatus.MaxEnergy", null, s.max_energy);
    if (s.pony_points != null) SE.writeU32("HorseInnMemberPoint", null, s.pony_points);
  }
  if (profile.flags) {
    for (const [name, val] of Object.entries(profile.flags)) {
      const v = new g.Variable(name);
      if (Array.isArray(val)) v.value = val; else v.value = val;
      v.save ? v.save() : null;
    }
  }
  if (profile.items) {
    for (const [cat, list] of Object.entries(profile.items)) {
      const pouch = SE.pouches[cat];
      if (!pouch) { console.error(`saveforge: unknown pouch '${cat}'`); continue; }
      for (const it of list) {
        const item = typeof it === "string" ? { id: it, quantity: 1 } : it;
        const added = SE.addItem(cat, item.id, item.quantity || 1);
        if (added === false) console.error(`saveforge: could not add ${item.id} to ${cat}`);
      }
    }
  }
}

// ---------- CLI ----------
function main() {
  const [cmd, a1, a2] = process.argv.slice(2);
  const outIdx = process.argv.indexOf("-o");
  const out = outIdx >= 0 ? process.argv[outIdx + 1] : null;

  if (cmd === "inspect") {
    const mf = loadSav(a1);
    const SE = g.SavegameEditor;
    const pos = SE.readVector3F("PlayerStatus.SavePos");
    console.log(JSON.stringify({
      file: a1, fileSize: mf.fileSize,
      rupees: SE.readU32("PlayerStatus.CurrentRupee"),
      max_hearts: SE.readU32("PlayerStatus.MaxLife"),
      max_stamina: SE.readU32("PlayerStatus.MaxStamina"),
      position: pos,
      pouches: Object.fromEntries(Object.entries(SE.pouches || {}).map(([k, p]) => [k, (p.items || []).length])),
      map_pins: (SE.mapPins || []).length,
    }, null, 2));
    return;
  }
  if (cmd === "build") {
    const profile = JSON.parse(fs.readFileSync(a2, "utf8"));
    const mf = loadSav(a1);
    applyProfile(profile);
    const dest = out || a1 + ".out.sav";
    saveSav(mf, dest);
    console.log(`saveforge: wrote ${dest}`);
    return;
  }
  console.error("usage: saveforge.js inspect <progress.sav> | build <base.sav> <profile.json> [-o out.sav]");
  process.exit(2);
}

main();
