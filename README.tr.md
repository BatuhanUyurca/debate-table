# Tartışma Masası (plugin)

[English](README.md)

Claude ve Gemini (Antigravity) aynı konuya önce birbirini görmeden öneri verir, sonra tartışıp uzlaşır.
Kullanıcı süreci canlı izler ve araya girebilir.

Durum: geliştirme aşamasında. Kararlar için [`docs/DECISIONS.md`](docs/DECISIONS.md) dosyasına bakın (İngilizce).

## Kurulum (yerel)

```
uv tool install --editable .                       # debate ve debate-mcp komutları
claude plugin marketplace add <bu klasör>
claude plugin install debate-table@debate-table-local
agy mcp add --env DEBATE_IDENTITY=gemini debate-table <~/.local/bin/debate-mcp.exe>
```

Antigravity'de `command(debate wait*)` ve `command(debate history*)` komut izinlerini, ayrıca `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` ve `mcp(debate-table/moderator_reply)` araç izinlerini ekleyin.

Kör tur, ajanların kurala uymasına dayanır: araçlar karşı öneriyi gizler ama bir ajan veritabanı dosyasını doğrudan okuyabilir.

## Kullanım

En kolayı: `debate ui` (tarayıcıda moderatör arayüzü açılır; tartışma açma, araya girme, duraklatma).
Aynı işler terminalden de yapılabilir:

```
debate open "konu" [--step]      # tartışma aç (--step: her turdan sonra duraklat)
debate intervene question "neden?"       # ikisi de yanıtlar
debate intervene objection "yanlış" --reply-to 12
debate intervene constraint "bütçe 0 TL"
debate pause | resume | close
debate delete 3                  # bitmiş 3 numaralı tartışmayı kalıcı olarak sil
```

Sonra iki asistana da "join the debate" (ya da "tartışmaya katıl") deyin.

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).
