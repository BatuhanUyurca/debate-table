import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const APP_PATH = path.join(ROOT, "masa", "web", "app.js");
const APP_SRC = fs.readFileSync(APP_PATH, "utf8");
const BRIDGE_PATH = path.join(ROOT, "masa", "web", "mcp_bridge.js");
const BRIDGE_SRC = fs.readFileSync(BRIDGE_PATH, "utf8");
const INDEX_PATH = path.join(ROOT, "masa", "web", "index.html");
const INDEX_SRC = fs.readFileSync(INDEX_PATH, "utf8");

class SahteEleman {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.className = "";
    this.children = [];
    this.attrs = new Map();
    this.listeners = new Map();
    this.hidden = false;
    this.dataset = {};
    this.style = {};
    this.value = "";
    this.removed = false;
    this.selected = false;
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
  select() { this.selected = true; }
  remove() { this.removed = true; }
  addEventListener(type, fn) {
    const arr = this.listeners.get(type) || [];
    arr.push(fn);
    this.listeners.set(type, arr);
  }
  async click() {
    for (const fn of this.listeners.get("click") || []) await fn({});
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
    clearTimeout,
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

  // listeImzasi id/topic/status/paused degisince degisir
  const l1 = [{ id: 1, topic: "A", status: "blind", paused: 0 }];
  const l2 = [{ id: 1, topic: "A", status: "blind", paused: 1 }];
  const l3 = [{ id: 1, topic: "A", status: "debating", paused: 0 }];
  const l4 = [{ id: 1, topic: "A", status: "blind", paused: false }];
  assert.notEqual(app.listeImzasi(l1), app.listeImzasi(l2));
  assert.notEqual(app.listeImzasi(l1), app.listeImzasi(l3));
  assert.equal(app.listeImzasi(l1), app.listeImzasi(l4));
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

test("metinCiz guvenli Markdown: kod bloklari ve numarali listeler", () => {
  const domMod = { exports: {} };
  const fakeDoc = { createElement: (tag) => new SahteEleman(tag) };
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console, setTimeout, clearTimeout,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;

  const md = [
    "1. First **step** with `code`",
    "2. Second step",
    "- Bullet item",
    "```js",
    "const x = '<script>alert(1)</script>';",
    "**not bold**",
    "```",
    "After block",
  ].join("\n");

  const govde = domMod.exports.metinCiz(md);
  assert.equal(govde.children.length, 4);

  // Ordered list
  const ol = govde.children[0];
  assert.equal(ol.tagName, "OL");
  assert.equal(ol.children.length, 2);
  assert.equal(ol.children[0].tagName, "LI");
  assert.equal(ol.children[0].children[1].tagName, "STRONG");
  assert.equal(ol.children[0].children[1].textContent, "step");
  assert.equal(ol.children[0].children[3].tagName, "CODE");
  assert.equal(ol.children[0].children[3].textContent, "code");

  // Unordered list immediately after ordered list
  const ul = govde.children[1];
  assert.equal(ul.tagName, "UL");
  assert.equal(ul.children.length, 1);

  // Fenced code block: <pre><code> with literal textContent (no markdown parsing, no HTML)
  const pre = govde.children[2];
  assert.equal(pre.tagName, "PRE");
  assert.equal(pre.children.length, 1);
  assert.equal(pre.children[0].tagName, "CODE");
  assert.equal(pre.children[0].textContent, "const x = '<script>alert(1)</script>';\n**not bold**");

  // Trailing paragraph
  assert.equal(govde.children[3].tagName, "P");
  assert.equal(govde.children[3].textContent, "After block");

  // Unclosed fence still renders safely
  const acik = domMod.exports.metinCiz("```\nline1\nline2");
  assert.equal(acik.children[0].tagName, "PRE");
  assert.equal(acik.children[0].children[0].textContent, "line1\nline2");
});

test("sayfaBasligi duraklatma ve bitis durumlarini yansitir", () => {
  assert.equal(app.sayfaBasligi(null, "tr"), "Tartışma Masası");
  assert.equal(app.sayfaBasligi(null, "en"), "Debate Table");
  assert.equal(app.sayfaBasligi({ status: "debating", paused: 0 }, "tr"), "Tartışma Masası");
  assert.equal(app.sayfaBasligi({ status: "debating", paused: 1 }, "tr"), "[Duraklatıldı] Tartışma Masası");
  assert.equal(app.sayfaBasligi({ status: "debating", paused: 1 }, "en"), "[Paused] Debate Table");
  assert.equal(app.sayfaBasligi({ status: "closed", paused: 0 }, "tr"), "[Bitti] Tartışma Masası");
  assert.equal(app.sayfaBasligi({ status: "unresolved", paused: 1 }, "en"), "[Done] Debate Table");
});

test("varsayilanDil localStorage ve navigator.language onceligini uygular", () => {
  const depo = (deger) => ({ getItem: () => deger });
  assert.equal(app.varsayilanDil(depo("tr"), "en-US"), "tr");
  assert.equal(app.varsayilanDil(depo("en"), "tr-TR"), "en");
  assert.equal(app.varsayilanDil(depo(null), "tr-TR"), "tr");
  assert.equal(app.varsayilanDil(depo(null), "tr"), "tr");
  assert.equal(app.varsayilanDil(depo(null), "en-US"), "en");
  assert.equal(app.varsayilanDil(depo(null), "de-DE"), "en");
  assert.equal(app.varsayilanDil(depo(null), ""), "en");
  assert.equal(app.varsayilanDil({ getItem() { throw new Error("blocked"); } }, "tr-TR"), "tr");
});

test("seciciEtiketi durum ve duraklatma etiketini gosterir", () => {
  assert.equal(
    app.seciciEtiketi({ id: 3, topic: "Konu", status: "debating", paused: 1 }, "tr"),
    "#3 — Konu (tartışma, duraklatıldı)",
  );
  assert.equal(
    app.seciciEtiketi({ id: 3, topic: "Topic", status: "debating", paused: 1 }, "en"),
    "#3 — Topic (debating, paused)",
  );
  assert.equal(
    app.seciciEtiketi({ id: 4, topic: "Done", status: "closed", paused: 0 }, "en"),
    "#4 — Done (agreed)",
  );
});

test("zamanBicimle ve mesajCiz zaman damgasi ile kopyalama dugmesi", async () => {
  assert.equal(app.zamanBicimle("", "en"), "");
  assert.equal(app.zamanBicimle(null, "tr"), "");
  assert.equal(app.zamanBicimle("not-a-date", "en"), "");
  const bicimli = app.zamanBicimle("2026-12-08T10:05:00Z", "en");
  assert.ok(bicimli.length > 0);

  assert.equal(app.katilKomutu(12), "join debate 12");
  const d = ornekTartisma({
    status: "closed",
    messages: [
      { id: 1, from: "claude", kind: "final", body: { content: "Agreed summary" }, created_at: "2026-12-08T10:05:00Z" },
    ],
  });
  assert.equal(app.finalKopyaMetni(d), "Agreed summary");

  // panoyaKopyala: navigator.clipboard yolu + yedek textarea yolu + kopyalaDugmesi geri bildirimi
  let kopyalanan = "";
  const domMod = { exports: {} };
  const body = new SahteEleman("body");
  const fakeDoc = {
    body,
    createElement: (tag) => new SahteEleman(tag),
    execCommand: (cmd) => {
      if (cmd !== "copy") return false;
      kopyalanan = body.children.at(-1)?.value ?? "";
      return true;
    },
  };
  let zamanlayiciCb = null;
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console,
    setTimeout: (fn) => { zamanlayiciCb = fn; return 1; },
    clearTimeout: () => {},
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;

  // Fallback path (navigator undefined)
  const okYedek = await domMod.exports.panoyaKopyala("join debate 7");
  assert.equal(okYedek, true);
  assert.equal(kopyalanan, "join debate 7");
  assert.equal(body.children.at(-1).removed, true);

  // Clipboard API path + kopyalaDugmesi + mesajCiz (<time> & copy button)
  let panoYazilan = "";
  ctx.navigator = { clipboard: { writeText: async (s) => { panoYazilan = s; } } };
  const li = domMod.exports.mesajCiz(d.messages[0], false, { kopyalaMetni: app.finalKopyaMetni(d) });
  const ust = li.children[0];
  const zamanEl = ust.children.find((c) => c.tagName === "TIME");
  assert.ok(zamanEl);
  assert.equal(zamanEl.getAttribute("datetime"), "2026-12-08T10:05:00Z");
  const kopyaBtn = ust.children.find((c) => c.tagName === "BUTTON" && c.className.includes("kopyala"));
  assert.ok(kopyaBtn);
  await kopyaBtn.click();
  assert.equal(panoYazilan, "Agreed summary");
  assert.match(kopyaBtn.className, /kopyalandi/);
  assert.ok(zamanlayiciCb);
  zamanlayiciCb();
  assert.doesNotMatch(kopyaBtn.className, /kopyalandi/);
});

test("yapili 3 parcali final cizimi, sentez tekillesmesi, XSS guvenligi ve eski fallback", () => {
  const domMod = { exports: {} };
  const fakeDoc = { createElement: (tag) => new SahteEleman(tag) };
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console, setTimeout, clearTimeout,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;
  const f = domMod.exports;

  // Legacy content-only final
  const eskiBody = { content: "Legacy summary text" };
  assert.equal(f.yapiliFinalVarMi(eskiBody), false);
  const eskiLi = f.mesajCiz({ id: 10, from: "claude", kind: "final", body: eskiBody }, false);
  assert.match(eskiLi.textContent, /Legacy summary text/);
  assert.equal(eskiLi.children.some((c) => c.className === "yapili-final"), false);

  // Structured final with auto-synthesized content (should NOT duplicate narrative)
  const sentezBody = {
    content: "## Agreed\n- Use WAL\n\n## Disagreements\n- Cache TTL\n\n## User Decisions\n- Pick deployment region",
    agreed: ["Use WAL"],
    disagreements: ["Cache TTL"],
    user_decisions: ["Pick deployment region"],
  };
  assert.equal(f.yapiliFinalVarMi(sentezBody), true);
  assert.equal(f.finalAnlatisiVarMi(sentezBody), false);
  const sentezDom = f.yapiliFinalCiz(sentezBody, "en");
  assert.equal(sentezDom.className, "yapili-final");
  assert.equal(sentezDom.children.length, 3);
  assert.equal(sentezDom.children[0].className, "final-bolum final-agreed");
  assert.equal(sentezDom.children[0].children[0].textContent, "Agreed");
  assert.equal(sentezDom.children[1].className, "final-bolum final-disagreements");
  assert.equal(sentezDom.children[1].children[0].textContent, "Disagreements");
  assert.equal(sentezDom.children[2].className, "final-bolum final-user-decisions");
  assert.equal(sentezDom.children[2].children[0].textContent, "Decisions left to you");

  // Structured final with distinct narrative content + XSS payload
  const anlatiBody = {
    content: "Executive overview <img src=x onerror=alert(1)>",
    agreed: ["Ship **v2** safely"],
    disagreements: [],
    user_decisions: ["<script>bad()</script>"],
  };
  assert.equal(f.finalAnlatisiVarMi(anlatiBody), true);
  const anlatiDom = f.yapiliFinalCiz(anlatiBody, "tr");
  assert.equal(anlatiDom.children.length, 3); // narrative + agreed + user_decisions
  assert.equal(anlatiDom.children[0].className, "govde");
  assert.match(anlatiDom.textContent, /<img src=x onerror=alert\(1\)>/);
  assert.match(anlatiDom.textContent, /<script>bad\(\)<\/script>/);
  assert.equal(anlatiDom.children[1].children[0].textContent, "Uzlaşılanlar");
  assert.equal(anlatiDom.children[2].children[0].textContent, "Sana bırakılan kararlar");

  // finalKopyaMetni & kararMarkdown with structured final + moderator decision note
  const d = ornekTartisma({
    status: "closed",
    decision_note: "Adopted WAL with 5m cache TTL.",
    messages: [
      { id: 1, from: "claude", kind: "final", body: sentezBody },
      { id: 2, from: "gemini", kind: "final_response", body: { approve: true, note: "Confirmed" } },
    ],
  });
  const kopyaTr = f.finalKopyaMetni(d, "tr");
  assert.match(kopyaTr, /## Uzlaşılanlar\n- Use WAL/);
  assert.match(kopyaTr, /## Ayrışmalar\n- Cache TTL/);
  assert.match(kopyaTr, /## Sana bırakılan kararlar\n- Pick deployment region/);
  const kararEn = f.kararMarkdown(d, "en");
  assert.match(kararEn, /## Agreed\n- Use WAL/);
  assert.match(kararEn, /## Final Decision\n\nAdopted WAL with 5m cache TTL\./);
});

test("adrMarkdown tum bolumleri ve eski final fallback'ini uretir", () => {
  const d = ornekTartisma({
    id: 12,
    topic: "Adopt SQLite WAL mode",
    status: "closed",
    template: "architecture",
    created_at: "2026-12-08T09:00:00Z",
    context: "Concurrent reads stall during writes.",
    context_files: ["masa/db.py", "masa/ui.py"],
    decision_note: "Proceed with WAL and busy_timeout=5000.",
    decision_at: "2026-12-09T12:00:00Z",
    messages: [
      { id: 1, from: "user", kind: "constraint", body: { text: "Stdlib SQLite only" } },
      {
        id: 2, from: "claude", kind: "proposal",
        body: { proposal: "Enable WAL", assumptions: "Local disk", risks: "WAL growth", falsification: "Network FS" },
      },
      {
        id: 3, from: "gemini", kind: "proposal",
        body: { proposal: "Enable WAL + checkpoint", assumptions: "Single host", risks: "None", falsification: "NFS" },
      },
      {
        id: 4, from: "claude", kind: "final",
        body: {
          content: "## Agreed\n- Enable WAL",
          agreed: ["Enable WAL"],
          disagreements: ["Checkpoint cadence"],
          user_decisions: ["Confirm backup strategy"],
        },
      },
    ],
  });
  assert.equal(app.adrDosyaAdi(12), "debate-12-adr.md");
  const adr = app.adrMarkdown(d, "en");
  assert.match(adr, /^# ADR: Adopt SQLite WAL mode/);
  assert.match(adr, /\*\*Status:\*\* agreed/);
  assert.match(adr, /\*\*Date:\*\* 2026-12-09/);
  assert.match(adr, /\*\*Template:\*\* Architectural Decision/);
  assert.match(adr, /## Context\n\nConcurrent reads stall during writes\./);
  assert.match(adr, /### Referenced files\n- `masa\/db\.py`\n- `masa\/ui\.py`/);
  assert.match(adr, /## Constraints\n\n- Stdlib SQLite only/);
  assert.match(adr, /## Options Considered \(Blind Proposals\)/);
  assert.match(adr, /### claude/);
  assert.match(adr, /## Agreed\n\n- Enable WAL/);
  assert.match(adr, /## Disagreements\n\n- Checkpoint cadence/);
  assert.match(adr, /## Decisions left to you\n\n- Confirm backup strategy/);
  assert.match(adr, /## Final Decision\n\nProceed with WAL and busy_timeout=5000\./);

  // Legacy content-only final in ADR
  const eskiAdr = app.adrMarkdown(ornekTartisma({
    status: "closed",
    messages: [{ id: 1, from: "claude", kind: "final", body: { content: "Simple consensus" } }],
  }), "tr");
  assert.match(eskiAdr, /## Final özeti\n\nSimple consensus/);
});

test("tutumGecmisi ve tutumSeritCiz ajan tutum gidisatini cikarir", () => {
  const domMod = { exports: {} };
  const fakeDoc = { createElement: (tag) => new SahteEleman(tag) };
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console, setTimeout, clearTimeout,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;

  const mesajlar = [
    { id: 1, from: "claude", kind: "proposal", body: {} },
    { id: 2, from: "claude", kind: "argument", body: { content: "a1", stance: "karsiyim" } },
    { id: 3, from: "gemini", kind: "argument", body: { content: "a2", stance: "kismen" } },
    { id: 4, from: "claude", kind: "argument", body: { content: "a3", stance: "kismen" } },
    { id: 5, from: "claude", kind: "argument", body: { content: "a4", stance: "katiliyorum" } },
    { id: 6, from: "user", kind: "question", body: { text: "Why?" } },
  ];

  const gecmis = JSON.parse(JSON.stringify(domMod.exports.tutumGecmisi(mesajlar)));
  assert.deepEqual(gecmis.claude, [
    { id: 2, stance: "karsiyim" },
    { id: 4, stance: "kismen" },
    { id: 5, stance: "katiliyorum" },
  ]);
  assert.deepEqual(gecmis.gemini, [{ id: 3, stance: "kismen" }]);

  const satirlar = domMod.exports.tutumSeritCiz(mesajlar, "en");
  assert.equal(satirlar.length, 2);
  assert.match(satirlar[0].textContent, /claude.*disagrees→partly→agrees/);
  assert.equal(domMod.exports.tutumSeritCiz([], "en").length, 0);
});

test("akisFiltrele metin, yazar, tur ve tutum filtrelerini uygular", () => {
  const mesajlar = [
    { id: 1, from: "claude", kind: "argument", body: { content: "SQLite WAL is fast", stance: "katiliyorum", agrees: ["Low latency"] } },
    { id: 2, from: "gemini", kind: "argument", body: { content: "Watch checkpoint size", stance: "kismen", sources: [{ ref: "masa/db.py", note: "schema" }] } },
    { id: 3, from: "user", kind: "question", body: { text: "What about backups?" } },
    { id: 4, from: "claude", kind: "moderator_reply", body: { content: "Online backup API works" } },
  ];

  assert.equal(app.akisFiltrele(mesajlar, { q: "", yazar: "", tur: "" }).length, 4);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "", yazar: "claude", tur: "" }).map((m) => m.id), [1, 4]);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "", yazar: "", tur: "question" }).map((m) => m.id), [3]);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "", yazar: "", tur: "stance:kismen" }).map((m) => m.id), [2]);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "masa/db.py", yazar: "", tur: "" }).map((m) => m.id), [2]);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "low latency", yazar: "claude", tur: "stance:katiliyorum" }).map((m) => m.id), [1]);
  assert.deepEqual(app.akisFiltrele(mesajlar, { q: "backups", yazar: "gemini", tur: "" }).map((m) => m.id), []);
});

test("ETag 304 yonetimi ve yoklamaAraligi gorunurluge gore degisir", async () => {
  assert.equal(app.yoklamaAraligi("visible"), 2000);
  assert.equal(app.yoklamaAraligi("hidden"), 15000);
  assert.equal(app.yoklamaAraligi(undefined), 2000);

  const istekler = [];
  let yanitSirasi = 0;
  const yanitlar = [
    {
      status: 200,
      ok: true,
      headers: new Map([["etag", '"abc123"']]),
      json: async () => [{ id: 1 }],
    },
    {
      status: 304,
      ok: false,
      headers: new Map([["etag", '"abc123"']]),
      json: async () => { throw new Error("304 must not parse JSON"); },
    },
    {
      status: 200,
      ok: true,
      headers: new Map([["etag", '"def456"']]),
      json: async () => [{ id: 1 }, { id: 2 }],
    },
  ];
  const etagApp = yukleApp({
    Map,
    Symbol,
    fetch: async (url, init) => {
      istekler.push({ url, init });
      return yanitlar[yanitSirasi++];
    },
  });

  const depo = new Map();
  const r1 = await etagApp.api("/api/debates", undefined, { etag: true, etagDepo: depo });
  assert.deepEqual(r1, [{ id: 1 }]);
  assert.equal(depo.get("/api/debates"), '"abc123"');
  assert.equal(istekler[0].init.headers, undefined);

  const r2 = await etagApp.api("/api/debates", undefined, { etag: true, etagDepo: depo });
  assert.equal(r2, etagApp.DEGISMEDI);
  assert.equal(istekler[1].init.headers["If-None-Match"], '"abc123"');

  const r3 = await etagApp.api("/api/debates", undefined, { etag: true, etagDepo: depo });
  assert.deepEqual(r3, [{ id: 1 }, { id: 2 }]);
  assert.equal(istekler[2].init.headers["If-None-Match"], '"abc123"');
  assert.equal(depo.get("/api/debates"), '"def456"');
});

test("sablon ve baslangic baglami yardimcilari", () => {
  assert.equal(app.sablonEtiketi("architecture", "en"), "Architectural Decision");
  assert.equal(app.sablonEtiketi("architecture", "tr"), "Mimari Karar");
  assert.equal(app.sablonEtiketi("critique", "en"), "Design Critique");
  assert.equal(app.sablonEtiketi("tradeoff", "tr"), "Trade-off");
  assert.equal(app.sablonEtiketi("", "en"), "");
  assert.equal(app.sablonEtiketi("unknown", "en"), "");

  assert.deepEqual(JSON.parse(JSON.stringify(app.satirlariAyir("  masa/db.py \r\n\n  masa/ui.py\n  "))), ["masa/db.py", "masa/ui.py"]);
  assert.deepEqual(JSON.parse(JSON.stringify(app.satirlariAyir(""))), []);

  const yuk = JSON.parse(JSON.stringify(app.yeniTartismaYuk({
    topic: "Cache strategy",
    max_rounds: "5",
    step_mode: true,
    template: "tradeoff",
    context: "  High read volume  ",
    context_files: "masa/db.py\n\nmasa/ui.py",
    constraints: "No Redis\nKeep latency < 10ms\n",
  })));
  assert.deepEqual(yuk, {
    topic: "Cache strategy",
    max_rounds: 5,
    step_mode: true,
    template: "tradeoff",
    context: "High read volume",
    context_files: ["masa/db.py", "masa/ui.py"],
    constraints: ["No Redis", "Keep latency < 10ms"],
  });

  const ozelYuk = JSON.parse(JSON.stringify(app.yeniTartismaYuk({
    topic: "Custom pairing",
    max_rounds: 3,
    seats: [" codex ", " deepseek "],
  })));
  assert.deepEqual(ozelYuk.seats, ["codex", "deepseek"]);
});

test("ozel koltuklar (codex / deepseek): koltuklar, imzalar, tutum, markdown ve DOM cizimi", () => {
  assert.deepEqual(JSON.parse(JSON.stringify(app.koltuklar(null))), ["claude", "gemini"]);
  assert.deepEqual(JSON.parse(JSON.stringify(app.koltuklar({}))), ["claude", "gemini"]);
  assert.deepEqual(JSON.parse(JSON.stringify(app.koltuklar({ seats: ["only-one"] }))), ["claude", "gemini"]);
  assert.deepEqual(JSON.parse(JSON.stringify(app.koltuklar({ seats: ["codex", "deepseek"] }))), ["codex", "deepseek"]);
  assert.equal(app.varsayilanKoltukMu(["claude", "gemini"]), true);
  assert.equal(app.varsayilanKoltukMu(["codex", "deepseek"]), false);

  assert.equal(app.kimlikSinifi("codex", ["codex", "deepseek"]), "codex koltuk-0");
  assert.equal(app.kimlikSinifi("deepseek", ["codex", "deepseek"]), "deepseek koltuk-1");
  assert.equal(app.kimlikSinifi("user", ["codex", "deepseek"]), "user");

  const simdi = Date.parse("2026-12-09T10:00:20Z");
  const d = {
    id: 21,
    topic: "Rust vs Go for CLI",
    status: "closed",
    paused: 0,
    max_rounds: 4,
    seats: ["codex", "deepseek"],
    agents: {
      codex: { action: null, round: 3, can_finalize: false, heartbeat_at: "2026-12-09T10:00:05Z" },
      deepseek: { action: "post_argument", round: 3, can_finalize: false, heartbeat_at: "2026-12-09T10:00:10Z" },
    },
    pending: { codex: [4], deepseek: [] },
    messages: [
      {
        id: 1, from: "deepseek", kind: "proposal",
        body: { proposal: "Use Go", assumptions: "Fast compile", risks: "GC pauses", falsification: "Hard real-time" },
      },
      {
        id: 2, from: "codex", kind: "proposal",
        body: { proposal: "Use Rust", assumptions: "Zero-cost", risks: "Compile time", falsification: "Simple glue CLI" },
      },
      { id: 3, from: "codex", kind: "argument", body: { content: "Go is simpler", stance: "karsiyim" } },
      { id: 4, from: "deepseek", kind: "argument", body: { content: "Agree on tradeoffs", stance: "kismen" } },
      { id: 5, from: "codex", kind: "argument", body: { content: "Go wins for team speed", stance: "katiliyorum" } },
      { id: 6, from: "codex", kind: "final", body: { content: "Adopt Go for CLI" } },
      { id: 7, from: "deepseek", kind: "final_response", body: { approve: true, note: "Agreed" } },
    ],
  };

  // veriImzasi: ham heartbeat degisince sabit, 45 sn sonra degisir
  const dHeartbeat = {
    ...d,
    agents: {
      codex: { ...d.agents.codex, heartbeat_at: "2026-12-09T10:00:15Z" },
      deepseek: { ...d.agents.deepseek, heartbeat_at: "2026-12-09T10:00:19Z" },
    },
  };
  assert.equal(app.veriImzasi(d, simdi), app.veriImzasi(dHeartbeat, simdi));
  assert.notEqual(app.veriImzasi(d, simdi), app.veriImzasi(d, Date.parse("2026-12-09T10:02:00Z")));

  // listeImzasi & seciciEtiketi
  assert.notEqual(
    app.listeImzasi([{ id: 21, topic: "T", status: "blind", paused: 0, seats: ["claude", "gemini"] }]),
    app.listeImzasi([{ id: 21, topic: "T", status: "blind", paused: 0, seats: ["codex", "deepseek"] }]),
  );
  assert.equal(
    app.seciciEtiketi({ id: 21, topic: "Rust vs Go", status: "debating", paused: 0, seats: ["codex", "deepseek"] }, "en"),
    "#21 — Rust vs Go [codex vs deepseek] (debating)",
  );

  // tutumGecmisi
  const gecmis = JSON.parse(JSON.stringify(app.tutumGecmisi(d.messages, d.seats)));
  assert.deepEqual(gecmis, {
    codex: [
      { id: 3, stance: "karsiyim" },
      { id: 5, stance: "katiliyorum" },
    ],
    deepseek: [{ id: 4, stance: "kismen" }],
  });

  // kararMarkdown & adrMarkdown (proposal order follows seats: codex before deepseek)
  const kararMd = app.kararMarkdown(d, "en");
  assert.match(kararMd, /_Seats: codex, deepseek_/);
  assert.match(kararMd, /_agreed — deepseek: Agreed_/);
  const adrMd = app.adrMarkdown(d, "en");
  assert.match(adrMd, /- \*\*Seats:\*\* codex, deepseek/);
  assert.ok(adrMd.indexOf("### codex") < adrMd.indexOf("### deepseek"));

  // DOM helpers with SahteEleman (strictly textContent-only)
  const domMod = { exports: {} };
  const fakeDoc = { createElement: (tag) => new SahteEleman(tag) };
  const ctx = {
    module: domMod,
    exports: domMod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console, setTimeout, clearTimeout,
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = fakeDoc;
  const f = domMod.exports;

  const ajanlar = f.ajanlariCiz(d, true, "en");
  assert.equal(ajanlar.length, 2);
  assert.match(ajanlar[0].className, /\bajan-codex\b.*\bkoltuk-0\b/);
  assert.match(ajanlar[0].textContent, /codex.*reply pending/);
  assert.match(ajanlar[1].className, /\bajan-deepseek\b.*\bkoltuk-1\b/);
  assert.match(ajanlar[1].textContent, /deepseek.*turn/);

  const pano = f.panoCiz([{ id: 5, from: "codex", kind: "argument", body: { disagrees: ["<b>x</b>"] } }], "en", d.seats);
  assert.equal(pano.length, 1);
  const panoLi = pano[0].children[1].children[0];
  assert.match(panoLi.textContent, /^<b>x<\/b> — codex #5$/);
  assert.match(panoLi.children.find((c) => c.tagName === "STRONG").className, /\bajan-codex\b.*\bkoltuk-0\b/);

  const tablo = f.karsilastirmaCiz(d, false, "en");
  assert.equal(tablo.className, "tablo");
  assert.match(tablo.children[1].className, /\bajan-codex\b.*\bkoltuk-0\b/);
  assert.equal(tablo.children[1].textContent, "codex");
  assert.match(tablo.children[2].className, /\bajan-deepseek\b.*\bkoltuk-1\b/);
  assert.equal(tablo.children[2].textContent, "deepseek");

  const serit = f.tutumSeritCiz(d.messages, "en", d.seats);
  assert.equal(serit.length, 2);
  assert.match(serit[0].children[0].className, /\bkoltuk-0\b/);
  assert.match(serit[0].textContent, /codex.*disagrees→agrees/);
  assert.match(serit[1].children[0].className, /\bkoltuk-1\b/);

  const li0 = f.mesajCiz(d.messages[2], false, { koltuklar: d.seats });
  const li1 = f.mesajCiz(d.messages[3], false, { koltuklar: d.seats });
  assert.match(li0.className, /\bmesaj-codex\b.*\bkoltuk-0\b/);
  assert.match(li1.className, /\bmesaj-deepseek\b.*\bkoltuk-1\b/);

  const yazarSecici = new SahteEleman("select");
  f.filtreYazarGuncelle(yazarSecici, d.seats, "en");
  assert.deepEqual(yazarSecici.children.map((o) => o.value), ["", "codex", "deepseek", "user"]);
  assert.deepEqual(yazarSecici.children.map((o) => o.textContent), ["All authors", "Codex", "Deepseek", "You"]);
});

function yukleKopru(ek = {}) {
  const mod = { exports: {} };
  const ctx = {
    module: mod,
    exports: mod.exports,
    Date,
    JSON,
    Math,
    Map,
    Promise,
    Array,
    Object,
    String,
    Number,
    Boolean,
    Error,
    RegExp,
    console,
    setTimeout,
    clearTimeout,
    ...ek,
  };
  vm.runInNewContext(BRIDGE_SRC, ctx, { filename: BRIDGE_PATH });
  return mod.exports;
}

function sahteHostOrtam() {
  const gidenler = [];
  const dinleyiciler = new Map();
  const cssDegiskenler = new Map();
  const doc = {
    documentElement: {
      dataset: {},
      style: {
        setProperty(k, v) { cssDegiskenler.set(k, v); },
        getPropertyValue(k) { return cssDegiskenler.get(k) || ""; },
      },
    },
  };
  const win = {
    parent: {
      postMessage(msg) { gidenler.push(msg); },
    },
    addEventListener(type, fn) {
      const arr = dinleyiciler.get(type) || [];
      arr.push(fn);
      dinleyiciler.set(type, arr);
    },
    removeEventListener(type, fn) {
      const arr = dinleyiciler.get(type) || [];
      dinleyiciler.set(type, arr.filter((f) => f !== fn));
    },
  };
  function hosttanGonder(data, source = win.parent) {
    for (const fn of dinleyiciler.get("message") || []) {
      fn({ data, source });
    }
  }
  return { win, doc, gidenler, cssDegiskenler, hosttanGonder };
}

test("app.js api() window.__MASA_TRANSPORT__ varsa ona devreder", async () => {
  const cagrilar = [];
  const transportApp = yukleApp({
    Map,
    Symbol,
    window: {
      __MASA_TRANSPORT__: async (yol, govde, secenek) => {
        cagrilar.push({ yol, govde, secenek });
        if (yol === "/api/hata") throw new Error("bridge error");
        if (yol === "/api/debates" && govde === undefined) return [{ id: 1, topic: "T" }];
        return { id: 9 };
      },
    },
    fetch: async () => { throw new Error("fetch must not be called when __MASA_TRANSPORT__ is set"); },
  });

  const liste = await transportApp.api("/api/debates", undefined, { etag: true });
  assert.deepEqual(liste, [{ id: 1, topic: "T" }]);
  const olustur = await transportApp.api("/api/debates", { topic: "New" });
  assert.deepEqual(olustur, { id: 9 });
  assert.equal(cagrilar.length, 2);
  assert.equal(cagrilar[0].govde, undefined);
  assert.deepEqual(cagrilar[1].govde, { topic: "New" });

  await assert.rejects(() => transportApp.api("/api/hata"), /bridge error/);
});

test("index.html varsayilan olarak Ingilizce lang ve title kullanir", () => {
  assert.match(INDEX_SRC, /<html\s+lang="en">/);
  assert.match(INDEX_SRC, /<title>Debate Table<\/title>/);
});

test("mcp_bridge.js guvenlik taramasi: yasakli DOM/eval cagrisi yok", () => {
  const yorumsuz = BRIDGE_SRC.replace(/\/\/.*$/gm, "").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(yorumsuz, /\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval)\b/);
  assert.doesNotMatch(yorumsuz, /\bnew\s+Function\b/);
});

test("mcp_bridge.js SEP-1865 el sikisma, ping, host-context-changed ve tool-result secimi", async () => {
  const bridge = yukleKopru();
  assert.deepEqual(JSON.parse(JSON.stringify(bridge.uygulamaBilgisi({}))), { name: "Debate Table", version: "0.0.0" });
  assert.deepEqual(JSON.parse(JSON.stringify(bridge.uygulamaBilgisi({ __MASA_VERSION__: " 1.2.3 " }))), { name: "Debate Table", version: "1.2.3" });

  const { win, doc, gidenler, cssDegiskenler, hosttanGonder } = sahteHostOrtam();
  win.__MASA_VERSION__ = "1.2.3";
  const secilenler = [];
  win.__MASA_APP__ = { secDebate: (id) => secilenler.push(id) };

  const kopru = bridge.kopruOlustur({ win, doc, zamanAsimiMs: 2000 });
  try {
    const baslatSoz = kopru.baslat();

    // 1. ui/initialize istegi gonderilmeli
    assert.equal(gidenler.length, 1);
    assert.equal(gidenler[0].jsonrpc, "2.0");
    assert.equal(gidenler[0].method, "ui/initialize");
    assert.equal(gidenler[0].params.protocolVersion, "2026-01-26");
    assert.deepEqual(JSON.parse(JSON.stringify(gidenler[0].params.appInfo)), { name: "Debate Table", version: "1.2.3" });

    // Host initialize yaniti + hostContext doner
    hosttanGonder({
      jsonrpc: "2.0",
      id: gidenler[0].id,
      result: {
        protocolVersion: "2026-01-26",
        hostContext: {
          theme: "dark",
          styles: {
            variables: {
              "--color-background-primary": "#111214",
              "--color-text-primary": "#f0f0f0",
              "background": "ignored-non-custom-prop",
            },
          },
        },
      },
    });
    await baslatSoz;

    // 2. ui/notifications/initialized bildirimi + tema uygulama
    assert.equal(gidenler.length, 2);
    assert.equal(gidenler[1].method, "ui/notifications/initialized");
    assert.equal(doc.documentElement.dataset.theme, "dark");
    assert.equal(cssDegiskenler.get("--color-background-primary"), "#111214");
    assert.equal(cssDegiskenler.get("--color-text-primary"), "#f0f0f0");
    assert.equal(cssDegiskenler.has("background"), false);

    // 3. ping istegine bos sonuc yaniti
    hosttanGonder({ jsonrpc: "2.0", id: "ping-42", method: "ping" });
    assert.deepEqual(JSON.parse(JSON.stringify(gidenler.at(-1))), { jsonrpc: "2.0", id: "ping-42", result: {} });

    // 4. host-context-changed ile tema ve CSS degiskeni guncelleme
    hosttanGonder({
      jsonrpc: "2.0",
      method: "ui/notifications/host-context-changed",
      params: {
        theme: "light",
        styles: { variables: { "--color-background-primary": "#ffffff" } },
      },
    });
    assert.equal(doc.documentElement.dataset.theme, "light");
    assert.equal(cssDegiskenler.get("--color-background-primary"), "#ffffff");

    // 5. tool-result bildirimi ile secili tartisma degisimi (structuredContent ve content[0].text)
    hosttanGonder({
      jsonrpc: "2.0",
      method: "ui/notifications/tool-result",
      params: { structuredContent: { ok: true, selected_id: 14 } },
    });
    hosttanGonder({
      jsonrpc: "2.0",
      method: "ui/notifications/tool-result",
      params: { content: [{ type: "text", text: JSON.stringify({ ok: true, selected_id: 19 }) }] },
    });
    assert.deepEqual(secilenler, [14, 19]);

    // __MASA_APP__ henuz yokken __MASA_INITIAL_DEBATE__ kaydedilir
    delete win.__MASA_APP__;
    hosttanGonder({
      jsonrpc: "2.0",
      method: "ui/notifications/tool-result",
      params: { structuredContent: { ok: true, selected_id: 23 } },
    });
    assert.equal(win.__MASA_INITIAL_DEBATE__, 23);
  } finally {
    kopru.kapat();
  }
});

test("mcp_bridge.js transport yonlendirmesi: GET, POST, el sikisma bekleme ve hata yonetimi", async () => {
  const bridge = yukleKopru();
  const { win, doc, gidenler, hosttanGonder } = sahteHostOrtam();
  const kopru = bridge.kopruOlustur({ win, doc, zamanAsimiMs: 2000 });
  const duz = (v) => JSON.parse(JSON.stringify(v));

  try {
    // El sikisma bitmeden yapilan cagri beklemeli
    const bekleyenListe = kopru.transport("/api/debates");
    assert.equal(gidenler.length, 0);

    const baslatSoz = kopru.baslat();
    assert.equal(gidenler.length, 1);
    assert.equal(gidenler[0].method, "ui/initialize");

    // Host el sikismayi onaylar
    hosttanGonder({ jsonrpc: "2.0", id: gidenler[0].id, result: {} });
    await baslatSoz;

    // Simdi tools/call gonderilmis olmali
    await new Promise((r) => setTimeout(r, 0));
    const cagri1 = gidenler.find((m) => m.method === "tools/call");
    assert.ok(cagri1);
    assert.deepEqual(duz(cagri1.params), { name: "app_list_debates", arguments: {} });
    hosttanGonder({
      jsonrpc: "2.0",
      id: cagri1.id,
      result: { structuredContent: { ok: true, debates: [{ id: 5, topic: "WAL" }], templates: { architecture: {} } } },
    });
    assert.deepEqual(duz(await bekleyenListe), [{ id: 5, topic: "WAL" }]);

    // Otomatik mock host yanitlayici ile tum rotalari sinayalim
    const aracCagrilari = [];
    win.parent.postMessage = (msg) => {
      gidenler.push(msg);
      if (msg.method !== "tools/call") return;
      aracCagrilari.push(duz(msg.params));
      const { name, arguments: args } = msg.params;
      let result;
      if (name === "app_list_debates") {
        result = { content: [{ type: "text", text: JSON.stringify({ ok: true, debates: [] }) }] };
      } else if (name === "app_get_debate") {
        result = args.debate_id === 999
          ? { structuredContent: { ok: false, error: "Debate not found" } }
          : { structuredContent: { ok: true, debate: { id: args.debate_id, topic: "OK" } } };
      } else if (name === "app_create_debate") {
        result = { structuredContent: { ok: true, id: 42 } };
      } else if (name === "app_moderator_write") {
        result = { structuredContent: { ok: true, id: 101 } };
      } else if (name === "app_debate_action") {
        result = args.action === "delete" && args.debate_id === 88
          ? { isError: true, content: [{ type: "text", text: "Cannot delete active debate" }] }
          : { structuredContent: { ok: true } };
      } else if (name === "app_save_decision") {
        result = { structuredContent: { ok: true, debate_id: args.debate_id, decision_note: args.note, decision_at: "2026-12-09T18:00:00Z" } };
      }
      queueMicrotask(() => hosttanGonder({ jsonrpc: "2.0", id: msg.id, result }));
    };

    assert.deepEqual(duz(await kopru.transport("/api/debates")), []); // structuredContent yok: metinden cozulur
    assert.deepEqual(duz(await kopru.transport("/api/debates/7")), { id: 7, topic: "OK" });
    assert.deepEqual(duz(await kopru.transport("/api/debates", { topic: "T", max_rounds: 3 })), { id: 42 });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/moderator", { kind: "question", text: "Why?", reply_to: null })), { id: 101 });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/pause", {})), { ok: true });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/resume", {})), { ok: true });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/close", {})), { ok: true });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/delete", {})), { ok: true });
    assert.deepEqual(duz(await kopru.transport("/api/debates/7/decision", { note: "Adopted" })), {
      ok: true,
      debate_id: 7,
      decision_note: "Adopted",
      decision_at: "2026-12-09T18:00:00Z",
    });

    // Arguman eslesmeleri
    assert.deepEqual(aracCagrilari[1], { name: "app_get_debate", arguments: { debate_id: 7 } });
    assert.deepEqual(aracCagrilari[3], { name: "app_moderator_write", arguments: { kind: "question", text: "Why?", reply_to: null, debate_id: 7 } });
    assert.deepEqual(aracCagrilari[4], { name: "app_debate_action", arguments: { debate_id: 7, action: "pause" } });
    assert.deepEqual(aracCagrilari[8], { name: "app_save_decision", arguments: { debate_id: 7, note: "Adopted" } });

    // Hata yonetimi: ok:false, isError:true ve desteklenmeyen rota
    await assert.rejects(() => kopru.transport("/api/debates/999"), /Debate not found/);
    await assert.rejects(() => kopru.transport("/api/debates/88/delete", {}), /Cannot delete active debate/);
    await assert.rejects(() => kopru.transport("/api/unknown"), /Unsupported MCP App API route/);
  } finally {
    kopru.kapat();
  }
});

test("mcp_bridge.js el sikisma sonrasi size-changed gonderir: ust sinir var, ayni boyut tekrarlanmaz", async () => {
  const bridge = yukleKopru();
  const { win, doc, gidenler, hosttanGonder } = sahteHostOrtam();
  let yukseklik = 320.4, tetikle = null, kesildi = false;
  win.innerWidth = 720;
  doc.body = { getBoundingClientRect: () => ({ height: yukseklik }) };
  win.ResizeObserver = class {
    constructor(fn) { tetikle = fn; }
    observe(hedef) { assert.equal(hedef, doc.body); }
    disconnect() { kesildi = true; }
  };
  const kopru = bridge.kopruOlustur({ win, doc, zamanAsimiMs: 2000 });
  const baslatSoz = kopru.baslat();
  assert.equal(tetikle, null);
  hosttanGonder({ jsonrpc: "2.0", id: gidenler[0].id, result: {} });
  await baslatSoz;

  tetikle();
  tetikle();
  yukseklik = 4000;
  tetikle();
  const boyutlar = gidenler.filter((m) => m.method === "ui/notifications/size-changed").map((m) => ({ ...m.params }));
  assert.deepEqual(boyutlar, [{ width: 720, height: 321 }, { width: 720, height: 700 }]);
  kopru.kapat();
  assert.equal(kesildi, true);
});

test("panelOnayi ikinci tiklamada onaylar; cift tiklama ve baska tartisma onay sayilmaz", () => {
  let simdi = 1000, zamanAsimi = null;
  const uyg = yukleApp({
    Date: { now: () => simdi },
    setTimeout: (fn) => { zamanAsimi = fn; return 1; },
    clearTimeout: () => { zamanAsimi = null; },
  });
  const dugme = new SahteEleman("button");
  dugme.dataset.t = "delete";

  assert.equal(uyg.panelOnayi(dugme, 7, "deleteSure"), false);
  assert.equal(dugme.textContent, uyg.METIN.en.deleteSure);
  simdi += 200;
  assert.equal(uyg.panelOnayi(dugme, 7, "deleteSure"), false);
  simdi += 1000;
  assert.equal(uyg.panelOnayi(dugme, 8, "deleteSure"), false);
  simdi += 1000;
  assert.equal(uyg.panelOnayi(dugme, 8, "deleteSure"), true);
  assert.equal(dugme.textContent, uyg.METIN.en.delete);

  // Sure dolunca onay duser
  assert.equal(uyg.panelOnayi(dugme, 8, "deleteSure"), false);
  zamanAsimi();
  assert.equal(dugme.dataset.t, "delete");
  simdi += 1000;
  assert.equal(uyg.panelOnayi(dugme, 8, "deleteSure"), false);
});

test("panoMaddeleri son argumandaki itirazlari acik sayar, katilimlari tekillestirir", () => {
  const arg = (id, from, agrees, disagrees) => ({ id, from, kind: "argument", body: { stance: "kismen", agrees, disagrees } });
  const pano = app.panoMaddeleri([
    arg(3, "claude", ["WAL", "Tests"], ["Old objection"]),
    arg(4, "gemini", ["WAL"], ["Cache"]),
    arg(5, "claude", [" wal ", "New"], []),
    arg(6, "gemini", [], ["Cache", "WAL"]),
  ]);
  const duz = (liste) => Array.from(liste, (x) => `${x.ajan}#${x.id}:${x.metin}`);
  assert.deepEqual(duz(pano.acik), ["gemini#6:Cache", "gemini#6:WAL"]);
  // gemini artik WAL'a itiraz ediyor: eski katilimi sayilmaz
  assert.deepEqual(duz(pano.uzlasilan), ["claude#5: wal ", "claude#5:New", "claude#3:Tests"]);
  assert.equal(app.panoMaddeleri([]).acik.length, 0);
  // Karsi taraf sonradan "katiliyorum" derse itiraz kapanir; onceki katilim kapatmaz
  const itiraz = arg(8, "gemini", [], ["Cache"]);
  const kabul = (id) => ({ id, from: "claude", kind: "argument", body: { stance: "katiliyorum", agrees: [], disagrees: [] } });
  assert.equal(app.panoMaddeleri([itiraz, kabul(9)]).acik.length, 0);
  assert.equal(app.panoMaddeleri([kabul(7), itiraz]).acik.length, 1);
});

test("tutumDegisimleri yalnizca degisen argumanlari, yanitZinciri yalnizca oncekileri verir", () => {
  const m = [
    { id: 1, from: "claude", kind: "proposal", body: {} },
    { id: 3, from: "claude", kind: "argument", reply_to: 2, body: { stance: "karsiyim" } },
    { id: 4, from: "gemini", kind: "argument", reply_to: 1, body: { stance: "kismen" } },
    { id: 5, from: "claude", kind: "argument", reply_to: 4, body: { stance: "kismen" } },
    { id: 6, from: "gemini", kind: "argument", reply_to: 5, body: { stance: "kismen" } },
  ];
  assert.deepEqual({ ...app.tutumDegisimleri(m) }, { 5: "karsiyim" });
  assert.deepEqual([...app.yanitZinciri(m, 5)], [5, 4, 1]);
  assert.deepEqual([...app.yanitZinciri(m, 3)], [3]); // silinmis/gizli hedef
  assert.deepEqual([...app.yanitZinciri([{ id: 1, reply_to: 2 }, { id: 2, reply_to: 1 }], 1)], [1, 2]);
});

test("yapiliFinalCiz biten tartismada kararlari one alir, uzlasilanlari katlar", () => {
  const mod = { exports: {} };
  const ctx = { module: mod, exports: mod.exports, setTimeout, clearTimeout };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = { createElement: (tag) => new SahteEleman(tag) };
  const g = { content: "Overview", agreed: ["A", "B"], disagreements: ["C"], user_decisions: ["D"] };
  const bitmis = mod.exports.yapiliFinalCiz(g, "en", true);
  assert.deepEqual(bitmis.children.map((c) => c.className), [
    "final-bolum final-user-decisions", "final-bolum final-disagreements", "govde", "final-bolum final-agreed",
  ]);
  assert.equal(bitmis.children[3].tagName, "DETAILS");
  assert.equal(bitmis.children[3].children[0].textContent, "Agreed (2)");
  const suren = mod.exports.yapiliFinalCiz(g, "en");
  assert.equal(suren.children[0].className, "govde");
  assert.equal(suren.children[1].tagName, "DIV");
});

test("mcp_bridge.js ev.source dogrulamasi, bilinmeyen istek -32601 ve zaman asimi sonrasi yeniden deneme", async () => {
  const bridge = yukleKopru();
  const { win, doc, gidenler, cssDegiskenler, hosttanGonder } = sahteHostOrtam();
  const baskaPencere = { postMessage() {} };
  const kopru = bridge.kopruOlustur({ win, doc, zamanAsimiMs: 30 });

  try {
    // 1. Ilk baslat() zaman asimina ugrar; yabanci ev.source yaniti yoksayilmali
    const ilkBaslat = kopru.baslat();
    assert.equal(gidenler.length, 1);
    const ilkId = gidenler[0].id;
    // Yabanci, null veya eksik kaynakli yanit ve bildirim yoksayilmali
    kopru.mesajIsle({
      source: baskaPencere,
      data: { jsonrpc: "2.0", id: ilkId, result: { hostContext: { theme: "dark" } } },
    });
    kopru.mesajIsle({
      source: null,
      data: { jsonrpc: "2.0", id: ilkId, result: { hostContext: { theme: "dark" } } },
    });
    kopru.mesajIsle({
      data: { jsonrpc: "2.0", id: ilkId, result: { hostContext: { theme: "dark" } } },
    });
    kopru.mesajIsle({
      source: baskaPencere,
      data: {
        jsonrpc: "2.0",
        method: "ui/notifications/host-context-changed",
        params: { theme: "dark", styles: { variables: { "--color-background-primary": "#000" } } },
      },
    });
    kopru.mesajIsle({
      source: null,
      data: {
        jsonrpc: "2.0",
        method: "ui/notifications/host-context-changed",
        params: { theme: "dark", styles: { variables: { "--color-background-primary": "#000" } } },
      },
    });
    await assert.rejects(() => ilkBaslat, /MCP bridge timeout: ui\/initialize/);
    assert.equal(doc.documentElement.dataset.theme, undefined);
    assert.equal(cssDegiskenler.size, 0);

    // 2. Sonraki transport() cagrisi ui/initialize'i yeniden deneyip basarmali
    win.parent.postMessage = (msg) => {
      gidenler.push(msg);
      if (msg.method === "ui/initialize") {
        queueMicrotask(() => kopru.mesajIsle({
          source: win.parent,
          data: { jsonrpc: "2.0", id: msg.id, result: { hostContext: { theme: "light" } } },
        }));
      } else if (msg.method === "tools/call") {
        queueMicrotask(() => kopru.mesajIsle({
          source: win.parent,
          data: { jsonrpc: "2.0", id: msg.id, result: { structuredContent: { ok: true, debates: [{ id: 1 }] } } },
        }));
      }
    };
    const liste = await kopru.transport("/api/debates");
    assert.deepEqual(JSON.parse(JSON.stringify(liste)), [{ id: 1 }]);
    assert.equal(doc.documentElement.dataset.theme, "light");

    // 3. Bilinmeyen gelen istek (id != null) icin JSON-RPC -32601 donmeli
    kopru.mesajIsle({ source: win.parent, data: { jsonrpc: "2.0", id: "req-9", method: "ui/unknown" } });
    const sonGiden = JSON.parse(JSON.stringify(gidenler.at(-1)));
    assert.equal(sonGiden.id, "req-9");
    assert.equal(sonGiden.error.code, -32601);
    assert.match(sonGiden.error.message, /ui\/unknown/);
  } finally {
    kopru.kapat();
  }
});

test("disaAktar panelde panoya kopyalar, zamanlayiciyi yeniler, hatada copyFailed gosterir; tarayicida indirir", async () => {
  const hataEl = new SahteEleman("p");
  let kopyalanan = "";
  let kopyaBasarili = true;
  let sonrakiId = 1;
  const aktifZamanlayicilar = new Map();
  const iptalEdilenler = [];
  const indirilenler = [];

  const mod = { exports: {} };
  const ctx = {
    module: mod,
    exports: mod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console,
    Blob: class { constructor(parts, opts) { this.parts = parts; this.opts = opts; } },
    URL: {
      createObjectURL: () => "blob:mock-url",
      revokeObjectURL: () => {},
    },
    setTimeout: (fn) => {
      const id = sonrakiId++;
      aktifZamanlayicilar.set(id, fn);
      return id;
    },
    clearTimeout: (id) => {
      iptalEdilenler.push(id);
      aktifZamanlayicilar.delete(id);
    },
    navigator: {
      clipboard: {
        writeText: async (s) => {
          if (!kopyaBasarili) throw new Error("denied");
          kopyalanan = s;
        },
      },
    },
    window: { __MASA_TRANSPORT__: async () => ({}) },
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = {
    getElementById: (id) => (id === "hata" ? hataEl : null),
    createElement: (tag) => {
      const el = new SahteEleman(tag);
      if (tag === "a") el.click = () => { indirilenler.push({ href: el.href, download: el.download }); };
      return el;
    },
  };

  const dugme = new SahteEleman("button");
  dugme.dataset.t = "cpFinal";
  dugme.textContent = mod.exports.METIN.en.cpFinal;

  // Panel modu: iki hizli tiklama ilk zamanlayiciyi iptal etmeli
  await mod.exports.disaAktar(dugme, "debate-1.md", "# Final", "text/markdown");
  assert.equal(kopyalanan, "# Final");
  assert.equal(dugme.textContent, mod.exports.METIN.en.copied);
  await mod.exports.disaAktar(dugme, "debate-1.md", "# Final 2", "text/markdown");
  assert.equal(iptalEdilenler.length, 1);
  // Kalan tek zamanlayici calisinca etiket eski haline doner
  for (const fn of aktifZamanlayicilar.values()) fn();
  assert.equal(dugme.textContent, mod.exports.METIN.en.cpFinal);

  // Panel modu: kopyalama basarisizsa hata mesaji gosterilir
  kopyaBasarili = false;
  await mod.exports.disaAktar(dugme, "debate-1.md", "# Fail", "text/markdown");
  assert.equal(hataEl.textContent, mod.exports.METIN.en.copyFailed);

  // Tarayici modu (__MASA_TRANSPORT__ yok): dosya indirir
  delete ctx.window.__MASA_TRANSPORT__;
  await mod.exports.disaAktar(dugme, "debate-1-adr.md", "# ADR", "text/markdown");
  assert.deepEqual(indirilenler, [{ href: "blob:mock-url", download: "debate-1-adr.md" }]);
});

test("panoCiz bos, final sonrasi ve uzlasilan durumlarini dogru cizer", () => {
  const mod = { exports: {} };
  const ctx = { module: mod, exports: mod.exports, setTimeout, clearTimeout };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  ctx.document = { createElement: (tag) => new SahteEleman(tag) };
  const f = mod.exports;

  // Acik anlasmazlik yok -> boardNone
  const bos = f.panoCiz([], "en", ["claude", "gemini"], false);
  assert.equal(bos.length, 1);
  assert.equal(bos[0].children[0].textContent, "Open disagreements (0)");
  assert.equal(bos[0].children[1].textContent, "No open disagreements.");

  // Final var + uzlasilan maddeler var -> boardLast + <details> boardAgreed
  const mesajlar = [
    { id: 3, from: "claude", kind: "argument", body: { stance: "kismen", agrees: ["Keep SQLite"], disagrees: ["Cache size"] } },
  ];
  const bitmis = f.panoCiz(mesajlar, "en", ["claude", "gemini"], true);
  assert.equal(bitmis.length, 2);
  assert.equal(bitmis[0].children[0].textContent, "Last objections before the final (1)");
  assert.equal(bitmis[1].tagName, "DETAILS");
  assert.equal(bitmis[1].className, "final-bolum final-agreed");
  assert.equal(bitmis[1].children[0].textContent, "Agreed points (1)");
  assert.match(bitmis[1].children[1].textContent, /Keep SQLite — claude #3/);
});

test("mesajCiz tutum degisimi rozeti, data-zincir, satirIci guvenli donusum ve gecici durum sifirlama", () => {
  const mod = { exports: {} };
  const ctx = {
    module: mod,
    exports: mod.exports,
    Date, JSON, Math, Array, Object, String, Number, Boolean, Error, RegExp, console,
    setTimeout: () => 1,
    clearTimeout: () => {},
  };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });

  const kapatBtn = new SahteEleman("button");
  kapatBtn.dataset.t = "close";
  const silBtn = new SahteEleman("button");
  silBtn.dataset.t = "delete";
  const mesajEl = new SahteEleman("li");
  mesajEl.id = "m5";
  const siniflar = new Set(["zincir"]);
  mesajEl.classList = {
    toggle: (ad, acik) => { if (acik) siniflar.add(ad); else siniflar.delete(ad); },
  };
  ctx.document = {
    createElement: (tag) => new SahteEleman(tag),
    getElementById: (id) => ({ kapat: kapatBtn, sil: silBtn }[id] || null),
    querySelectorAll: () => [mesajEl],
  };
  const f = mod.exports;

  // satirIci non-string degerlerde hata firlatmamali
  const span = new SahteEleman("span");
  f.satirIci(span, null);
  f.satirIci(span, 42);
  assert.equal(span.textContent, "42");

  // mesajCiz: oncekiTutum rozeti + stanceChanged + data-zincir
  const li = f.mesajCiz(
    { id: 5, from: "claude", kind: "argument", reply_to: 4, body: { content: "Agreed now", stance: "katiliyorum" } },
    false,
    { oncekiTutum: "karsiyim" },
  );
  assert.match(li.className, /\btutum-degisti\b/);
  const ust = li.children[0];
  assert.ok(ust.children.some((c) => c.className === "degisim" && c.textContent === f.METIN.en.stanceChanged));
  const zincirLink = ust.children.find((c) => c.tagName === "A" && c.href === "#m4");
  assert.equal(zincirLink?.dataset?.zincir, "5");

  // karsilastirmaCiz: bos durum ve hucre id/data-ajan
  const bosOneri = f.karsilastirmaCiz(ornekTartisma({ messages: [] }), true, "en");
  assert.equal(bosOneri.textContent, f.METIN.en.notYet);
  const doluOneri = f.karsilastirmaCiz(ornekTartisma({
    messages: [{ id: 1, from: "claude", kind: "proposal", body: { proposal: "P1" } }],
  }), false, "en");
  const ilkHucre = doluOneri.children.find((c) => c.id === "m1");
  assert.ok(ilkHucre);
  assert.equal(ilkHucre.dataset.ajan, "claude");

  // panelOnayi kurulu iken geciciDurumuSifirla() hem onaylari hem zincir vurgusunu temizlemeli
  assert.equal(f.panelOnayi(kapatBtn, 7, "closeSure"), false);
  assert.equal(f.panelOnayi(silBtn, 7, "deleteSure"), false);
  assert.equal(kapatBtn.dataset.t, "closeSure");
  assert.equal(silBtn.dataset.t, "deleteSure");
  f.geciciDurumuSifirla();
  assert.equal(kapatBtn.dataset.t, "close");
  assert.equal(kapatBtn.onay, null);
  assert.equal(silBtn.dataset.t, "delete");
  assert.equal(silBtn.onay, null);
  assert.equal(siniflar.has("zincir"), false);
});

test("adrMarkdown reddedilen finali uzlasilmis gibi gostermez", () => {
  const d = ornekTartisma({
    status: "unresolved",
    max_rounds: 2,
    messages: [
      { id: 1, from: "claude", kind: "proposal", body: { proposal: "A" } },
      { id: 2, from: "gemini", kind: "proposal", body: { proposal: "B" } },
      { id: 3, from: "claude", kind: "argument", body: { content: "a", stance: "karsiyim" } },
      { id: 4, from: "gemini", kind: "argument", body: { content: "b", stance: "karsiyim" } },
      { id: 5, from: "claude", kind: "final", body: { agreed: ["One-sided claim"], disagreements: ["D"], user_decisions: ["U"] } },
      { id: 6, from: "gemini", kind: "final_response", body: { approve: false, note: "Risks missing" } },
    ],
  });
  const en = app.adrMarkdown(d, "en");
  assert.match(en, /## Final Proposal \(Rejected\)\n\n- \*\*Proposed by:\*\* claude \(#5\)\n- \*\*Rejected by:\*\* gemini \(#6\)\n- \*\*Reason:\*\* Risks missing/);
  assert.match(en, /\n### Proposed Agreed\n\n- One-sided claim/);
  assert.match(en, /\n### Decisions left to you\n\n- U/);
  assert.doesNotMatch(en, /\n## (Agreed|Disagreements)\n/);

  const tr = app.adrMarkdown(d, "tr");
  assert.match(tr, /## Final Önerisi \(Reddedildi\)/);
  assert.match(tr, /\*\*Gerekçe:\*\* Risks missing/);

  // Eski tek metinli final de reddedildi başlığının altında kalır
  d.messages[4].body = { content: "Old text" };
  assert.match(app.adrMarkdown(d, "en"), /\(Rejected\)[\s\S]*\n### Final summary\n\nOld text/);

  // Onaylanan final değişmez
  d.messages[5].body = { approve: true };
  d.status = "closed";
  assert.match(app.adrMarkdown(d, "en"), /\n## Final summary\n\nOld text/);
});

test("vurgula tek mesaj ve zincir vurgusunu birbirinin yerine koyar", () => {
  const mod = { exports: {} };
  const ctx = { module: mod, exports: mod.exports, setTimeout, clearTimeout };
  vm.runInNewContext(APP_SRC, ctx, { filename: APP_PATH });
  const vurgulu = new Set();
  const mesajlar = ["m1", "m2"].map((id) => ({
    id, classList: { toggle: (_, acik) => { if (acik) vurgulu.add(id); else vurgulu.delete(id); } },
  }));
  ctx.document = { querySelectorAll: () => mesajlar };
  mod.exports.vurgula(null, 1);
  assert.deepEqual([...vurgulu], ["m1"]);
  mod.exports.vurgula(null, 2);
  assert.deepEqual([...vurgulu], ["m2"]);
  mod.exports.vurgula(null, null);
  assert.equal(vurgulu.size, 0);
});

test("adrMarkdown final kurali CLI ile ayni", () => {
  // Ayni ornekler test_export.py'de disa_aktar_adr ile sinanir.
  const ornekler = JSON.parse(fs.readFileSync(path.join(ROOT, "tests", "adr_final.json"), "utf8"));
  for (const x of ornekler) {
    const adr = app.adrMarkdown(x.debate, "en");
    assert.equal(adr.includes("FINAL-METNI"), x.final !== null, x.ad);
    assert.equal(adr.includes("## Final Proposal (Rejected)"), x.final === "rejected", x.ad);
  }
});
