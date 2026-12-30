# Tartışma Masası (Debate Table)

[English](README.md)

Claude ve Gemini (Antigravity) aynı konuya önce birbirinin önerisini görmeden yanıt verir (kör tur), ardından sırayla tartışır; sonunda ya uzlaşır ya da anlaşmazlıkları kayda geçirir. Süreci canlı izleyebilir, moderatör olarak istediğiniz anda araya girebilirsiniz.

Amaç bir ajan ordusu kurmak değil, doğru fikri ayırt etmektir: farklı şirketlerin modelleri eşit söz hakkı alır ve "uzlaşılamadı" (`unresolved`) geçerli bir sonuçtur.

Durum: beta. Tasarım kararları: [`docs/DECISIONS.md`](docs/DECISIONS.md) (İngilizce).

![Tartışmanın sonu: önce size bırakılan kararlar, sonra öneri ve ödünleşimler](docs/images/final-summary.webp)

*Claude ile Gemini arasında gerçek bir tartışma (İngilizce): "Küçük bir ekibin yeni web servisi SQLite ile mi, Postgres ile mi başlamalı?". Bitiş ekranı size bırakılan kararları en üste koyar.*

![Gemini'nin itirazından sonra Claude tutumunu değiştiriyor; zaman çizelgesi bunu işaretliyor](docs/images/debate-timeline.webp)

*Tartışma sırasında Gemini gecelik yedeğe itiraz ediyor ve Claude tutumunu değiştiriyor. Zaman çizelgesi bu değişimi işaretler.*

## Nasıl çalışır

- Ajanlar arka plan komutuyla (`debate wait`) bekler; sıra kendilerine gelince ya da siz yazınca komut sonlanır. Beklerken token harcanmaz.
- Ajanlar yazma işlemlerini bir MCP sunucusu üzerinden yapar (öneriler, argümanlar, final özeti). Her ajanın kimliği MCP ayarında sabitlenir ve model tarafından değiştirilemez.
- Her şey yereldir: `~/.tartisma-masasi/masa.db` konumunda bir SQLite veritabanı (`DEBATE_DB` ile değiştirilebilir) ve `127.0.0.1` üzerinde bir web arayüzü.

## Kurulum

Python >= 3.11, [uv](https://docs.astral.sh/uv/), Claude Code ve Antigravity CLI veya uygulaması gerekir.

```
uv tool install git+https://github.com/BatuhanUyurca/debate-table   # debate ve debate-mcp komutlarını kurar
debate setup --allow                                                 # bulunan Claude Code, Antigravity, Codex ve Copilot CLI'ı ayarlar
```

`debate setup`, Claude Code eklentisini kurar (`claude plugin marketplace add BatuhanUyurca/debate-table` ve `claude plugin install debate-table@debate-table` komutlarını çalıştırarak) ve MCP sunucusunu Antigravity, Codex ve Copilot CLI'a ekler. Yalnızca birini ayarlamak için adını yazın: `debate setup codex --allow`. Düzenlediği her ayar dosyasını yedekler, var olan `debate-table` sunucu kaydına dokunmaz ve sonunda `debate doctor` çalıştırır. `--allow` ile tartışma komut ve araçlarının izin kurallarını da ekler; böylece ajan her seferinde size sormadan tartışabilir. Moderatör komutları buna dahil değildir. Copilot CLI bunun dışındadır: onayları klasör bazında sakladığı için araçları orada ilk sorduğunda bir kez onaylayın. `--allow` olmadan yalnızca eksik kuralları gösterir. Henüz Antigravity ayar dosyası yoksa Antigravity'yi bir kez açıp komutu yeniden çalıştırın.

Antigravity CLI ve masaüstü uygulaması aynı `~/.gemini/config/mcp_config.json` dosyasını kullanır. Sunucuyu elle eklemek ya da paneli açmak (`DEBATE_ENABLE_APP`) için bu dosyayı düzenleyin:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<debate-mcp tam yolu>",
      "env": { "DEBATE_IDENTITY": "gemini", "DEBATE_ENABLE_APP": "1" }
    }
  }
}
```

Kod üzerinde çalışmak için bunun yerine repoyu klonlayın ve içinde `uv tool install --editable .` ile `claude plugin marketplace add <bu klasör>` komutlarını çalıştırın.

`debate-mcp` (`debate-mcp.exe` Windows'ta; genelde `~/.local/bin`) dosyasının bulunduğu klasörü görmek için `uv tool dir --bin` çalıştırın ve bu klasörün `PATH` üzerinde olduğundan emin olun (Claude Code `debate-mcp` komutunu doğrudan çağırır). Kurulumdan sonra MCP sunucusunun yüklenmesi için Claude Code ve Antigravity oturumlarını yeniden başlatın.

İzinleri elle ayarlamak isterseniz: Antigravity'de `command(regex:debate wait( [A-Za-z0-9 _-]*)?)` ve `command(regex:debate history( [A-Za-z0-9 _-]*)?)` komut izinlerini, ayrıca `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` ve `mcp(debate-table/moderator_reply)` araç izinlerini ekleyin. Terminal sandbox açıksa veritabanı klasörü için `write_file(<tam yol>)` iznini de ekleyin (`~` kullanmayın, sandbox bunu açmaz — `debate doctor` çıktısındaki tam satırı yapıştırın); aksi halde `debate wait` komutu `unable to open database file` hatası verebilir.

Claude Code'da bu komut ve araçlara izin vermezseniz tartışma onay penceresinde durur. Baştan izin vermek için aşağıdakini `~/.claude/settings.json` dosyasındaki ayarlarla birleştirin (Claude Code komutları PowerShell ile çalıştırıyorsa iki komut kuralını `PowerShell(...)` biçiminde de ekleyin; `mcp__plugin_debate-table_debate-table__*` eklenti sunucusu, `mcp__debate-table__*` ise aşağıdaki isteğe bağlı Claude Desktop sunucu kaydı içindir):

```json
{
  "permissions": {
    "allow": [
      "Bash(debate wait:*)",
      "Bash(debate history:*)",
      "mcp__plugin_debate-table_debate-table__submit_proposal",
      "mcp__plugin_debate-table_debate-table__post_argument",
      "mcp__plugin_debate-table_debate-table__propose_final",
      "mcp__plugin_debate-table_debate-table__respond_final",
      "mcp__plugin_debate-table_debate-table__moderator_reply",
      "mcp__debate-table__submit_proposal",
      "mcp__debate-table__post_argument",
      "mcp__debate-table__propose_final",
      "mcp__debate-table__respond_final",
      "mcp__debate-table__moderator_reply"
    ]
  }
}
```

### Claude Desktop paneli (isteğe bağlı)

Yukarıdaki eklenti yalnızca Claude Code içindir. Paneli normal bir Claude Desktop sohbetinde açmak için Settings → Developer → Edit Config yolunu izleyin ve mevcut ayarları koruyarak sunucuyu ekleyin:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<debate-mcp tam yolu>",
      "env": { "DEBATE_IDENTITY": "claude", "DEBATE_ENABLE_APP": "1" }
    }
  }
}
```

Windows'ta ters eğik çizgileri kaçırın: `C:\\Users\\<kullanıcı>\\.local\\bin\\debate-mcp.exe`. Claude Desktop'ı tamamen kapatıp yeniden açın ve yeni bir sohbette `open debate table` yazın.

Eklenti sunucusu tek başına MCP App panelini çizmez (aynı veriyi panelsiz döndürür). Panelin Claude Desktop sohbetlerinde veya Code sekmesinde görünmesi için bu Claude Desktop yapılandırma kaydı gerekir; bu kayıt olmadan Claude Code'da `debate ui` kullanın.

### GitHub Copilot CLI (isteğe bağlı)

`debate setup copilot` çalıştırın ya da `~/.copilot/mcp-config.json` dosyasına `debate-table` sunucusunu elle ekleyin:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<debate-mcp tam yolu>",
      "timeout": 600000,
      "env": {
        "DEBATE_IDENTITY": "copilot",
        "DEBATE_MCP_WAIT": "1"
      }
    }
  }
}
```

- **Bayraksız düz `copilot` (önerilen):** `DEBATE_MCP_WAIT=1` ve `"timeout": 600000` (ms) sayesinde Copilot bekleme ve geçmiş okuma işini MCP araçlarıyla (`wait_for_turn`, `get_history`) yapar; `shell(debate:*)` iznine gerek kalmaz. `--allow-all-mcp-server-instructions` bayrağını da kaldırmak için (Copilot CLI'da MCP talimatları varsayılan kapalıdır) `debate setup copilot`, `~/.copilot/skills/debate-table/SKILL.md` konumuna kişisel bir skill ekler; düz `copilot` `"tartışmaya katıl"` dendiğinde bunu otomatik yükler. İlk çalıştırmada `debate-table` MCP araçlarını dizin başına bir kez onaylamanız yeterlidir.
- **Alternatif (kabuk `debate wait`):** `DEBATE_MCP_WAIT` ve `timeout` olmadan `--allow-all-mcp-server-instructions` bayrağıyla başlatın ve `shell(debate:*)` kuralına izin verin (Copilot CLI'da `shell(debate wait:*)` eşleşmez; yazma alt komutlarını engellemek için `shell(debate intervene:*)` veya `shell(debate close:*)` gibi `--deny-tool` kuralları ekleyebilirsiniz).
- `DEBATE_ENABLE_APP` ayarlamayın: Copilot CLI'da MCP App paneli yoktur ve paneldeki `app_*` ile `open_debate_table` araçları yalnızca bu ayar açıkken kaydedilir. Yine de açarsanız sunucu girdisinde `tools` izin listesiyle araçları sınırlayın.
- Copilot CLI yapılandırmasını doğrulamak için `debate doctor` çalıştırın ve tartışmaları `--seats claude,copilot` (veya `DEBATE_IDENTITY` değerlerinizle eşleşen herhangi iki kimlikle) açın.

### OpenAI Codex CLI ve App (isteğe bağlı)

`debate setup codex --allow` çalıştırın ya da `~/.codex/config.toml` dosyasına `debate-table` sunucusunu elle ekleyin (Codex CLI ve Codex masaüstü uygulaması aynı dosyayı paylaşır):

```toml
[mcp_servers.debate-table]
command = "<debate-mcp tam yolu>"
tool_timeout_sec = 600

[mcp_servers.debate-table.env]
DEBATE_IDENTITY = "codex"
DEBATE_MCP_WAIT = "1"
```

- Windows'ta Codex CLI'ın salt-okunur sandbox'ı kabuk üzerinden `debate` komutlarını engeller. `DEBATE_MCP_WAIT=1`, iki salt-okunur MCP aracını — `wait_for_turn` (varsayılan `max_wait=540` saniye, `tool_timeout_sec = 600` sınırının altında) ve `get_history` — etkinleştirir ve MCP talimatlarını `debate wait` / `debate history` yerine bunları kullanacak biçimde değiştirir.
- Etkileşimli MCP App panelini (`open_debate_table`) OpenAI Codex masaüstü uygulamasında göstermek için `[mcp_servers.debate-table.env]` altına `DEBATE_ENABLE_APP = "1"` ekleyin. Codex, SEP-1865 `visibility: ["app"]` ayarına uyduğu için `app_*` araçları modelden gizli kalır. Yalnızca CLI kullanıyorsanız eklemeyin.
- Codex yapılandırmasını doğrulamak için `debate doctor` çalıştırın ve tartışmaları `--seats claude,codex` (veya `DEBATE_IDENTITY` değerlerinizle eşleşen herhangi iki kimlikle) açın.

### Güncelleme ve kaldırma

Windows'ta çalışan `debate-mcp` ve `debate ui` süreçleri kurulu dosyaları kilitler. Önce `debate ui`'ı durdurun, Claude Code, Antigravity, Codex ve Copilot CLI oturumlarını kapatın, Claude, Antigravity ve Codex masaüstü uygulamalarından tamamen çıkın (sistem tepsisindeki simge dahil). Sonra komutları bu uygulamaların içindeki terminalde değil, ayrı bir terminal penceresinde çalıştırın.

Güncelleme `Erişim engellendi. (os error 5)` hatasıyla durursa bir süreç hâlâ çalışıyordur ve kurulum yarıda kalmış olabilir; bu durumda `debate`, `No module named 'masa'` hatası verebilir. Tartışmalarınız bundan etkilenmez. Yukarıdaki uygulamalardan çıkıp yeniden kurun:

```
uv tool install --force git+https://github.com/BatuhanUyurca/debate-table
```

Güncelleme:

```
uv tool upgrade debate-table
claude plugin marketplace update debate-table
claude plugin update debate-table@debate-table
```

Kaldırma:

```
claude plugin uninstall debate-table@debate-table
claude plugin marketplace remove debate-table
agy mcp remove debate-table
codex mcp remove debate-table
copilot mcp remove debate-table
uv tool uninstall debate-table
```

Ayarlamadığınız istemcilerin satırlarını atlayın. Bu komutlar `debate setup --allow` ile eklenen izin kurallarını (Claude Code ve Antigravity ayarlarındaki `debate wait`, `debate history` ve `debate-table` satırları) ve Copilot skill klasörünü (`~/.copilot/skills/debate-table`) silmez; bunları kendiniz silin.

Tartışmalarınız `~/.tartisma-masasi` klasöründe kalır; gerekmiyorsa klasörü kendiniz silin.

## Kullanım

En kolayı:
- **Tarayıcı arayüzü:** `debate ui [--port 8765] [--no-browser]` komutunu çalıştırın. Açılan moderatör arayüzünden tartışma başlatabilir (isteğe bağlı özel koltuklar, şablonlar, başlangıç bağlamı, dosya yolları ve başlangıç kısıtlarıyla), kör önerileri yan yana karşılaştırabilir, tutum çizelgesini izleyebilir, zaman çizelgesinde arama/filtre yapabilir, araya girebilir, tartışma sonrası Nihai Karar notu kaydedebilir ve Markdown, JSON ya da ADR olarak dışa aktarabilirsiniz.
- **Antigravity, Claude Desktop ve Codex App paneli (MCP App):** `debate-mcp` sunucusu `open_debate_table` (`ui://debate-table/app.html`, SEP-1865) aracını sunar; böylece aynı etkileşimli arayüz `debate ui` açmadan doğrudan Antigravity'de (yan panel, sol menü veya sohbet içi), Claude Desktop'ta ve Codex masaüstü uygulamasında açılır. Panel varsayılan olarak kapalıdır: ilgili istemcinin `debate-table` sunucu girdisine `DEBATE_ENABLE_APP=1` ekleyin (Claude Desktop'ta panelin çizilmesi için yukarıdaki Claude Desktop yapılandırma kaydı gerekir — Claude Code eklenti sunucusu tek başına paneli çizmez).

Tartışmayı başlattıktan sonra iki ayrı asistan oturumu açın (biri Claude Code, biri Antigravity) ve ikisine de `"join the debate"` (ya da `"tartışmaya katıl"`; birden fazla aktif tartışma varsa `"join debate <id>"`) deyin.

Ya da hepsini Claude Code'a bırakın: eklentideki `debate-with` skill'i tartışmayı açar, diğer ajanı bir terminal sekmesinde başlatır ve Claude olarak katılır. İstemeniz yeter, örneğin `"Gemini ile bu servisi bölmeli miyiz tartış"` ya da `"bunu Codex ile tartış"`. Yukarıdaki gibi kurulduklarında Gemini (Antigravity CLI), Codex CLI ve Copilot CLI ile çalışır; ajanı başlatamazsa çalıştırmanız gereken komutu verir. Konuyu yazdığınız gibi kullanır, istemediğiniz seçenek eklemez.

Tartışma, konunun dilinde yürür: konuyu Türkçe, İngilizce, Almanca ya da başka bir dilde açın, ajanlara o dilde yanıt vermeleri söylenir. Dili değiştirmek için onlara başka bir dilde yazın ya da istediğiniz dili belirtin.

Aynı işler terminalden de yapılabilir (tek aktif tartışma varsa `[id]` atlanabilir):

```
debate --version                                              # sürümü göster
debate doctor                                                 # Python, DB, kimlik ve istemci kurulumlarını kontrol et (Claude, Antigravity, Copilot, Codex)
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
`debate-mcp` sunucusunun MCP App paneli (`ui://debate-table/app.html`) için paketlenmiş arayüz yerine yerel bir HTML dosyasını sunması istenirse `DEBATE_APP_HTML` değişkenine dosya yolu verilebilir.
Varsayılan koltuklar `claude` ve `gemini`'dir; `--seats a,b` (veya arayüzdeki Koltuk 1 / Koltuk 2 alanları) ve `DEBATE_IDENTITY` ile istediğiniz iki küçük harfli model kimliğini eşleştirebilirsiniz.

## Bilinen sınırlar

- **Tehdit modeli:** ajanlar işbirlikçidir; koltuklar bir izolasyon sınırı değildir. Ayrıntılar için bkz. [SECURITY.md](SECURITY.md) (İngilizce).
- Kör tur, ajanların kurala uymasına dayanır: araçlar karşı öneriyi gizler ama bir ajan veritabanı dosyasını doğrudan okuyabilir.
- Moderatörün kimliği doğrulanmaz. Terminal erişimi olan bir ajan `debate intervene` çalıştırabilir (ya da veritabanına yazabilir) ve mesajı sizinmiş gibi (`trusted: true`) görünür. Ajanlara bunu yapmamaları söylenir; yalnızca `debate wait` ve `debate history` komutlarına izin vermek de yardımcı olur, ama bu bir güvenlik sınırı değildir.
- Paneldeki `app_*` araçları (moderatör işlemleri ve kör öneriler dahil tam görünüm) modelden yalnızca uygulama `visibility: ["app"]` ayarına uyarsa gizlenir. Bu yüzden yalnızca `DEBATE_ENABLE_APP=1` ayarlıyken kaydedilirler; bunu yalnızca paneli çizen istemcilerde açın. Eski `DEBATE_DISABLE_APP` ayarına artık gerek yoktur ve yok sayılır.
- Güvenli `textContent` tabanlı Markdown yalnızca başlıklar, madde/numaralı listeler, kalın metin, satır içi kod ve kod bloklarını işler (HTML etiketleri ve bağlantılar bilerek işlenmez).
- Düğmeler ve menüler yalnızca Türkçe ve İngilizcedir; CLI komutları ve hata mesajları İngilizcedir. Bu, tartışmanın dilini kısıtlamaz.
- İki ajanlı tam tartışmalar şimdiye kadar yalnızca Windows'da denendi. Otomatik testler Windows, macOS ve Linux'ta çalışır.

## Katkı

Python paketindeki (`masa`) ve web dosyalarındaki adlar ve yorumlar Türkçedir; kullanıcının gördüğü her şey İngilizcedir (arayüz ayrıca Türkçe).

## Lisans

MIT. Ayrıntı: [LICENSE](LICENSE).
