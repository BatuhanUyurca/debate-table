(function () {
  "use strict";
  // SEP-1865 MCP App (postMessage / JSON-RPC 2.0) köprüsü.
  // Yalnızca iframe içinde kendiliğinden etkinleşir; tarayıcıdaki `debate ui` akışına dokunmaz.

  const PROTOKOL_SURUMU = "2026-01-26";
  const VARSAYILAN_SURUM = "0.0.0";

  function uygulamaBilgisi(win) {
    const surum = win && typeof win.__MASA_VERSION__ === "string" && win.__MASA_VERSION__.trim()
      ? win.__MASA_VERSION__.trim()
      : VARSAYILAN_SURUM;
    return { name: "Debate Table", version: surum };
  }

  const UYGULAMA_BILGISI = uygulamaBilgisi(typeof window !== "undefined" ? window : null);
  const VARSAYILAN_ZAMAN_ASIMI_MS = 15000;
  // Alttan sabit yazı alanı görünür kalsın diye uzun tartışma panelin içinde kayar.
  const EN_FAZLA_YUKSEKLIK = 700;

  function temaUygula(doc, hostContext) {
    if (!doc || !doc.documentElement || !hostContext || typeof hostContext !== "object") return;
    const kok = doc.documentElement;
    if (typeof hostContext.theme === "string" && hostContext.theme) {
      if (kok.dataset) kok.dataset.theme = hostContext.theme;
    }
    const degiskenler = hostContext.styles && hostContext.styles.variables;
    if (degiskenler && typeof degiskenler === "object" && kok.style && typeof kok.style.setProperty === "function") {
      for (const [anahtar, deger] of Object.entries(degiskenler)) {
        if (typeof anahtar === "string" && anahtar.startsWith("--") && deger != null) {
          kok.style.setProperty(anahtar, String(deger));
        }
      }
    }
  }

  function aracSonucuCoz(sonuc) {
    if (!sonuc || typeof sonuc !== "object") {
      throw new Error("Invalid MCP tool result");
    }
    let veri = null;
    if (sonuc.structuredContent && typeof sonuc.structuredContent === "object") {
      veri = sonuc.structuredContent;
    } else if (Array.isArray(sonuc.content)) {
      const metinOge = sonuc.content.find((c) => c && c.type === "text" && typeof c.text === "string");
      if (metinOge) {
        try {
          veri = JSON.parse(metinOge.text);
        } catch {
          if (sonuc.isError) throw new Error(metinOge.text || "Tool call failed");
          veri = { text: metinOge.text };
        }
      }
    }
    if (sonuc.isError) {
      const hataMetni = (veri && typeof veri.error === "string" && veri.error)
        || (Array.isArray(sonuc.content) && sonuc.content[0] && typeof sonuc.content[0].text === "string" && sonuc.content[0].text)
        || "Tool call failed";
      throw new Error(hataMetni);
    }
    if (veri && typeof veri === "object" && veri.ok === false) {
      throw new Error(typeof veri.error === "string" && veri.error ? veri.error : "Tool call failed");
    }
    return veri;
  }

  function yolCoz(yol, govde) {
    const getMi = govde === undefined;
    const temizYol = String(yol || "").split("?")[0];

    if (getMi) {
      if (temizYol === "/api/debates") {
        return { tool: "app_list_debates", args: {}, donus: (r) => r.debates };
      }
      if (temizYol === "/api/templates") {
        return { tool: "app_list_debates", args: {}, donus: (r) => r.templates };
      }
      const tek = /^\/api\/debates\/(\d+)$/.exec(temizYol);
      if (tek) {
        return { tool: "app_get_debate", args: { debate_id: Number(tek[1]) }, donus: (r) => r.debate };
      }
    } else {
      if (temizYol === "/api/debates") {
        return { tool: "app_create_debate", args: govde || {}, donus: (r) => ({ id: r.id }) };
      }
      const mod = /^\/api\/debates\/(\d+)\/moderator$/.exec(temizYol);
      if (mod) {
        return {
          tool: "app_moderator_write",
          args: { ...(govde || {}), debate_id: Number(mod[1]) },
          donus: (r) => ({ id: r.id }),
        };
      }
      const eylem = /^\/api\/debates\/(\d+)\/(pause|resume|close|delete)$/.exec(temizYol);
      if (eylem) {
        return {
          tool: "app_debate_action",
          args: { debate_id: Number(eylem[1]), action: eylem[2] },
          donus: () => ({ ok: true }),
        };
      }
      const karar = /^\/api\/debates\/(\d+)\/decision$/.exec(temizYol);
      if (karar) {
        return {
          tool: "app_save_decision",
          args: { debate_id: Number(karar[1]), note: govde?.note ?? "" },
          donus: (r) => r,
        };
      }
    }
    throw new Error(`Unsupported MCP App API route: ${getMi ? "GET" : "POST"} ${temizYol}`);
  }

  function kopruOlustur(secenek = {}) {
    const win = secenek.win || (typeof window !== "undefined" ? window : null);
    const doc = secenek.doc || (typeof document !== "undefined" ? document : null);
    const zamanAsimiMs = Number(secenek.zamanAsimiMs ?? VARSAYILAN_ZAMAN_ASIMI_MS);
    const onSelect = typeof secenek.onSelect === "function" ? secenek.onSelect : null;

    if (!win || !win.parent || typeof win.parent.postMessage !== "function") {
      throw new Error("MCP bridge requires a window with parent.postMessage");
    }

    let istekId = 0;
    const bekleyenler = new Map();
    let hazir = false;
    let baslatHata = false;
    let baslatSoz = null;
    let hazirCoz = null;
    let hazirRed = null;
    let hazirSoz = null;

    function hazirSozKur() {
      hazirSoz = new Promise((resolve, reject) => {
        hazirCoz = resolve;
        hazirRed = reject;
      });
      // baslat() başarısız olduğunda unhandled rejection oluşmasın.
      hazirSoz.catch(() => {});
    }
    hazirSozKur();

    function gonder(mesaj) {
      win.parent.postMessage(mesaj, "*");
    }

    function istekGonder(method, params) {
      const id = ++istekId;
      return new Promise((resolve, reject) => {
        const zamanlayici = setTimeout(() => {
          bekleyenler.delete(id);
          reject(new Error(`MCP bridge timeout: ${method}`));
        }, zamanAsimiMs);
        bekleyenler.set(id, { resolve, reject, zamanlayici });
        gonder({ jsonrpc: "2.0", id, method, params });
      });
    }

    function bildirimGonder(method, params) {
      gonder({ jsonrpc: "2.0", method, params });
    }

    function secimUygula(veri) {
      if (!veri || typeof veri !== "object") return;
      const seciliId = veri.selected_id;
      if (seciliId == null) return;
      const num = Number(seciliId);
      if (!Number.isFinite(num) || num <= 0) return;
      if (onSelect) {
        onSelect(num);
        return;
      }
      if (win.__MASA_APP__ && typeof win.__MASA_APP__.secDebate === "function") {
        win.__MASA_APP__.secDebate(num);
      } else {
        win.__MASA_INITIAL_DEBATE__ = num;
      }
    }

    function mesajIsle(ev) {
      if (!ev || ev.source !== win.parent) return;
      const veri = ev.data;
      if (!veri || typeof veri !== "object" || veri.jsonrpc !== "2.0") return;

      // JSON-RPC yanıtı (bekleyen isteği çöz/reddet)
      if (veri.id != null && !("method" in veri)) {
        const kayit = bekleyenler.get(veri.id);
        if (!kayit) return;
        bekleyenler.delete(veri.id);
        clearTimeout(kayit.zamanlayici);
        if (veri.error) {
          const hataMesaji = typeof veri.error === "object" && veri.error.message
            ? String(veri.error.message)
            : JSON.stringify(veri.error);
          kayit.reject(new Error(hataMesaji));
        } else {
          kayit.resolve(veri.result);
        }
        return;
      }

      // Gelen istek (ör. ping)
      if (veri.id != null && typeof veri.method === "string") {
        if (veri.method === "ping") {
          gonder({ jsonrpc: "2.0", id: veri.id, result: {} });
        } else {
          gonder({
            jsonrpc: "2.0",
            id: veri.id,
            error: { code: -32601, message: `Method not found: ${veri.method}` },
          });
        }
        return;
      }

      // Gelen bildirim
      if (veri.id == null && typeof veri.method === "string") {
        const params = veri.params && typeof veri.params === "object" ? veri.params : {};
        if (veri.method === "ui/notifications/host-context-changed") {
          temaUygula(doc, params.hostContext || params);
        } else if (veri.method === "ui/notifications/tool-result") {
          try {
            const sonuc = params.result && typeof params.result === "object" ? params.result : params;
            const cozulmus = aracSonucuCoz(sonuc);
            secimUygula(cozulmus);
          } catch { /* hatalı bildirim arayüzü düşürmez */ }
        }
      }
    }

    if (typeof win.addEventListener === "function") {
      win.addEventListener("message", mesajIsle);
    }

    let boyutGozcusu = null;
    let sonBoyut = "";

    // Host, yüksekliği sabit olmayan iframe'i yalnızca bu bildirime göre boyutlandırır.
    function boyutBildir() {
      const height = Math.min(EN_FAZLA_YUKSEKLIK, Math.ceil(doc.body.getBoundingClientRect().height));
      const width = win.innerWidth;
      const boyut = `${width}x${height}`;
      if (boyut === sonBoyut) return;
      sonBoyut = boyut;
      bildirimGonder("ui/notifications/size-changed", { width, height });
    }

    async function baslat() {
      if (hazir) return hazirSoz;
      if (baslatSoz) return baslatSoz;
      if (baslatHata) {
        baslatHata = false;
        hazirSozKur();
      }
      baslatSoz = (async () => {
        try {
          const sonuc = await istekGonder("ui/initialize", {
            protocolVersion: PROTOKOL_SURUMU,
            appInfo: uygulamaBilgisi(win),
            appCapabilities: {},
          });
          if (sonuc && sonuc.hostContext) {
            temaUygula(doc, sonuc.hostContext);
          }
          bildirimGonder("ui/notifications/initialized", {});
          if (typeof win.ResizeObserver === "function" && doc && doc.body) {
            if (boyutGozcusu) boyutGozcusu.disconnect();
            boyutGozcusu = new win.ResizeObserver(boyutBildir);
            boyutGozcusu.observe(doc.body);
          }
          hazir = true;
          hazirCoz(sonuc || {});
          return sonuc || {};
        } catch (err) {
          baslatHata = true;
          hazirRed(err);
          throw err;
        } finally {
          baslatSoz = null;
        }
      })();
      return baslatSoz;
    }

    async function aracCagir(name, args = {}) {
      if (!hazir) {
        if (baslatHata) {
          await baslat();
        } else {
          await hazirSoz;
        }
      }
      const sonuc = await istekGonder("tools/call", { name, arguments: args });
      return aracSonucuCoz(sonuc);
    }

    async function transport(yol, govde) {
      const rota = yolCoz(yol, govde);
      const veri = await aracCagir(rota.tool, rota.args);
      return rota.donus(veri);
    }

    function kapat() {
      if (boyutGozcusu) boyutGozcusu.disconnect();
      if (typeof win.removeEventListener === "function") {
        win.removeEventListener("message", mesajIsle);
      }
      for (const [, kayit] of bekleyenler) {
        clearTimeout(kayit.zamanlayici);
      }
      bekleyenler.clear();
    }

    return { baslat, aracCagir, transport, kapat, mesajIsle, get hazirSoz() { return hazirSoz; } };
  }

  function iframeIcindeMi() {
    return typeof window !== "undefined"
      && typeof document !== "undefined"
      && Boolean(window.parent)
      && window.parent !== window
      && typeof window.parent.postMessage === "function";
  }

  if (iframeIcindeMi()) {
    const kopru = kopruOlustur({ win: window, doc: document });
    window.__MASA_TRANSPORT__ = kopru.transport;
    window.__MASA_MCP_BRIDGE__ = kopru;
    kopru.baslat().catch(() => { /* bağlantı hatası sonraki api çağrısında raporlanır */ });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      PROTOKOL_SURUMU,
      VARSAYILAN_SURUM,
      UYGULAMA_BILGISI,
      uygulamaBilgisi,
      temaUygula,
      aracSonucuCoz,
      yolCoz,
      kopruOlustur,
      iframeIcindeMi,
    };
  }
})();
