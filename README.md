# Student Club Management — Final Integration (Week 1–5)

CNG 311 — Database Systems and Applications  
Berra Nur Demircioğlu (backend), Rohat Nur Uzan (database), Yasemin Yavuz (frontend)

Bu klasör, 26.12.2026 tarihinde paylaşılan dört GitHub ZIP'inden hazırlanan
entegrasyon sürümüdür. Güncel GitHub sürümünü kullanmak için ekipçe onaylanmış main branch'ini seç.

[English setup instructions](docs/README_EN.md)
Django + PostgreSQL + HTML/CSS/JavaScript; mevcut 8 tablo ve 38 sütun korunur.

## 1. Veritabanını hazırla

pgAdmin'de üç yeni, boş veritabanı oluştur:

- `student_club_final_demo` — canlı demo (SQL dosyalarını burada çalıştır).
- `student_club_final_regression_test` — otomatik Week 2–4 testleri.
- `student_club_final_seed_test` — otomatik final/seed testleri.

Bu isimlerde daha önce kullanılan bir veritabanı varsa yeni, farklı isimler kullan.
Test veritabanlarının isimleri `_test` ile bitmeli.

Sadece **student_club_final_demo** veritabanının Query Tool'unda önce
`database/schema.sql`, ardından `database/seed.sql` dosyasının tamamını çalıştır.
Beklenen: 8 tablo, toplam 210 başlangıç kaydı. `schema.sql` mevcut proje
tablolarını siler ve yeniden oluşturur; asla ihtiyaç duyduğun veriler üzerinde
çalıştırma. Test veritabanlarına schema veya seed yükleme: test komutları bunu
kendileri yapar.

## 2. Windows / VS Code

ZIP'i çıkar, `manage.py` bulunan klasörü VS Code ile aç. Terminal → New Terminal.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Eğer `.env` zaten varsa tekrar kopyalama. VS Code'da `.env` dosyasını aç:
SECRET_KEY'e terminalde üretilen anahtarı, DB_PASSWORD'a kendi PostgreSQL
parolanı yaz. DB_NAME'i `student_club_final_demo` yap. Yerel demo için
`DEBUG=True`, `HTTPS=False`, `ALLOWED_HOSTS=localhost,127.0.0.1` kalsın.
DB_USER, DB_HOST ve DB_PORT kendi PostgreSQL ortamına göre düzenlenir.

`.env` dosyasını ve gerçek parolaları paylaşma. Django migrate veya
createsuperuser çalıştırma; modeller Rohat'ın mevcut SQL tablolarını kullanır.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

Tarayıcı: http://127.0.0.1:8000/

## 3. Demo hesapları (sadece yerel test)

| Rol | Email | Parola |
| --- | --- | --- |
| Admin | admin@example.com | Demo1234 |
| Officer | officer1@example.com | Demo1234 |
| Student | student1@example.com | Demo1234 |

Bu hesaplar yalnızca örnek veri içindir; gerçek kullanıcı hesabı değildir.

## 4. Otomatik testler (yeni boş PostgreSQL veritabanlarında)

Runserver çalışıyorsa Ctrl+C ile durdur veya yeni terminal aç.
Önceki test DB'lerini silmek zorunda değilsin: gerekiyorsa yeni isim kullan.

```powershell
$env:DB_NAME = "student_club_final_regression_test"
.\.venv\Scripts\python.exe manage.py verify_week4
$env:DB_NAME = "student_club_final_seed_test"
.\.venv\Scripts\python.exe manage.py verify_week5
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
```

Beklenen: ilk komutta 32 test ve OK; ikinci komutta 210 kayıt, SQL kuralları,
üç rol ve final iş akışı başarılı. Test komutları boş olmayan DB'yi reddeder.
Tekrar çalıştırmak için yeni boş test DB gerekir. Temiz kurulumda testleri yeniden çalıştır.
Entegrasyon testleri Windows üzerinde Berra tarafından başarılı olarak bildirildi; ham terminal çıktısı bu pakete eklenmedi.

## 5. Dosyalar

- `clubs/`, `config/`: Berra'nın son Django backend'i.
- `database/`: Rohat'ın schema, seed, test ve rapor SQL dosyaları.
- `templates/`, `static/ui/`: Week 2 temel arayüz + Yasemin'in Week 5 teslimi.
- `tests/`: Week 2–5 testleri ve ilgili yönetim komutları.
- `frontend_checks/`: son şablonların URL eşleşme kontrolü.
- `docs/FINAL_INTEGRATION_TR.md`: birleştirme kararları ve bu sürümün doğrulama durumu.
- `docs/FINAL_UI_TEST_RESULTS.txt`: geçici SQLite üzerinde 20 HTTP/arayüz kontrolü.
- `docs/frontend/`: Yasemin'in tarihli teslim notları ve önceki demo ekran görüntüleri.
  Bunlar bu birleşik ZIP'te yeni alınan görüntüler değildir.
- `docs/TEST_RESULTS.txt`, `docs/04_Sprint1_Demo_Log.pdf`: önceki sprint kayıtları.

## 6. GitHub branch yapısı

- `main`: ekipçe onaylanan ortak ve çalıştırılabilir sürüm.
- `backend`: Berra'nın backend çalışmaları ve commit geçmişi.
- `database`: Rohat'ın SQL çalışmaları ve commit geçmişi.
- `frontend`: Yasemin'in arayüz çalışmaları ve commit geçmişi.

Yeni geliştirmeleri ortak main'in güncel sürümünden ayrı branch'te yap.
Orijinal branch'leri silme. PR'larda kapsamı, testleri ve dosya değişikliklerini kontrol et.
Gerçek .env, parola, .venv ve yerel runtime dosyalarını commit etme.

## 7. Sonraki adım: Cloudflare

Önce yerel PostgreSQL testlerini ve üç rolün tarayıcı akışını tamamla.
Bu paket yerel çalışma için yapılandırılmıştır; henüz internetten erişime açma.
Cloudflare Quick Tunnel aşamasında HTTPS/proxy, ALLOWED_HOSTS, CSRF origin
ve statik dosya sunumu ayrıca kontrol edilecek. Herkese açık demo linkinde
ortak demo parolalarıyla gerçek veri kullanılmamalı; erişim sınırlandırılmalı.
