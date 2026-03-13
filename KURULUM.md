# iDATA Italia Vize Randevu Botu - Kurulum ve Kullanım Rehberi

## Bot Ne Yapar?

Bu bot, iDATA üzerinden İtalya Schengen vizesi randevusu için:
1. Belirtilen aralıklarla (varsayılan: 2 dk) müsait randevu slotlarını kontrol eder
2. Müsait slot bulunduğunda Telegram'dan bildirim gönderir
3. Otomatik olarak formu doldurur ve randevuyu alır
4. Sonucu (başarı/hata) ekran görüntüsüyle Telegram'a bildirir

**Desteklenen Ofisler:** İstanbul (Altunizade, Gayrettepe), Bursa, Ankara, İzmir, Antalya, Gaziantep, Edirne

---

## Ön Gereksinimler

- **Python 3.10+** (3.12 önerilir)
- **Google Chrome** veya **Chromium** (Playwright otomatik indirir)
- **Telegram hesabı** (bildirim için)
- **2Captcha hesabı** (CAPTCHA çözümü için, ~$3/1000 çözüm)

---

## Adım 1: Projeyi İndir

```bash
git clone https://github.com/absurdadam/schengen-visa-appointment-bot-v1.git
cd schengen-visa-appointment-bot-v1
```

## Adım 2: Python Ortamını Kur

```bash
# Sanal ortam oluştur
python3 -m venv venv

# Aktifleştir
# Linux/macOS:
source venv/bin/activate
# Windows:
# venv\Scripts\activate

# Bağımlılıkları yükle
pip install -r requirements.txt

# Playwright tarayıcısını indir
playwright install chromium
```

## Adım 3: Telegram Bot Oluştur

1. Telegram'da **@BotFather**'a git
2. `/newbot` komutunu gönder
3. Bot adı ve kullanıcı adı belirle
4. BotFather'ın verdiği **token**'ı kaydet (örn: `123456789:ABCdef...`)
5. Chat ID'ni bulmak için:
   - Oluşturduğun bota bir mesaj gönder
   - Tarayıcıda şu URL'yi aç: `https://api.telegram.org/bot<TOKEN>/getUpdates`
   - JSON'da `"chat":{"id": 123456789}` kısmındaki sayıyı kaydet

## Adım 4: 2Captcha Hesabı Aç

1. https://2captcha.com adresine git ve kayıt ol
2. Hesabına bakiye yükle (minimum $3)
3. Dashboard'dan **API Key**'i kopyala

## Adım 5: Konfigürasyon (.env)

```bash
cp .env.example .env
```

`.env` dosyasını düzenle ve bilgilerini gir:

```env
# iDATA Giriş Bilgilerin
IDATA_EMAIL=senin-email@example.com
IDATA_PASSWORD=senin-sifren
IDATA_OFFICES=istanbul-altunizade,bursa
IDATA_VISA_TYPE=schengen

# Kişisel Bilgilerin (form doldurma için)
FULL_NAME=Ad Soyad
PASSPORT_NUMBER=U12345678
BIRTH_DATE=1990-01-15
PHONE_NUMBER=+905551234567
NATIONALITY=Turkish
PERSONAL_EMAIL=senin-email@example.com

# Telegram (Adım 3'ten aldığın bilgiler)
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=123456789

# 2Captcha (Adım 4'ten aldığın API key)
CAPTCHA_SERVICE=2captcha
CAPTCHA_API_KEY=senin-2captcha-api-keyin

# Bot Ayarları
CHECK_INTERVAL_SECONDS=120    # Kaç saniyede bir kontrol (120 = 2 dk)
HEADLESS=false                # İlk test için false yap (tarayıcıyı görmek için)
PREFERRED_DATES=2026-04,2026-05  # İstediğin tarih aralığı (boş bırakırsan hepsini dener)
MAX_RETRIES=3
SCREENSHOT_ON_ERROR=true
```

## Adım 6: Botu Çalıştır

### Yerel Çalıştırma (Önerilen - İlk Test)

```bash
# Sanal ortamın aktif olduğundan emin ol
source venv/bin/activate

# Botu başlat (headful - tarayıcı görünür)
HEADLESS=false python -m bot.main
```

İlk çalıştırmada `HEADLESS=false` yapmanı öneririm - böylece tarayıcıda neler olduğunu görebilirsin.

### Arka Planda Çalıştırma

Her şey çalıştıktan sonra:

```bash
# .env'de HEADLESS=true yap, sonra:
nohup python -m bot.main > /dev/null 2>&1 &

# Logları takip etmek için:
tail -f bot.log
```

### Docker ile Çalıştırma (VPS için ideal)

```bash
# Docker image oluştur ve başlat
docker compose up -d

# Logları gör
docker compose logs -f

# Durdur
docker compose down
```

---

## Kullanım Senaryoları

### Senaryo 1: Kendi Bilgisayarında Çalıştır
- En basit yöntem
- Bilgisayar açık olmalı
- `HEADLESS=false` ile çalıştır, ekranı gözlemle

### Senaryo 2: VPS'te 7/24 Çalıştır (Önerilen)
- Hetzner, DigitalOcean, veya benzeri bir VPS al (~$5/ay)
- Docker ile deploy et
- Bot 7/24 çalışır, randevu bulunca Telegram'dan haber verir

```bash
# VPS'te:
git clone <repo-url>
cd schengen-visa-appointment-bot-v1
cp .env.example .env
nano .env  # Bilgilerini gir
docker compose up -d
```

---

## Sorun Giderme

### "Cloudflare challenge geçilemiyor"
- `CHECK_INTERVAL_SECONDS` değerini artır (300+ dene)
- Residential proxy kullanmayı dene
- VPS IP'ni değiştirmeyi dene

### "Ofis seçilemiyor / Form doldurulamıyor"
- iDATA site yapısı değişmiş olabilir
- `screenshots/` klasöründeki ekran görüntülerini incele
- `bot/idata_scraper.py` dosyasındaki selector'ları güncelle

### "CAPTCHA çözülemiyor"
- 2Captcha bakiyeni kontrol et
- API key'in doğru olduğundan emin ol
- Farklı CAPTCHA tipi olabilir - logları incele

### "Telegram bildirimi gelmiyor"
- Bot token ve chat ID'nin doğru olduğundan emin ol
- Bota Telegram'dan en az bir mesaj gönderdiğinden emin ol

---

## Maliyet

| Kalem | Ücret |
|-------|-------|
| 2Captcha | ~$3 / 1000 CAPTCHA çözümü |
| VPS (opsiyonel) | ~$5-10/ay |
| iDATA koordinasyon ücreti | ~€32.50 (randevu alındığında) |

---

## Önemli Notlar

- Bu bot **kişisel kullanım** içindir
- iDATA'nın kullanım koşullarını ihlal edebilir - riski kendiniz üstlenirsiniz
- Site yapısı değişirse selector'ların güncellenmesi gerekebilir
- Bot'u çok sık çalıştırmak IP engellemesine neden olabilir
- Başarılı randevu sonrası bot otomatik durur
