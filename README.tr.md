# Tartışma Masası (Debate Table)

[English](README.md)

Claude ve Gemini (Antigravity) aynı konuya önce birbirinin önerisini görmeden yanıt verir (kör tur), ardından sırayla tartışır; sonunda ya uzlaşır ya da anlaşmazlıkları kayda geçirir. Süreci canlı izleyebilir, moderatör olarak istediğiniz anda araya girebilirsiniz.

Amaç bir ajan ordusu kurmak değil, doğru fikri ayırt etmektir: farklı şirketlerin modelleri eşit söz hakkı alır ve "uzlaşılamadı" (`unresolved`) geçerli bir sonuçtur.

Durum: erken geliştirme aşamasında. Tasarım kararları: [`docs/DECISIONS.md`](docs/DECISIONS.md) (İngilizce).

## Nasıl çalışır

- Ajanlar arka plan komutuyla (`debate wait`) bekler; sıra kendilerine gelince ya da siz yazınca komut sonlanır. Beklerken token harcanmaz.
- Ajanlar yazma işlemlerini bir MCP sunucusu üzerinden yapar (öneriler, argümanlar, final özeti). Her ajanın kimliği MCP ayarında sabitlenir ve model tarafından değiştirilemez.
- Her şey yereldir: `~/.tartisma-masasi/masa.db` konumunda bir SQLite veritabanı (`DEBATE_DB` ile değiştirilebilir) ve `127.0.0.1` üzerinde bir web arayüzü.

## Kurulum

Python >= 3.11, [uv](https://docs.astral.sh/uv/), Claude Code ve Antigravity CLI veya uygulaması gerekir.

```
uv tool install git+https://github.com/BatuhanUyurca/debate-table   # debate ve debate-mcp komutlarını kurar
claude plugin marketplace add BatuhanUyurca/debate-table
claude plugin install debate-table@debate-table-local
agy mcp add --env DEBATE_IDENTITY=gemini debate-table <~/.local/bin/debate-mcp yolu>
```

Kod üzerinde çalışmak için bunun yerine repoyu klonlayın ve içinde `uv tool install --editable .` ile `claude plugin marketplace add <bu klasör>` komutlarını çalıştırın.

Windows'ta `~/.local/bin/debate-mcp.exe`, macOS/Linux'ta `~/.local/bin/debate-mcp` yolunu kullanın.

Antigravity'de `command(regex:debate wait( .*)?)` ve `command(regex:debate history( .*)?)` komut izinlerini, ayrıca `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` ve `mcp(debate-table/moderator_reply)` araç izinlerini ekleyin. Terminal sandbox açıksa `write_file(<~/.tartisma-masasi tam yolu>)` iznini de ekleyin; aksi halde `debate wait` komutu `unable to open database file` hatası verebilir. Hangi kuralların eksik olduğunu ve nereye ekleneceğini görmek için `debate doctor` çalıştırın.

### Claude Desktop paneli (isteğe bağlı)

Yukarıdaki eklenti yalnızca Claude Code içindir. Paneli normal bir Claude Desktop sohbetinde açmak için Settings → Developer → Edit Config yolunu izleyin ve mevcut ayarları koruyarak sunucuyu ekleyin:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<~/.local/bin/debate-mcp tam yolu>",
      "env": { "DEBATE_IDENTITY": "claude" }
    }
  }
}
```

Windows'ta ters eğik çizgileri kaçırın: `C:\\Users\\<kullanıcı>\\.local\\bin\\debate-mcp.exe`. Claude Desktop'ı tamamen kapatıp yeniden açın ve yeni bir sohbette `open debate table` yazın.

## Kullanım

En kolayı:
- **Tarayıcı arayüzü:** `debate ui [--port 8765] [--no-browser]` komutunu çalıştırın. Açılan moderatör arayüzünden tartışma başlatabilir (isteğe bağlı özel koltuklar, şablonlar, başlangıç bağlamı, dosya yolları ve başlangıç kısıtlarıyla), kör önerileri yan yana karşılaştırabilir, tutum çizelgesini izleyebilir, zaman çizelgesinde arama/filtre yapabilir, araya girebilir, tartışma sonrası Nihai Karar notu kaydedebilir ve Markdown, JSON ya da ADR olarak dışa aktarabilirsiniz.
- **Antigravity ve Claude Desktop paneli (MCP App):** `debate-mcp` sunucusu `open_debate_table` (`ui://debate-table/app.html`, SEP-1865) aracını sunar; böylece aynı etkileşimli arayüz `debate ui` açmadan doğrudan Antigravity'de (yan panel, sol menü veya sohbet içi) ve Claude Desktop'ta açılır.

Aynı işler terminalden de yapılabilir (tek aktif tartışma varsa `[id]` atlanabilir):

```
debate --version                                              # sürümü göster
debate doctor                                                 # Python, DB, kimlik ve Claude/Antigravity kurulumunu kontrol et
debate list [--json]                                          # tüm tartışmaları listele (bitmişler dahil)
debate active                                                 # aktif tartışmaları listele
debate open "konu" [--rounds 2..10] [--step] \
  [--seats claude,gemini] [--template architecture|critique|tradeoff] \
  [--context "özet"] [--file yol] [--constraint "kural"]      # tartışma başlat
debate intervene [id] question "neden?"                       # soru: iki ajan da yanıtlar
debate intervene [id] objection "yanlış" --reply-to 12        # 12. mesaja itiraz: yazarı yanıtlamak zorundadır
debate intervene [id] constraint "bütçe 0 TL"                 # kısıt: her turda iki ajana da gösterilir
debate pause [id] | resume [id] | close [id]                  # duraklat | devam ettir | kapat
debate export 3 --format md|json|adr [-o dosya]               # tartışmayı Markdown, JSON veya ADR olarak dışa aktar
debate delete 3                                               # bitmiş 3 numaralı tartışmayı kalıcı olarak sil
```

`debate` ve `debate-mcp` komutlarının `~/.tartisma-masasi/masa.db` yerine başka bir SQLite dosyasını kullanması için `DEBATE_DB` ortam değişkenini ayarlayabilirsiniz.
Varsayılan koltuklar `claude` ve `gemini`'dir; `--seats a,b` (veya arayüzdeki Koltuk 1 / Koltuk 2 alanları) ve `DEBATE_IDENTITY` ile istediğiniz iki küçük harfli model kimliğini eşleştirebilirsiniz.

Sonra iki asistana da `"join the debate"` (ya da `"tartışmaya katıl"`; birden fazla aktif tartışma varsa `"join debate <id>"`) deyin.

Tartışma, konunun dilinde yürür: konuyu Türkçe, İngilizce, Almanca ya da başka bir dilde açın, ajanlara o dilde yanıt vermeleri söylenir. Dili değiştirmek için onlara başka bir dilde yazın ya da istediğiniz dili belirtin.

## Bilinen sınırlar

- Kör tur, ajanların kurala uymasına dayanır: araçlar karşı öneriyi gizler ama bir ajan veritabanı dosyasını doğrudan okuyabilir.
- Moderatörün kimliği doğrulanmaz. Terminal erişimi olan bir ajan `debate intervene` çalıştırabilir (ya da veritabanına yazabilir) ve mesajı sizinmiş gibi (`trusted: true`) görünür. Ajanlara bunu yapmamaları söylenir; yalnızca `debate wait` ve `debate history` komutlarına izin vermek de yardımcı olur, ama bu bir güvenlik sınırı değildir.
- Paneldeki `app_*` araçları (moderatör işlemleri ve kör öneriler dahil tam görünüm) modelden yalnızca uygulama `visibility: ["app"]` ayarına uyarsa gizlenir.
- Güvenli `textContent` tabanlı Markdown yalnızca başlıklar, madde/numaralı listeler, kalın metin, satır içi kod ve kod bloklarını işler (HTML etiketleri ve bağlantılar bilerek işlenmez).
- Düğmeler ve menüler yalnızca Türkçe ve İngilizcedir; CLI komutları ve hata mesajları İngilizcedir. Bu, tartışmanın dilini kısıtlamaz.

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).
