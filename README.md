# Sümer Kampüsü saha doluluk tahmini

AGÜ SGN 210 (AI Literacy & Thinking with AI & Working with AI) dersi, Group 16 proje prototipi.

Öğrenci bir tesis ve gün seçer; site her 1,5 saatlik slotun ne kadar dolu olacağını tahmin eder ve en boş saati gösterir. Site rezervasyon yapmaz; rezervasyonu tesis görevlisi onaylar.

## Tesisler ve kurallar

| Tesis | Saatler | Not |
|---|---|---|
| Fitness merkezi | 10:00–19:00, 6 slot | 35 kişi kapasite |
| Futbol sahası | 08:30–22:00, 9 slot | En yoğun saha |
| Tenis kortu | 08:30–22:00, 9 slot | |
| Basketbol / voleybol | 08:30–22:00, 9 slot | Ortak saha: bir slotta yalnızca biri. Voleybol basketboldan yoğun |

- Turnuvalar Ekim ve Nisan aylarında. Bu aylarda sahaların 17:30, 19:00 ve 20:30 slotları maçlar için kapalı; açık saatlerde antrenman talebi artar.
- Dönemler, final haftaları ve tatiller AGÜ 2025-26 ve 2026-27 akademik takviminden alındı.

## Veri ve model

Henüz gerçek kullanım kaydı toplanmadığı için model, yukarıdaki kurallarla kurulan simülasyon verisiyle eğitildi (`scripts/generate.py`). Talep büyüklükleri `scripts/config.py` içinde tek yerde ve kaynak etiketiyle (EKIP / AGU_TAKVIM / VARSAYIM) duruyor. Gerçek kayıtlar geldiğinde aynı kodla yeniden eğitilebilir.

- Zamana göre ayrım: eğitim 22.09.2025–27.09.2026, test 28.09.2026–16.12.2026.
- Girdiler: tesis, slot, gün, hafta sonu, takvim dönemi, turnuva ayı. Tarih ve gerçekleşen değerler girdi değil.
- Saha slotları: gradient boosting sınıflandırıcı (dolu olma ihtimali). Fitness: Poisson kayıplı gradient boosting + %10/%90 kantil modelleri.
- Turnuva nedeniyle kapalı slotlar sabit kural; eğitilmez, değerlendirilmez.

Test sonuçları `data/results.json` dosyasında.

## Çalıştırma

```bash
pip install -r requirements.txt
python scripts/generate.py      # data/observed.csv, data/future.csv
python scripts/train.py         # data/results.json, site/data.json
python scripts/build_site.py    # site/index.html
```

`site/index.html` tek dosyadır; GitHub Pages veya herhangi bir statik barındırmada açılır.
