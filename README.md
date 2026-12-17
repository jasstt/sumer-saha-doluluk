# AGÜ Sümer Kampüsü Spor Asistanı

AGÜ SGN 210 (AI Literacy & Thinking with AI & Working with AI) dersi, Group 16 proje prototipi.

**Canlı uygulama:** https://sumer-saha-doluluk-4fabz49njnbad3tsidwgde.streamlit.app/

Öğrencilerin spor tesisleriyle ilgili sorularını yanıtlayan hibrit bir karar destek asistanı:

1. **Bilgi tabanı (RAG):** Sümer Kampüsü spor tesisleri kullanım kurallarından madde madde parçalar; her yanıt ilgili maddeye atıf yapar.
2. **Deterministik kural motoru** (`rule_engine.py`, `rules.json`): seans saatleri, 90 dakikalık süre, zorunlu ekipman, yasak eşyalar, turnuva aylarında kapalı seanslar. Belgede olmayan konular (misafir kotası, iptal süresi) tahmin edilmez, spor@agu.edu.tr'ye yönlendirilir.
3. **Doluluk tahmini** (`occupancy.py`, `data/forecast.csv`): seçilen gün ve seans için fitness merkezinde beklenen kişi sayısı, sahalarda dolu olma ihtimali.

Asistan rezervasyon yapmaz. Resmi rezervasyon ve kesin müsaitlik: [booked.agu.edu.tr](https://booked.agu.edu.tr).

## Çalıştırma

```bash
pip install -r requirements.txt
streamlit run web_app.py          # web arayüzü
python app.py --demo              # komut satırında örnek sorular
python -m pytest -q               # çevrimdışı testler (API anahtarı gerekmez)
```

Gemini kullanmak için `GEMINI_API_KEY` ortam değişkenini ya da `.streamlit/secrets.toml` dosyasını ayarlayın (bu dosya repoya girmez). Anahtar yoksa asistan çevrimdışı yedek modda çalışır.

GitHub Codespaces'te açınca `.devcontainer` ayarı uygulamayı kendiliğinden başlatır.

## Tesisler ve kurallar

| Tesis | Seanslar | Not |
|---|---|---|
| Fitness merkezi | 10:00–19:00, 6 seans | 35 kişi kapasite |
| Halı saha | 08:30–22:00, 9 seans | En yoğun saha |
| Basketbol / voleybol kortu | 08:30–22:00, 9 seans | Ortak saha: bir seansta yalnızca biri. Voleybol basketboldan yoğun |
| Tenis kortu (ana alan) | 08:30–22:00, 9 seans | Ayrı kort; yurtlarda ikinci bir tenis kortu var (tahmin yok) |

Turnuvalar Ekim ve Nisan aylarında oynanır; bu aylarda ana alandaki sahaların 17:30, 19:00 ve 20:30 seansları kapalıdır. Dönemler, final haftaları ve tatiller AGÜ 2025-26 ve 2026-27 akademik takviminden alınmıştır.

## Doluluk modeli

```bash
pip install -r scripts/requirements-train.txt
python scripts/generate.py   # data/observed.csv, data/future.csv
python scripts/train.py      # data/forecast.csv, data/results.json
```

- **Veri:** henüz gerçek kullanım kaydı toplanmadığı için model, yukarıdaki kurallarla kurulan simülasyon verisiyle eğitildi. Talep büyüklükleri `scripts/config.py` içinde tek yerde ve kaynak etiketiyle (EKIP / AGU_TAKVIM / VARSAYIM) durur. Gerçek kayıtlar geldiğinde aynı kodla yeniden eğitilebilir.
- **Zamana göre ayrım:** eğitim 22.09.2025–27.09.2026, test 28.09.2026–16.12.2026.
- **Girdiler:** tesis, seans, gün, hafta sonu, takvim dönemi, turnuva ayı. Tarih ve gerçekleşen değerler girdi değildir.
- **Modeller:** sahalar için gradient boosting sınıflandırıcı; fitness için Poisson gradient boosting ve %10/%90 kantil modelleri.
- Turnuva nedeniyle kapalı seanslar sabit kuraldır; eğitilmez ve değerlendirmeye girmez.

Test sonuçları `data/results.json` dosyasındadır. `site/` klasöründe aynı tahminleri gösteren tek dosyalık statik bir sayfa da var (`python scripts/build_site.py`).

## Güvenlik ve KVKK

- Kullanıcıdan kişisel veri istenmez; arayüz soruya ad, numara veya sağlık bilgisi yazılmamasını hatırlatır.
- API anahtarı koda yazılmaz.
- Rezervasyon, iptal ve misafir izni gibi kararlar insanda kalır: asistan yalnızca bilgi verir ve yetkili kanala yönlendirir.
