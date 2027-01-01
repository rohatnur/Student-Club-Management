# Student Club Management — Final Sprint (integrated)

Bu klasör, Berra (backend), Yasemin (frontend) ve Rohat (database) tarafından
gönderilen güncel üç ZIP'in tek çalışır proje halinde birleştirilmiş sürümüdür.
Django, PostgreSQL, HTML/CSS/JavaScript; ayrıca DuckDB analiz kaynakları.

## 1. Windows'ta ilk kurulum

Gerekenler: Python 3 (önceden kullandığınız sürüm), PostgreSQL servisi çalışıyor
olmalı ve PostgreSQL yönetici hesabının şifresini bilmelisiniz. pgAdmin ile
manuel SQL çalıştırmanız gerekmez.

ZIP'i bir klasöre çıkarın, `Student_Club_Management_Final` klasörünü VS Code'da
Folder olarak açın. **Yeni bir PowerShell terminali** açın; bu terminalde
`manage.py`, `setup_local.py` ve `requirements.txt` görünmelidir.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_local.py
```

Setup şu bilgileri ister:

- New database name: Enter (varsayılan `student_club_final`). İsim zaten varsa
  işlem durur; tekrar başlatıp **başka, yeni bir isim** yazın.
- PostgreSQL admin username: Enter (varsayılan `postgres`).
- PostgreSQL port: Enter (varsayılan `5432`). PostgreSQL farklı portta ise onu yazın.
- PostgreSQL admin password: pgAdmin/PostgreSQL yönetici şifreniz. Yazarken
  karakter görünmemesi normaldir; Enter'a basın.

Setup yeni bir DB açar, Rohat'ın schema, seed, view/function/trigger ve
indexes/RBAC SQL dosyalarını sırayla çalıştırır. Restricted runtime login ve
rastgele parolası oluşturulup yalnızca yerel `.env` dosyasına kaydedilir.
Yönetici parolası kaydedilmez. Önceden var olan DB, role veya .env üzerine
yazılmaz. Başarısız giriş veya önceden kullanılmış isim için dosyayı düzeltip
tekrar deneyebilirsiniz; daha önce oluşturulmuş bir DB'yi silmeniz gerekmez.

## 2. Çalıştırma

Kurulum başarılı olduğunda:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Tarayıcıdan http://127.0.0.1:8000/ adresini açın. Kapatmak için terminalde Ctrl+C.

Bağlantı kontrolü için (salt okunur, parola göstermez):

```powershell
.\.venv\Scripts\python.exe manage.py db_identity
```

Bu komut .env üzerinden okunan DB_NAME ile PostgreSQL current_database()
sonucunu karşılaştırır.

Bir sonraki çalıştırmada yalnızca runserver komutunu kullanın.
Setup tekrar yapılmaz. Ortam değişkenleri önceki Week 5 testlerinden bir terminalde
kalabildiği için yeni terminal açılması önerilir.

### Demo hesapları — yalnızca local

| Role | Email | Password |
|---|---|---|
| Admin | admin@example.com | Demo1234 |
| Club Officer | officer1@example.com | Demo1234 |
| Student | student1@example.com | Demo1234 |

Bu hesaplar seed demo verisine aittir; okulun gerçek kullanıcıları değildir.
Kamuya açık yayın öncesi ortak demo parolaları değiştirilmelidir.

## 3. Proje yapısı

```
Student_Club_Management_Final/
  clubs/                  Django uygulaması, backend
  config/                 Django yapılandırması
  templates/              Yasemin'in HTML ekranları
  static/                 CSS ve JavaScript
  database/               Rohat'ın beş SQL dosyası
  analytics/              Rohat'ın DuckDB analiz kodu
  tests/                  PostgreSQL / HTTP backend testleri
  frontend_checks/        Frontend kontrolleri
  docs/                   Entegrasyon sonuçları ve ekip kanıtları
  manage.py
  setup_local.py
  requirements.txt
  requirements-analytics.txt
  requirements-deploy.txt
  .env.example
```

Üç ekipten birleştirilen projede SQL ve frontend kaynakları korunmuştur;
son backend kontrolünde isim validasyonu, üyelik güncelleme kapsamı ve testler
güncellendi. SQL dosyaları database/,
DuckDB kaynağı analytics/ klasörüne taşınmıştır. Eski paketlerdeki üç README ve
test kanıtları ayrı ayrı korunmuştur; önceki test sonuçlarında belirtilen hata
ve durumlar tarihsel kayıtlardır. Bu sürümün ortak doğrulama sonucu:
`docs/FINAL_INTEGRATION_TR.md`, `docs/FINAL_INTEGRATION_RESULTS.txt`.

## 4. İsteğe bağlı kontroller ve analiz

Local uygulamayı kullanmak için testleri yeniden çalıştırmanıza gerek yoktur.
Salt okunur temel kontrol:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py verify_app_role
```

DuckDB analizi için projede:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-analytics.txt
.\.venv\Scripts\python.exe analytics/analytics.py
```

`verify_final` sadece ayrı, yeni, boş ve adı _test ile biten DB için tasarlanmıştır.
Normal demo DB'de çalıştırmayın. `database/transactions_test.sql` iki ayrı
session ile yapılacak manuel DB testi içindir; normal kurulumun parçası değildir.
`schema.sql` DROP TABLE içerir; dolu DB üzerinde çalıştırmayın.

## 5. Git ve deployment

Bu ZIP, GitHub main branch'inin 606fa43 commit'i üzerinden hazırlanmış güncelleme
adaydır. Önce ayrı bir branch'te kontrol edin ve ekibin onayı ile main'e birleştirin.
Render'ın mevcut web servisi, ortam değişkenleri, build/start komutları ve database
değişmeden kalır. Bu değişiklik için yeni migration, schema veya seed çalıştırmak
gerekmez. Canlı Render DB üzerinde setup_local.py, schema.sql, seed.sql, verify_final
çalıştırmayın. .env, .venv, .runtime, __pycache__, analytics/snapshots ve gerçek
parolalar Git'e/ZIP'e eklenmemelidir. Public kullanımda demo parolaları değiştirilir.

Son backend kontrolünde 46/46 otomatik PostgreSQL/HTTP testi ve seeded Week 5
iş akışı başarılı oldu. Kanıtlar: docs/FINAL_BACKEND_REVIEW_TEST_RESULTS.txt.
Güncellenmiş Week 2 sürümü yalnızca docs/Week2/ klasöründedir; kökteki uygulama finaldir.
