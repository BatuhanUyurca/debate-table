import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const APP_PATH = path.join(ROOT, "masa", "web", "app.js");
const APP_SRC = fs.readFileSync(APP_PATH, "utf8");

class SahteEleman {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.className = "";
    this.children = [];
    this.attrs = new Map();
    this.listeners = new Map();
    this.hidden = false;
    this.dataset = {};
    this._text = "";
  }
  get textContent() {
    if (this.children.length) {
      return this.children.map((c) => (typeof c === "string" ? c : c.textContent)).join("");
    }
    return this._text;
  }
  set textContent(v) {
    this._text = String(v);
    this.children = [];
  }
  set innerHTML(_) { throw new Error("SECURITY: innerHTML yasak"); }
  set outerHTML(_) { throw new Error("SECURITY: outerHTML yasak"); }
  insertAdjacentHTML() { throw new Error("SECURITY: insertAdjacentHTML yasak"); }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = [...items]; }
  setAttribute(k, v) { this.attrs.set(k, String(v)); }
  getAttribute(k) { return this.attrs.get(k) ?? null; }
  addEventListener(type, fn) {
    const arr = this.listeners.get(type) || [];
    arr.push(fn);
    this.listeners.set(type, arr);
  }
  click() {
    for (const fn of this.listeners.get("click") || []) fn({});
  }
}

function yukleApp(ek = {}) {
  const mod = { exports: {} };
  const ctx = {
    module: mod,
    exports: mod.exports,
    Date,
    JSON,
    Math,
    Array,
    Object,
    String,
    Number,
    Boolean,
    Error,
    RegExp,
    console,
    setTimeout,
    ...ek,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  return mod.exports;
}

const app = yukleApp();

function ornekTartisma(ek = {}) {
  return {
    id: 7,
    topic: "Should we adopt SQLite WAL?",
    status: "closed",
    paused: 0,
    max_rounds: 4,
    agents: {
      claude: { action: null, round: 3, can_finalize: false, heartbeat_at: "2026-12-08T10:00:00Z" },
      gemini: { action: null, round: 3, can_finalize: false, heartbeat_at: "2026-12-08T10:00:05Z" },
    },
    pending: { claude: [], gemini: [] },
    messages: [],
    ...ek,
  };
}

test("METIN EN/TR anahtar esitligi ve bos olmayan degerler", () => {
  const trKeys = Object.keys(app.METIN.tr).sort();
  const enKeys = Object.keys(app.METIN.en).sort();
  assert.deepEqual(trKeys, enKeys);
  for (const k of trKeys) {
    assert.equal(typeof app.METIN.tr[k], "string");
    assert.ok(app.METIN.tr[k].length > 0, `tr.${k} boş`);
    assert.equal(typeof app.METIN.en[k], "string");
    assert.ok(app.METIN.en[k].length > 0, `en.${k} boş`);
  }
});

test("kararMarkdown body.note okur, m.id > final.id sinirlar ve dosya adini yerellestirir", () => {
  const d = ornekTartisma({
    status: "closed",
    messages: [
      { id: 1, from: "claude", kind: "final", body: { content: "Old draft" } },
      { id: 2, from: "gemini", kind: "final_response", body: { approve: false, note: "Old rejection" } },
      { id: 3, from: "claude", kind: "argument", body: { content: "Revised", stance: "kismen" } },
      { id: 4, from: "claude", kind: "final", body: { content: "Final consensus" } },
      { id: 5, from: "gemini", kind: "final_response", body: { approve: true, note: "Looks solid" } },
    ],
  });
  const mdEn = app.kararMarkdown(d, "en");
  assert.equal(mdEn, "# Should we adopt SQLite WAL?\n\n_agreed — gemini: Looks solid_\n\nFinal consensus\n");
  assert.equal(app.kararDosyaAdi(7, "en"), "debate-7-decision.md");
  assert.equal(app.kararDosyaAdi(7, "tr"), "debate-7-karar.md");

  // Yeni final henuz yanitlanmamisken eski reddi eslestirmemeli
  const beklemede = ornekTartisma({
    status: "final_proposed",
    messages: d.messages.slice(0, 4),
  });
  assert.equal(app.finalYaniti(beklemede.messages, beklemede.messages[3]), null);
  const mdBekle = app.kararMarkdown(beklemede, "en");
  assert.equal(mdBekle, "# Should we adopt SQLite WAL?\n\n_final proposed_\n\nFinal consensus\n");
  assert.doesNotMatch(mdBekle, /Old rejection/);
});

test("veriImzasi ham heartbeat_at degisince sabit kalir, gorunur durum degisince degisir", () => {
  const simdi = Date.parse("2026-12-08T10:00:20Z");
  const d1 = ornekTartisma();
  const d2 = ornekTartisma({
    agents: {
      claude: { ...d1.agents.claude, heartbeat_at: "2026-12-08T10:00:15Z" },
      gemini: { ...d1.agents.gemini, heartbeat_at: "2026-12-08T10:00:18Z" },
    },
  });
  assert.equal(app.veriImzasi(d1, simdi), app.veriImzasi(d2, simdi));

  // 45 sn gecince baglanti durumu false'a duser -> imza degismeli
  const sonra = Date.parse("2026-12-08T10:01:30Z");
  assert.notEqual(app.veriImzasi(d1, simdi), app.veriImzasi(d1, sonra));

  // Gorunur alan (action) degisince imza degismeli
  const d3 = ornekTartisma({
    agents: {
      ...d1.agents,
      claude: { ...d1.agents.claude, action: "post_argument" },
    },
  });
  assert.notEqual(app.veriImzasi(d1, simdi), app.veriImzasi(d3, simdi));

  // listeImzasi yalnizca id/topic/status degisince degisir
  const l1 = [{ id: 1, topic: "A", status: "blind", paused: 0 }];
  const l2 = [{ id: 1, topic: "A", status: "blind", paused: 1 }];
  const l3 = [{ id: 1, topic: "A", status: "debating", paused: 0 }];
  assert.equal(app.listeImzasi(l1), app.listeImzasi(l2));
  assert.notEqual(app.listeImzasi(l1), app.listeImzasi(l3));
});

test("aktifFinal reddedilmis eski finali #sonuc icine cekmez", () => {
  const oneriler = [
    { id: 1, from: "claude", kind: "proposal", body: {} },
    { id: 2, from: "gemini", kind: "proposal", body: {} },
    { id: 3, from: "claude", kind: "argument", body: { content: "a1", stance: "kismen" } },
    { id: 4, from: "gemini", kind: "argument", body: { content: "a2", stance: "kismen" } },
    { id: 5, from: "claude", kind: "final", body: { content: "Early final" } },
    { id: 6, from: "gemini", kind: "final_response", body: { approve: false, note: "Not yet" } },
  ];

  // debating durumunda eski final gizli
  assert.equal(app.aktifFinal(ornekTartisma({ status: "debating", max_rounds: 4, messages: oneriler })), null);

  // Erken reddedilmis finalden sonra yeni arguman + elle kapatma -> null
  const devamVeKapat = [
    ...oneriler,
    { id: 7, from: "gemini", kind: "argument", body: { content: "a3", stance: "karsiyim" } },
  ];
  assert.equal(app.aktifFinal(ornekTartisma({ status: "unresolved", max_rounds: 4, messages: devamVeKapat })), null);
  assert.equal(app.kararMarkdown(ornekTartisma({ status: "unresolved", max_rounds: 4, messages: devamVeKapat }), "en"), null);

  // Erken reddedilmis finalden hemen sonra (yeni arguman olmadan) elle kapatma -> null
  assert.equal(app.aktifFinal(ornekTartisma({ status: "unresolved", max_rounds: 4, messages: oneriler })), null);

  // Son turda (round > max_rounds) reddedilen final -> gecerli unresolved sonucu
  const sonTurRed = ornekTartisma({ status: "unresolved", max_rounds: 2, messages: oneriler });
  assert.equal(app.aktifFinal(sonTurRed)?.id, 5);
  assert.match(app.kararMarkdown(sonTurRed, "en"), /_no agreement — gemini: Not yet_/);

  // final_proposed -> aktif final doner
  assert.equal(app.aktifFinal(ornekTartisma({ status: "final_proposed", messages: oneriler.slice(0, 5) }))?.id, 5);

  // final_proposed iken elle kapatilirsa (red yok) -> final gosterilir
  assert.equal(app.aktifFinal(ornekTartisma({ status: "unresolved", messages: oneriler.slice(0, 5) }))?.id, 5);

  // closed -> onayli final doner
  const onayli = [
    ...oneriler.slice(0, 5),
    { id: 6, from: "gemini", kind: "final_response", body: { approve: true, note: "Agreed" } },
  ];
  assert.equal(app.aktifFinal(ornekTartisma({ status: "closed", messages: onayli }))?.id, 5);
});

test("XSS guvenligi: innerHTML kullanilmaz ve kaynaklar textContent ile acilir", () => {
  const yorumsuz = APP_SRC.replace(/\/\/.*$/gm, "").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(yorumsuz, /\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/);

  // Sahte DOM ile metinCiz, kaynakBileseni ve mesajCiz sinanir (innerHTML cagrilirsa hata firlatir)
  const domApp = yukleApp({
    // document tanimsiz kalsin ki ust-duzey DOM baslatma calismasin; yardimcilar icin el'i test edecegiz
  });
  assert.ok(domApp.metinCiz);

  // Yardimcilari sahte document ile ayri baglamda calistir: yalnizca createElement gerekli
  const domMod = { exports: {} };
  const fakeDoc = { createElement: (tag) => new SahteEleman(tag) };
  // Ust duzey browser init'i tetiklemeden test etmek icin sadece fonksiyonlari calistiriyoruz:
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console, setTimeout,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;

  const payload = '<img src=x onerror="alert(1)"> **bold** `<script>x</script>`';
  const govde = domMod.exports.metinCiz(payload);
  assert.equal(govde.tagName, "DIV");
  assert.match(govde.textContent, /<img src=x onerror="alert\(1\)">/);
  assert.match(govde.textContent, /<script>x<\/script>/);

  // Kaynaklar: acilir dugme + aria-expanded + textContent
  const bosKaynak = domMod.exports.kaynakBileseni({ sources: [] });
  assert.equal(bosKaynak.rozet.tagName, "SPAN");
  assert.equal(bosKaynak.liste, null);

  const kaynak = domMod.exports.kaynakBileseni({
    sources: [
      { ref: "masa/ui.py:42", note: "<script>bad()</script>" },
      { ref: "https://example.com", note: "" },
    ],
  });
  assert.equal(kaynak.rozet.tagName, "BUTTON");
  assert.equal(kaynak.rozet.type, "button");
  assert.equal(kaynak.rozet.getAttribute("aria-expanded"), "false");
  assert.match(kaynak.rozet.textContent, /\(2\)$/);
  assert.equal(kaynak.liste.hidden, true);
  assert.equal(kaynak.liste.children.length, 2);
  assert.equal(kaynak.liste.children[0].children[0].textContent, "masa/ui.py:42");
  assert.equal(kaynak.liste.children[0].children[1].textContent, " — <script>bad()</script>");
  assert.equal(kaynak.liste.children[1].children.length, 1);

  kaynak.rozet.click();
  assert.equal(kaynak.liste.hidden, false);
  assert.equal(kaynak.rozet.getAttribute("aria-expanded"), "true");
  kaynak.rozet.click();
  assert.equal(kaynak.liste.hidden, true);
  assert.equal(kaynak.rozet.getAttribute("aria-expanded"), "false");

  // mesajCiz: id, reply_to baglantisi, kaynaklar ve XSS guvenligi
  const li = domMod.exports.mesajCiz({
    id: 9,
    from: "claude",
    kind: "argument",
    reply_to: 1,
    body: {
      content: "Arg <svg onload=alert(1)>",
      stance: "kismen",
      agrees: ["<b>a</b>"],
      disagrees: ["<i>b</i>"],
      sources: [{ ref: "masa/db.py:10", note: "note" }],
    },
  }, true);
  assert.equal(li.id, "m9");
  assert.match(li.textContent, /<svg onload=alert\(1\)>/);
  assert.match(li.textContent, /↩ #1/);
  assert.match(li.textContent, /masa\/db\.py:10/);
});
