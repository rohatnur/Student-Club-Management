# Frontend - Week 5 (Yasemin Yavuz, branch `frontend`)

## UI özeti
Django templates + mevcut `main.css` ve `ui.js`. Yeniden tasarım, yeni framework veya tablo yok.
- Student: kulüpler, üyelik başvurusu, etkinlik kaydı/iptali, duyurular, katılım geçmişi.
- Officer: yalnızca kendi kulüpleri; başvuru onayı, etkinlik, duyuru, yoklama, raporlar.
- Admin: kullanıcı, kategori, kulüp, üyelik yönetimi ve tüm raporlar.

## Week 5 düzeltmeleri (FE-13)
- Boş etkinlik listesindeki aynı sayfaya dönen "Show all events" linki kaldırıldı.
- Başvur/geri çek, duyuru kaydet ve etkinlik sil formlarına çift tıklama koruması (`data-once`) eklendi.

## Kurulum ve kontrol
1. `03_Source_Code/` içeriğini projedeki aynı yolların üzerine kopyala; Week 4 ve Week 5 backend dosyalarını da ekle.
2. `python frontend_checks/check_templates.py`
3. `python frontend_checks/check_links.py <proje>/clubs/urls.py`
4. **Yeni ve boş** bir test veritabanında: `python manage.py verify_week5`

## Demo akışı (FE-14)
Hesaplar: `student1@example.com`, `officer1@example.com`, `admin@example.com` (parola `Demo1234`). Kulüp: **Music Club**.
Üç rolü ayrı tarayıcı profillerinde aç. student1 bu kulübe daha önce başvurmamış olmalı.

| No | Rol | İşlem | Beklenen | Ekran görüntüsü |
|---|---|---|---|---|
| 1 | Student | Music Club > Apply for membership | pending | 01_basvuru.png |
| 2 | Officer | My clubs > Members > Approve | approved | 02_onay.png |
| 3 | Officer | Events > Create event: "Final demo workshop", ileri tarih, kapasite 3 | Listede görünür | 03_etkinlik.png |
| 4 | Officer | Announcements > Create: "Final demo notice" | Kulüp sayfasında görünür | 04_duyuru.png |
| 5 | Student | Register > Cancel > Register again | confirmed, tek kayıt | 05_kayit.png |
| 6 | Officer | Etkinliği Edit ile geçmiş tarihe al (yalnızca demo için) | Yoklama açılır | 06_tarih.png |
| 7 | Officer | Registrations > Manage attendance > Mark present | Attended | 07_yoklama.png |
| 8 | Student | My attendance | Etkinlik listede | 08_gecmis.png |
| 9 | Admin | Reports: etkinlik gününü kapsayan tarih aralığı | R05 oranı %100 | 09_rapor.png |
| 10 | Student | Adres çubuğuna `/reports/` yaz | 403 | 10_yetki.png |

## Merge ve ortak prova
- [ ] `frontend` branch'ine commit; ekipçe main'e merge
- [ ] Temiz kurulumda `verify_week5` geçti
- [ ] Demo akışı üç rolle canlı denendi (telefon genişliği dahil)
- [ ] 10 ekran görüntüsü alındı

## Test sonucu (24 Aralık 2026)
Week 2 projesi + Week 5 frontend + gönderilen backend dosyaları birleştirilerek PostgreSQL 16 üzerinde denendi:
- `verify_week5` geçti.
- Demo akışının 10 adımı tarayıcıda (Chromium) geçti; görüntüler `screenshots/` klasöründe.
- Üç rolle link taraması (rol başına en fazla 150 sayfa, 390 px genişlik dahil): hata veya sayfa taşması yok.
- `verify_week4` çalıştırılamadı: `tests/week3.py` gönderilen dosyalarda yok.

Git merge ve ekip provası henüz yapılmadı.
