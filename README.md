# Ankara Etkinlik Takip

Ankara'daki tiyatro, opera/bale, konser, sinema ve diğer etkinlikleri birkaç kaynaktan toplayıp
tek, filtrelenebilir bir HTML sayfasında gösterir.

**Canlı sayfa:** https://yasinkalafat.github.io/ankara-etkinlik/

## Yayın: GitHub Actions + GitHub Pages (ücretsiz)

`.github/workflows/publish.yml` her 6 saatte bir (ayrıca `main`'e her push'ta ve elle
"Run workflow" ile) tüm kaynakları tarar ve `web/index.html`'i GitHub Pages'e yayınlar.

- Bazı kaynaklar hata verirse uyarı düşülür, kalanlar yine yayınlanır.
- Hiç etkinlik gelmezse iş başarısız olur ve önceki yayın yerinde kalır.
- Elle çalıştırmak için: `gh workflow run publish.yml`
- Sayfanın yanında makine-okur bir kopya da yayınlanır: `/events.json`.

## Telegram bildirimleri

İki tür mesaj gelir (ayarlar: `notify.yaml`):

- **Günlük özet** — her sabah 09:00'da bugünün etkinlikleri; cuma günleri ek olarak hafta sonu
  (`.github/workflows/notify.yml`). Kategoriye göre süzülebilir.
- **Yeni etkinlik uyarısı** — her taramada, `watch` listesindeki kelime/kategorilere uyan ve önceki
  yayında olmayan etkinlikler (`publish.yml` içindeki adım). Liste boşsa hiç gönderilmez.

### Kurulum (bir kez)

1. Telegram'da **@BotFather**'a `/newbot` yazın, adımları izleyin ve verdiği token'ı alın.
2. Yeni botunuza Telegram'da herhangi bir mesaj gönderin (grupta kullanacaksanız botu gruba ekleyip
   grupta bir mesaj yazın).
3. Chat id'yi öğrenin (token yalnızca bu terminal oturumunda kalır):
   ```bash
   read -rs TELEGRAM_BOT_TOKEN && export TELEGRAM_BOT_TOKEN && .venv/bin/python notify.py chat-id
   ```
4. İkisini repo secret'ı olarak kaydedin (değer sorulduğunda yapıştırın):
   ```bash
   gh secret set TELEGRAM_BOT_TOKEN
   gh secret set TELEGRAM_CHAT_ID
   ```
5. Deneyin: `gh workflow run notify.yml`

Yerelde mesajı göndermeden görmek için:
`python notify.py digest --events web/events.json --dry-run`

## Docker ile çalıştırma

```bash
docker compose up -d --build
open http://localhost:8080
```

- Container açılışta ve her `REFRESH_HOURS` saatte bir (varsayılan 6) tüm aktif kaynakları tarar,
  sayfayı yeniden üretir ve 8000 portundan sunar.
- Host portu varsayılan 8080; değiştirmek için: `HOST_PORT=9000 docker compose up -d`.
- Veritabanı `etkinlik-data` volume'unda tutulur, yeniden başlatmalarda korunur.
- Loglar: `docker compose logs -f` · Durdurma: `docker compose down`
- Saat dilimi `Europe/Istanbul` (bugün/hafta sonu filtreleri buna göre).

## Yerel kurulum (Docker'sız)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Kullanım

```bash
.venv/bin/python run.py              # tüm aktif kaynakları tara, web/index.html üret
.venv/bin/python run.py --no-fetch   # yalnızca sayfayı yeniden üret
.venv/bin/python -m scrapers.devtiyatro   # tek bir kaynağı dene
open web/index.html
```

## Kaynaklar

Tam envanter ve her sitenin veri biçimi: `sources.yaml`. Şu an aktif olanlar:

| Kaynak | Yöntem |
|---|---|
| Devlet Tiyatroları | JSON API (`/api/v1/program/schedule`) |
| Ankara Devlet Opera ve Balesi | JSON API (`apimain.operabale.gov.tr`) |
| Biletinial (tiyatro, müzik, opera-bale, sinema, etkinlik) | HTML kartları |

Yeni kaynak eklemek: `scrapers/<id>.py` içinde `fetch() -> list[Event]` yaz, `sources.yaml`'da
`status: active` yap.

## Tekilleştirme

- Kaynak içinde her seans `uid` (başlık + tarih/saat + mekân) ile tekildir.
- Aynı etkinlik hem resmî kaynakta hem Biletinial'de varsa (başlık + gün eşleşmesi) resmî kayıt
  gösterilir, Biletinial'in fiyatı ona eklenir.

## Günlük otomatik çalıştırma — Docker'sız kullanımda (cron örneği)

```
0 7 * * * cd ~/github/ankara-etkinlik && .venv/bin/python run.py >> data/run.log 2>&1
```
