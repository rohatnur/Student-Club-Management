# Ortak proje — entegrasyon notları (26.12.2026)

## Kaynak ve birleştirme kararı
- Güncel main ZIP'inin çalıştırılabilir kök klasörleri eski Week 2 temel sürümüyle aynı.
  Main'de Yasemin'in Week 4 ve Week 5 teslim klasörleri ayrıca bulunuyor.
- Backend branch'i Week 2 kökü üzerine Berra'nın Week 3, 4 ve 5 kodlarını ve
  regresyon testlerini ekliyor. Bu kod ve yapı korundu.
- Database branch'i aynı schema.sql, seed.sql ve tests.sql üzerinde dört yeni
  dosya ekliyor (registration_queries.sql, registration_announcement_tests.sql,
  attendance_tests.sql, report_queries.sql). Rohat'ın database/ klasörü aynen alındı.
- Frontend branch'inde eski bağımsız prototip, eski UI app'i ve pycache dosyaları da
  bulunuyordu. Yasemin'in Week 5 README'sinde belirtildiği gibi yalnızca
  FE_Week5_Yasemin/03_Source_Code içeriği mevcut Django uygulamasına eklendi.
  Bu Week 5 teslimi güncel main ve frontend branch'inde byte düzeyinde aynı.
  Eski iç içe Django projeleri, mock preview ve mükerrer dosyalar çalıştırılabilir
  ZIP'e dahil edilmedi. Orijinal kaynak ZIP'lerde/GitHub'da korunuyorlar.
- Week 5 ekran/JS/CSS dosyaları değiştirilmeden kopyalandı. Week 2'den kalan ve
  Week 5 tarafından değiştirilmeyen  şablonlar korundu.
- Tek backend test değişikliği tests/week3.py: dört sayaç, eski "Confirmed: 1"
  metni yerine Week 5 arayüzündeki gerçek HTML sayaç kartları üzerinden
  doğrulanıyor (confirmed 1/2, cancelled 1, attended 1, places left 1).
  İş mantığı veya beklenen sayılar değişmedi.
- frontend_checks/check_links.py, birleşik projenin templates/ klasörünü denetleyecek
  şekilde güncellendi. README final kurulumu için yenilendi.

## Bu birleşik sürüm üzerinde doğrulananlar
- Django 5.2.20 ile manage.py check: 0 issue
- Python kaynaklarının compileall kontrolü: başarılı
- JavaScript (ui.js) sözdizimi: başarılı
- Son arayüzde 98 URL/form eşleşmesi: başarılı
- Yasemin'in Week 5 şablonlarının kendi mock testleri: 14/14 başarılı
- Geçici bellek içi SQLite ile 20 seçili Django HTTP/arayüz testi:
  20/20 başarılı. Üretim ayarları değiştirilmedi; bu bir PostgreSQL testi değildir.
- PostgreSQL gramer ayrıştırıcısı ile 7 SQL dosyası: söz dizimi başarılı.

## Henüz doğrulanmayanlar
Bu çalışma ortamında yerel PostgreSQL sunucusu başlatılırken socket izni
reddedildi. Dolayısıyla gerçek PostgreSQL üzerinde 32 regresyon testi,
verify_week5 (210 seed kaydı, SQL kısıtları, üç rol, R01-R05 karşılaştırma),
eşzamanlı işlem testleri ve canlı tarayıcı/Cloudflare provası henüz bu son
ZIP'te tamamlanmış değildir. README'deki komutlarla Windows'ta çalıştırılmalı.
Önceki haftalarda geçen testler ve Yasemin'in 24 Aralık tarihli ekran görüntüleri
tarihsel kanıttır; final ZIP'in canlı PostgreSQL test sonucu olarak gösterilmemeli.

## Windows dogrulama (26.12.2026)
Berra, birlesik ZIP ile uc rolun ekranlarini actigini ve yeni bos PostgreSQL
veritabanlarindaki verify_week4 ve verify_week5 komutlarinin hatasiz
tamamlandigini bildirdi. Ham terminal loglari paylasilmadi. Bu nedenle
sonuc kullanici teyidine dayanir. GitHub birlesimi sonrasi temiz klondan
ayni komutlar tekrar calistirilmalidir. Cloudflare henuz yapilmadi.
