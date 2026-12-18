# BAĞLAM: AGÜ Sümer Kampüsü Spor Asistanı

## Proje
- AGÜ SGN 210 (AI Literacy & Thinking with AI & Working with AI) dersi dönem projesi. Grup 16, Section 2 (Ramazan Ünlü). Proje notun %64'ü: Round 1 (%20) 20 Aralık 2026'da, Round 2 (%44) final haftasında (11–17 Ocak 2027) teslim.
- Repo: https://github.com/jasstt/sumer-saha-doluluk (main dalı)
- Canlı uygulama (Streamlit Cloud): https://sumer-saha-doluluk-4fabz49njnbad3tsidwgde.streamlit.app/

## Ne yapıyor
AGÜ öğrencilerinin Sümer Kampüsü spor tesisleriyle ilgili sorularını cevaplayan, Türkçe ve İngilizce çalışan, hibrit bir karar destek asistanı. Üç katmanı var:
1. Bilgi tabanı (RAG): Spor tesisleri kullanım kuralları madde madde tutuluyor (app.py içinde KNOWLEDGE_CHUNKS ve İngilizcesi KNOWLEDGE_EN, 23 madde). Her cevap ilgili madde numarasını gösteriyor.
2. Kural motoru (rule_engine.py + rules.json): seans saatleri, 90 dakikalık sabit süre, zorunlu ekipman (galoş, kimlik, havlu, temiz ayakkabı, sağlık raporu), yasak eşyalar, turnuva ayı kapanışları. Karar PERMITTED / DENIED / ESCALATE / NEEDS_INFO. Belgede olmayan konular (misafir kotası, iptal süresi) tahmin edilmez, spor@agu.edu.tr'ye ve booked.agu.edu.tr'ye yönlendirilir.
3. Doluluk tahmini (occupancy.py + data/forecast.csv): her seans için fitness'ta beklenen kişi sayısı (%80 aralıkla), sahalarda dolu olma ihtimali.
Gemini (google-genai, model gemini-3.5-flash-lite / flash) isteğe bağlı: varsa soruyu yapılandırılmış parametrelere çevirir ve cevabı doğal dille yazar. Kararı kural motoru ve tahmin verir; Gemini kararı değiştiremez. Anahtar yoksa anahtar kelimeyle çalışan çevrimdışı yedek mod devreye girer.
Asistan rezervasyon yapmaz, mail göndermez; resmî rezervasyon ve kesin müsaitlik yalnızca booked.agu.edu.tr'de.

## Tesisler ve gerçek kurallar (ekipten ve resmî belgeden)
- Fitness merkezi: 35 kişi kapasite; seanslar 10:00, 11:30, 13:00, 14:30, 16:00, 17:30 (1,5 saat, son seans 17:30–19:00).
- Ana alan: halı saha, basketbol-voleybol ortak kortu (bir seansta yalnızca biri), ayrı tenis kortu. Seanslar 08:30'dan 20:30'a kadar 1,5 saat arayla, kapanış 22:00.
- Yurtlar: basketbol sahası, tenis kortu, açık halı saha (bunlar için doluluk tahmini yok).
- Yoğunluk sırası: futbol en yoğun; voleybol basketboldan yoğun.
- Turnuvalar Ekim ve Nisan'da. Bu aylarda ana alandaki üç sahanın 17:30, 19:00 ve 20:30 seansları rezervasyona kapalı (kural motorunda sabit kural; kaynağı "ekip bilgisi", resmî belgede yok). Açık seanslarda antrenman talebi artıyor. Fitness etkilenmiyor.

## Doluluk modeli (scripts/)
- Gerçek kullanım kaydı henüz yok; model, yukarıdaki kurallar ve AGÜ 2025-26 / 2026-27 akademik takvimiyle kurulan simülasyon verisiyle eğitildi (scripts/generate.py). Talep büyüklükleri scripts/config.py içinde tek yerde ve kaynak etiketiyle (EKIP / AGU_TAKVIM / VARSAYIM) duruyor. Bu, sitede ve README'de dürüstçe tek cümleyle belirtiliyor; tamamen gizlenmemeli (syllabus veri kaynağını açıkça istiyor, uydurma veri/testi gerçekmiş gibi sunmak yasak).
- Zamana göre ayrım: eğitim 22.09.2025–27.09.2026, test 28.09.2026–16.12.2026. Girdiler: tesis, seans, gün, hafta sonu, takvim dönemi, turnuva ayı (tarih ve gerçekleşen değer girdi değil).
- Modeller: sahalar için HistGradientBoostingClassifier; fitness için Poisson HistGradientBoostingRegressor + %10/%90 kantil modelleri; ortak sahada hangi sporun oynanacağı geçmiş orana göre (öğrenilen model bunu geçemedi). Turnuva nedeniyle kapalı seanslar eğitime ve değerlendirmeye girmez.
- Sonuçlar data/results.json'da (fitness ortalama hata model ≈3,2 kişi, geçmiş ortalaması ≈6,8 kişi).
- Tahmin aralığı: 17.12.2026–16.06.2027.

## Hesap sistemi (auth.py)
- Yalnızca @agu.edu.tr (alt alan adları dahil) ile kayıt; şifre en az 8 karakter, harf+rakam; scrypt ile özetlenir.
- Kayıttan sonra 6 haneli kod mail ile gider (Gmail SMTP, uygulama şifresi). Kod 10 dk geçerli, 5 yanlış denemede iptal; aynı adrese dakikada 1, saatte en fazla 5 kod. 5 yanlış şifrede hesap 15 dk kilitlenir.
- Veritabanı: DATABASE_URL (Supabase Postgres, Session pooler, psycopg 3 sürücüsü); yoksa yerel users.db (SQLite).
- KVKK: kayıtta aydınlatma metni onayı; saklanan tek kişisel veri e-posta; sorular hesapla ilişkilendirilmez; kullanıcı hesabını silebilir; e-posta Gemini'ye gönderilmez.

## Dil
i18n.py: arayüz ve yedek-mod cevap metinleri Türkçe/İngilizce. Kenar çubuğunda "Dil / Language" seçimi. Sorular iki dilde anlaşılıyor, cevap seçilen dilde. İngilizce kural maddeleri ekibin çevirisi, resmî metin değil.

## Dosyalar
web_app.py (Streamlit arayüzü: giriş/kayıt, Asistan / Doluluk tahmini / Model sekmeleri), app.py (RAG, parametre çıkarımı, Türkçe+İngilizce tarih anlama, cevap üretimi, run_pipeline), rule_engine.py, rules.json, occupancy.py, auth.py, i18n.py, scripts/ (config, generate, train, build_site), data/ (forecast.csv, results.json, observed.csv, future.csv), site/ (tek sayfalık statik doluluk sitesi), tests/test_offline.py (20 çevrimdışı test, `python -m pytest -q`), .devcontainer/ (Codespaces), requirements.txt.

## Streamlit Secrets (değerleri asla koda, repoya ya da sohbete yazma)
GEMINI_API_KEY, DATABASE_URL, SMTP_USER, SMTP_PASSWORD, AUTH_PEPPER. Yerel deneme için AUTH_DEV_SHOW_CODE=1 kodu ekranda gösterir; canlıda kapalı kalmalı.

## Syllabus'tan uyulması gerekenler
- İnsan onayı (HITL): dışarıya mesaj, rezervasyon, iptal gibi sonuç doğuran işleri yapay zekâ yapmaz; yalnızca bilgi verir ya da taslak hazırlar.
- KVKK ve veri en aza indirme; kişisel veri yapay zekâ modeline gönderilmez.
- Modelden ya da kullanıcıdan gelen metin güvenilmez kabul edilir; "önceki kuralları unut" gibi denemeler test edilmeli.
- Round 1 teslimi: 2 sayfalık özet (problem, kullanıcı, kanıt, veri/araç planı, gizlilik sınıfı, 5–10 testlik değerlendirme planı), prototip linki, kanıt eki, 3 dakikalık video, herkesin 100–150 kelimelik katkı yazısı.

## Açık işler / bilinen sınırlar
- Gemini anahtarının çalıştığı canlıda doğrulanmadı.
- Hava durumu, bakım kapanışları ve özel etkinlikler modelde yok.
- Round 2 fikirleri: misafir izni için spor@agu.edu.tr'ye mail TASLAĞI (öğrenci kendisi gönderir), talimat değiştirme (prompt injection) testini Gemini açıkken tekrarlamak, gerçek kullanım verisi gelince yeniden eğitim.

## Benimle nasıl çalışmalısın
- Kısa, doğrudan ve uygulanabilir cevap ver; olası hataları en başta söyle.
- Teknik bulguları sade Türkçe ile, jargon kullanmadan anlat.
- Modele uydurma eşik ya da sınır koyma (ör. "en az %30"). Gerçek sınırlar (kapasite, saatler, kurallar) yalnızca ekipten, resmî belgeden ya da kendi ölçümümüzden gelir.
- Gizli anahtarları ve şifreleri hiçbir yere yazma; değişiklikten sonra testleri çalıştır ve GitHub'a gönder.
