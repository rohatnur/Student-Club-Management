# Student Club Management — Final Sprint Database

Bu paket Rohat'ın final database kaynak dosyalarıdır. Önceki database.zip ve
ekip entegrasyon notu temel alınmıştır. Tam grup teslimi değildir: gerçek backend,
frontend, deployment ve kanıtlar/Final Technical Report ayrıca tamamlanacaktır.
SQL dosyalarındaki yeni sürümün PostgreSQL/DuckDB üzerinde gerçek çalıştırması
henüz doğrulanmadı. Test sonucu veya performans kazanımı uydurulmadı.

## 1. pgAdmin kurulumu

Yalnızca boş/yeniden kurulabilir test database'inde çalıştır. Ana database'de
schema.sql çalıştırma; DROP TABLE ile mevcut verileri siler.

1. `SELECT current_database();` ile test DB'yi doğrula.
2. `01_Database_Scripts/schema.sql` tamamını çalıştır.
3. `seed.sql` tamamını çalıştır.
4. `views_procedures_triggers.sql` tamamını çalıştır. Demo SELECT sorguları
   en sonda; ekran görüntüsü almak için tek tek seçip çalıştır.
5. `indexes_and_rbac.sql` dosyasındaki BEFORE sorgularını ayrı ayrı çalıştır
   ve ekran görüntüsü al; sonra index/RBAC bölümü ve AFTER sorguları.
6. `transactions_test.sql` içindeki adımları **tek tek** çalıştır. Aynı anda
   iki pgAdmin Query Tool gerekir. Hata sonrası ROLLBACK çalıştır.
7. DuckDB ve UI entegrasyon testlerini yap.

Beklenen başlangıç kayıt sayıları: users 25, categories 15, clubs 20,
memberships 40, events 20, event_registrations 40, announcements 20,
attendance 30. Toplam 210. Schema'da 8 tablo, 39 kolon, 8 PK, 9 FK,
6 UNIQUE ve 8 açık CHECK vardır (JSON object kuralı dahil).
JSONB sadece events.details alanındadır. users.preferences kullanılmaz.

## 2. Backend için kesin SQL sözleşmesi

### JSONB
`events.details JSONB NOT NULL DEFAULT '{}'::jsonb`.
`events_details_object` CHECK ile JSON object olmalıdır. Ekip notundaki
opsiyonel location (max 150), tags (en fazla 5, her biri max 30), requirements
(max 300) kurallarını Django formu kontrol eder. JSON örneği:
`{"location":"Lab B-204","tags":["workshop","programming"],"requirements":"Bring a laptop."}`
Django Event modeline mevcut details JSONField bağlanır. İki demo SQL'i:
location çıkarma ve workshop tag filtresi. Seed'de 5 örnek detaylı etkinlik,
3 workshop ve 3 Lab B-204 konumu bulunur.

### Stored function
`public.register_event(integer, integer) RETURNS integer`:
parametreler event_id, user_id. Aktif kulübün yaklaşan etkinliğine yeni
confirmed kayıt oluşturur veya cancelled kaydı yeniden confirmed yapar;
registration_id döndürür. Var olan confirmed kayıt için 23505. Dolu etkinlik
için 23514. Event satırını READ COMMITTED altında SELECT FOR UPDATE ile kilitler.
Bu fonksiyon öğrenci sign-up/reactivation içindir; eski altı parametreli
`change_event_registration` çağrısı bu fonksiyonla birebir aynı değildir.
Berra adapter'ı güncelleyecek. Admin/officer geçmiş kayıt düzeltmeleri,
cancel/delete ve attendance işlemlerinde Django yetki ve tarih kurallarını
koruyup transaction.atomic içinde ilgili event satırını ilk olarak kilitlemeli,
ardından ORM işlemi yapmalı. Öğrenci geçmiş etkinliğe kayıt/iptal yapamaz.
Attendance olan kayıtların event/user/status değişikliği DB trigger ile,
silinmesi FK ile korunur. Attendance eklerken Django confirmed kayıt,
etkinliğin tamamlanması ve attended_at aralığını kontrol etmeli.
Kimlik ve officer club scope kontrolü Django sorumluluğundadır.

### Trigger ve hata sözleşmesi
- trg_registration_capacity / check_registration_capacity:
  INSERT ve UPDATE (event_id, user_id, status) sırasında pozitif kontenjanı
  kontrol eder; confirmed kayıt kapasiteyi aşamaz.
  SQLSTATE 23514 / event_registrations_capacity: Event is full.
  SQLSTATE 23514 / registration_attendance_guard: Registration with attendance cannot be changed.
- trg_event_capacity / check_event_capacity:
  kapasite mevcut confirmed sayısının altına inemez.
  SQLSTATE 23514 / events_capacity_floor: Capacity cannot be lower than confirmed registrations.
- events_details_object: 23514; duplicate: 23505, FK: 23503, NOT NULL: 23502.
- Backend kullanıcıya anlaşılır mesaj göstermeli, transaction hata sonrası
  geri alınmalıdır. Tüm kayıt, iptal, attendance ve capacity işlemlerinde aynı
  event kilit sırası kullanılmalı; çoklu event değişikliği varsa ID sırasıyla kilitle.

### Views (mevcut isimler korunuyor)
| Backend eski adı | Kesin View | Gerçek kolonlar |
|---|---|---|
| report_r01 | report_club_members | club_id, club, category, approved_members, category_rank, category_id |
| report_r02 | report_places_left | event_id, club, title, start_at, places_left, club_id, capacity, confirmed |
| report_r03 | report_student_attendance | user_id, name, event_date, attended, club_id |
| report_r04 | report_club_activity | club_id, club, event_date, total_events |
| report_r05 | report_attendance_rate | event_id, title, attendance_rate, club_id, club_name, start_at, confirmed, attended |

Backend mapping: R01 category_name=category, members=approved_members;
R02 club_name=club; R03 attended_events=attended; R04 event_count=total_events.
Frontend context r01...r05 değişmez. R03 officer club scope ve tarih filtresini
toplamdan önce uygula. R04 tarih filtresini LEFT JOIN'in ON bölümünde uygula;
sıfır etkinlikli kulüpler kalsın. R05 confirmed=0 olduğunda yüzde NULL (N/A).
R02 sadece aktif kulüplerin yaklaşan etkinlikleri.
Bu paket geçici report_r01...report_r05 view'larını oluşturmaz.
Adapter ve eski test yükleme sırasını Berra güncellemeli.

### Restricted database hesabı
Owner schema kurar; `club_app` NOLOGIN grubu sınırlı CRUD, sequence USAGE,
view SELECT ve register_event EXECUTE yetkisi alır. Restricted runtime login
pgAdmin ile ayrı oluşturulur, grup üyeliği verilir, parolası .env'de tutulur.
Django DB_USER restricted login olmalı; owner değil. Django teknik tablo
migrations owner ile yapılır ve gerekli ek izinler ayrı verilir. Üretim
parolaları/SECRET_KEY paylaşılmaz. Demo seed hesaplarının ortak şifrelerini
kamuya açık canlı ortamda kullanma. Gerçek login ile schema CREATE yetkisinin
bulunmadığını ve uygulamanın çalıştığını test et.

## 3. EXPLAIN ANALYZE karşılaştırması
İki sorgu: yaklaşan etkinlik raporu ve workshop JSONB araması.
Önceki 6 FK index'i kalır; yeni B-Tree ve GIN index'ler eklenir.
BEFORE/AFTER planlarında gerçek scan türü, execution time ve shared buffer
değerlerini yaz. Yalnız 20 event varsa optimizer Seq Scan seçebilir.
Ölçülebilir bir karşılaştırma için ayrı disposable benchmark DB'de schema,
seed ve views kurduktan sonra (yeni index'lerden ÖNCE) aşağıdakini bir kez çalıştır:
```sql
INSERT INTO events (club_id, title, start_at, end_at, capacity)
SELECT 1 + (n % 19), 'Benchmark event ' || n,
       CURRENT_DATE - n * INTERVAL '1 day',
       CURRENT_DATE - n * INTERVAL '1 day' + INTERVAL '2 hours', 20
FROM generate_series(1, 20000) AS s(n);
ANALYZE events;
```
Aynı veri üzerinde iki planı index öncesi/sonrası al. Benchmark verileri
normal seed değildir; canlı DB'ye ekleme. Planner seçenekleriyle index'i zorlama.

## 4. DuckDB
Test DB .env bilgilerini kullan (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD).
```powershell
python -m pip install "psycopg[binary]" duckdb python-dotenv
python 02_Analytics_DuckDB/analytics.py
```
İki eşdeğer analitik sorgu PostgreSQL ve DuckDB'de çalışır; 5 koşunun medyan
süreleri ve sonuçlar karşılaştırılır. CSV snapshots yalnız events/clubs/categories
bilgilerini içerir. Parola veya kullanıcı verisi aktarılmaz. Snapshot yükleme
süresi hariçtir; PostgreSQL client/server transferini, DuckDB process içi zamanı
içerir. Küçük veri için DuckDB'nin daha hızlı olacağı garanti edilmez.
snapshots/ ile .env Git'e eklenmemeli.

## 5. Hocanın gereksinimleri ve son doğrulamalar
Kodda 5 View (JOIN, GROUP BY/HAVING, CTE, subquery, RANK), 2 JSONB sorgusu,
1 iş akışı function, 2 trigger, B-Tree/GIN, EXPLAIN öncesi/sonrası, RBAC,
iki session/rollback testi ve 2 DuckDB aggregation hazır.
Canlı kanıtlar için:
- Fresh rebuild ve bütün SQL sorguları/trigger'ları son sürümde çalıştır.
- 2 EXPLAIN önce/sonra ve ölçülebilir performans sonucunu belgeye ekle.
- Transaction/concurrency/rollback kanıtını al, seed count 40'a dönsün.
- Gerçek restricted login, Django password hashing ve UI negatif testleri:
  duplicate keys, invalid inputs, null boundaries, concurrent write.
- Backend adapter'ı ve frontend entegrasyonunu test et; canlı deployment.
- Final ERD: 8 tablo, events.details JSONB (object CHECK), ilişkiler aynı.
- 04_Final_Technical_Report.pdf: final ERD, EXPLAIN, MVCC rollback, RBAC,
  ölçülen DuckDB sonuçları ve gerçek UI testleri, 1 sayfalık ADR.
- Grup final paketi için 03_Source_Code (tek manage.py, .env.example, README)
  ve final PDF raporu eklenmeli. Eski Week 1/2 teslimleri değiştirilmez.
