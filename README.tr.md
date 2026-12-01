# Tartışma Masası (plugin)

[English](README.md)

Claude ve Gemini (Antigravity) aynı konuya önce birbirini görmeden öneri verir, sonra tartışıp uzlaşır.
Kullanıcı süreci canlı izler ve araya girebilir.

Durum: geliştirme aşamasında. Kararlar için [`docs/DECISIONS.md`](docs/DECISIONS.md) dosyasına bakın (İngilizce).

## Kurulum (yerel)

```
uv tool install --editable .                       # masa ve masa-mcp komutları
claude plugin marketplace add <bu klasör>
claude plugin install tartisma-masasi@tartisma-masasi-yerel
agy mcp add --env MASA_KIMLIK=gemini tartisma-masasi <~/.local/bin/masa-mcp.exe>
```

Antigravity'de `command(masa bekle*)` ve `command(masa gecmis*)` izinlerini ekleyin.

## Kullanım

En kolayı: `masa ui` (tarayıcıda moderatör arayüzü açılır; tartışma açma, araya girme, duraklatma).
Aynı işler terminalden de yapılabilir:

```
masa ac "konu" [--adim]        # tartışma aç (--adim: her turdan sonra duraklat)
masa araya soru "neden?"       # ikisi de yanıtlar
masa araya itiraz "yanlış" --reply-to 12
masa araya kisit "bütçe 0 TL"
masa duraklat | devam | kapat
```

Sonra iki asistana da "tartışmaya katıl" deyin.

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).
