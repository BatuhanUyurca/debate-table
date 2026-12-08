# Tartışma Masası (Debate Table)

[English](README.md)

Claude ve Gemini (Antigravity) aynı konuya önce birbirinin önerisini görmeden yanıt verir (kör tur), ardından sırayla tartışır; sonunda ya uzlaşır ya da anlaşmazlıkları kayda geçirir. Süreci canlı izleyebilir, moderatör olarak istediğiniz anda araya girebilirsiniz.

Amaç bir ajan ordusu kurmak değil, doğru fikri ayırt etmektir: farklı şirketlerin modelleri eşit söz hakkı alır ve "uzlaşılamadı" (`unresolved`) geçerli bir sonuçtur.

Durum: erken geliştirme aşamasında. Tasarım kararları: [`docs/DECISIONS.md`](docs/DECISIONS.md) (İngilizce).

## Nasıl çalışır

- Ajanlar arka plan komutuyla (`debate wait`) bekler; sıra kendilerine gelince ya da siz yazınca komut sonlanır. Beklerken token harcanmaz.
- Ajanlar yazma işlemlerini bir MCP sunucusu üzerinden yapar (öneriler, argümanlar, final özeti). Her ajanın kimliği MCP ayarında sabitlenir ve model tarafından değiştirilemez.
- Her şey yereldir: `~/.tartisma-masasi/masa.db` konumunda bir SQLite veritabanı (`DEBATE_DB` ile değiştirilebilir) ve `127.0.0.1` üzerinde bir web arayüzü.

## Kurulum (yerel)

Python >= 3.11, [uv](https://docs.astral.sh/uv/), Claude Code ve Antigravity CLI veya uygulaması gerekir.

```
uv tool install --editable .                       # debate ve debate-mcp komutlarını kurar
claude plugin marketplace add <bu klasör>
claude plugin install debate-table@debate-table-local
agy mcp add --env DEBATE_IDENTITY=gemini debate-table <~/.local/bin/debate-mcp yolu>
```

Windows'ta `~/.local/bin/debate-mcp.exe`, macOS/Linux'ta `~/.local/bin/debate-mcp` yolunu kullanın.

Antigravity'de `command(debate wait*)` ve `command(debate history*)` komut izinlerini, ayrıca `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` ve `mcp(debate-table/moderator_reply)` araç izinlerini ekleyin.

## Kullanım

En kolayı: `debate ui [--port 8765] [--no-browser]` komutunu çalıştırın. Tarayıcıda açılan moderatör arayüzünden tartışma başlatabilir, kör önerileri yan yana karşılaştırabilir, araya girebilir ve tartışmayı duraklatıp devam ettirebilir ya da kapatabilirsiniz.

Aynı işler terminalden de yapılabilir (tek aktif tartışma varsa `[id]` atlanabilir):

```
debate active                                                 # aktif tartışmaları listele
debate open "konu" [--rounds 2..10] [--step]                  # tartışma başlat (varsayılan 4 tur; --step her turdan sonra duraklatır)
debate intervene [id] question "neden?"                       # soru: iki ajan da yanıtlar
debate intervene [id] objection "yanlış" --reply-to 12        # 12. mesaja itiraz: yazarı yanıtlamak zorundadır
debate intervene [id] constraint "bütçe 0 TL"                 # kısıt: her turda iki ajana da gösterilir
debate pause [id] | resume [id] | close [id]                  # duraklat | devam ettir | kapat
debate delete 3                                               # bitmiş 3 numaralı tartışmayı kalıcı olarak sil
```

`debate` ve `debate-mcp` komutlarının `~/.tartisma-masasi/masa.db` yerine başka bir SQLite dosyasını kullanması için `DEBATE_DB` ortam değişkenini ayarlayabilirsiniz.

Sonra iki asistana da `"join the debate"` (ya da `"tartışmaya katıl"`; birden fazla aktif tartışma varsa `"join debate <id>"`) deyin.

## Bilinen sınırlar

- Kör tur, ajanların kurala uymasına dayanır: araçlar karşı öneriyi gizler ama bir ajan veritabanı dosyasını doğrudan okuyabilir.
- Ajan mesajlarındaki Markdown içeriğinden yalnızca başlıklar, listeler, kalın metin ve satır içi kod işlenir.
- Ajan talimatları ve bazı hata mesajları Türkçedir.

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).
