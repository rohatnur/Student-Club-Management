# Final Sprint — Backend / Berra

Güncel backend, Rohat'ın `Final_Sprint_Database_Aligned(1).zip` dosyasına göre hazırlanmıştır.
Week 2–5 işlevleri korunur. Bu ZIP yalnız Berra'nın Django kaynaklarını, testlerini ve
entegrasyon notlarını içerir. Frontend, SQL ve DuckDB kaynakları eklenmemiştir.

## Dosyalar

- `clubs/`: Models, forms, URL, screen, access, service, report adapters.
- `config/`: Django ayarları; restricted PostgreSQL bağlantısı.
- `tests/`: Week 2–5 ve Final Sprint PostgreSQL kontrolleri.
- `manage.py`, `requirements.txt`, `.env.example`, `.gitignore`: çalışma/kurulum.
- `serve_final.py`, `requirements-deploy.txt`: deployment için mevcut hazırlık.
- `docs/DB_INTERFACE_TR.md`: kesin SQL sözleşmesi ve frontend context.
- `docs/BACKEND_PRECHECK_TR.md`, `docs/BACKEND_TEST_RESULTS.txt`: doğrulama sonuçları.

## Ekip birleştirmesi (Yasemin'in final dosyası geldikten sonra)

Yeni, ayrı çalışma klasöründe bu ZIP'in içeriğini köke çıkar.
Yasemin'in güncel `templates/`, `static/`, `frontend_checks/` klasörlerini ekle.
Rohat'ın ZIP'indeki `01_Database_Scripts/` içeriğini kökte `database/` içine,
DuckDB klasörünü ayrı bir analiz klasörüne koy. Her ekip üyesinin kendi dosyasını kullan.
Tek `manage.py`, tek `requirements.txt`; iç içe kopya proje veya eski prototip yok.
Week 1/2 teslimleri ve Git geçmişi değişmedi. Bu paket kendi başına tam uygulama değildir.

## Kurulum (birleşik proje için)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

SECRET_KEY, DB_NAME ve restricted login'in gerçek DB_PASSWORD değerlerini yerel
.env dosyasına yaz. DB_USER örneği club_app_login. Yerel veya onaylı demo DB'nin owner'ı
Rohat'ın schema.sql, seed.sql, views_procedures_triggers.sql, indexes_and_rbac.sql
dosyalarını bu sırayla çalıştırır. Schema.sql veri siler: mevcut canlı/veri içeren
DB üzerinde tekrar çalıştırma. Django managed=False; migrate ile yeni tablo oluşturma.

Rohat'ın SQL'i `club_app` NOLOGIN grup rolünü oluşturur. pgAdmin'de ayrı bir login
(ör. club_app_login) oluşturulur; yalnızca gerekli grup üyeliği verilir:
```sql
GRANT club_app TO club_app_login;
```

Hesap superuser, CREATEDB, CREATEROLE, schema CREATE veya tablo owner yetkisi taşımamalı.
Gerçek .env, şifre ve secret key Git'e/gruba gönderilmez.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py verify_app_role
.\.venv\Scripts\python.exe manage.py runserver
```

## Tek final test (sadece ekip entegrasyonunda)

Buradaki testler zaten PostgreSQL 16.2'de çalıştırıldı. Yeniden şimdi test DB açmaya gerek yok.
Yasemin'in yeni final paketi eklendiğinde bir defa çalıştırılır. Owner ile oluşturulmuş
**boş**, adı `_test` ile biten ayrı DB kullanılır. DB_USER ve DB_PASSWORD restricted
login olarak kalır. TEST_DB_OWNER ve TEST_DB_OWNER_PASSWORD ise yalnız test SQL
kurulumu için, geçici ortam değişkenleri üzerinden verilir. Owner rolü script kurma
yetkilerine sahip olmalıdır. club_app_login önceden club_app grubuna üye olmalıdır.
HTTPS=False ve TRUST_LOCAL_PROXY=False olan yerel test ayarlarıyla DB adını geçici olarak o test DB'ye ayarlayıp şu komutu çalıştır:

```powershell
.\.venv\Scripts\python.exe manage.py verify_final
```

Komut boş DB'yi doğrular, gerçek SQL dosyalarını owner ile kurar, regression ve race
testlerini restricted login ile yürütür, yine yalnız test DB'yi seed ile kurup seeded
HTTP iş akışı ve raporları kontrol eder. Eski verify_week3/4/5 ve verify_sprint1
komutları artık tek final komutunu çağıran uyumluluk alias'larıdır. Eski tests.sql
ve indexes.sql beklenmez. Rohat'ın transactions_test.sql ve DuckDB testleri onun
ayrı DB kanıtlarıdır. Seed hesaplar public deployment'ta değiştirilmelidir.

Cloudflare deployment henüz yapılmadı; final frontend ve ekip onayı sonrasında yapılacak.
