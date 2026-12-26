# Final Sprint — Backend / DB / Frontend sözleşmesi

Kaynak: Rohat'ın `Final_Sprint_Database_Aligned(1).zip`. SQL dosyaları değiştirilmedi.
Backend gerçek function, view, trigger ve role isimlerine uyarlandı. Yasemin'in son
önceki frontend kopyasıyla test edildi; yeni final frontend geldiğinde ortak kontrol yapılacak.

## 1. JSONB

Mevcut 8 tablo, primary/foreign key ilişkileri korunur; yeni entity yok.
`events.details JSONB NOT NULL DEFAULT '{}'::jsonb`, JSON object zorunluluğu.
`users.preferences` kullanılmaz. Django Event.details JSONField zaten mevcuttur.

```json
{"location":"Lab B-204","tags":["workshop","programming"],"requirements":"Bring a laptop."}
```

- location: en çok 150 karakter; tags: virgülle girilen en fazla 5 benzersiz etiket,
  her biri en fazla 30 karakter (küçük harfe çevrilir); requirements: en çok 300 karakter.
- Alanlar opsiyonel, eski form girdisinde bulunmayan alanlar silinmez.
- `/events/?tag=workshop` JSONB contains sorgusunu, `/events/?location=Lab%20B-204`
  konum filtresini kullanır. Event formu `location`, `tags`, `requirements` alanlarını kabul eder.
  Mevcut frontend bu alanları değiştirmeden kullanabilir. Location kutusu opsiyonel.

## 2. Kayıt işlemleri ve transactions

Django `SELECT public.register_event(%s, %s)` çağırır; parametreler event_id, user_id,
dönüş registration_id. Function sadece yeni confirmed kayıt veya cancelled kaydı yeniden
confirmed yapar. Kontenjan trigger tarafından korunur. Django kullanıcı rolünü, event
tarihini, aktif kulübü ve yetki kapsamını doğrular. User ID öğrenci oturumundan alınır.
Admin create mevcut kayıt varsa tekrar açmaz. Student/manager cancel ve admin delete
Django ORM ile yapılır. Her işlem transaction.atomic içinde önce event satırını kilitler.
Attendance varsa cancel/delete yapılamaz. Öğrenci geçmiş etkinlikte iptal edemez;
yönetici attendance'sız geçmiş kaydı iptal/silme ile düzeltebilir.
Yeni kayıt/yeniden confirm geçmiş veya inactive etkinlik için kapalıdır.
Timestamp tasarımı timezone'suz Europe/Istanbul olduğundan PostgreSQL bağlantı
timezone'u da Europe/Istanbul olarak ayarlanır.

## 3. Raporlar — backend gerçek SQL view, frontend sabit context

| Rapor | Rohat'ın SQL view'ı | Yasemin'in context'i / alias |
|---|---|---|
| R01 | report_club_members | r01: club_id, club, category_id, category_name=category, members=approved_members |
| R02 | report_places_left | r02: event_id, club_id, club_name=club, title, start_at, capacity, confirmed, places_left |
| R03 | report_student_attendance | r03: user_id, name, attended_events=SUM(attended) |
| R04 | report_club_activity | r04: club_id, club, event_count=SUM(total_events) |
| R05 | report_attendance_rate | r05: event_id, club_id, club_name, title, start_at, confirmed, attended, attendance_rate |

R01 category filtresi; 0 üyeli kulüpler de dahil. SQL'de category_rank vardır ancak
officer'a diğer kulüplerin kıyas bilgisi sızmasın diye frontend context'inde gösterilmez.
R02 yalnız aktif kulüplerin yaklaşan etkinlikleri; confirmed kayıt kontenjanı kullanır.
R03 sadece seçilen tarihlerde confirmed kaydı olan öğrenciler; yoklama yoksa 0.
R04 seçilen tarihlerdeki sayılar, etkinliği olmayan kulüpler 0.
R05 oran DB'de 2 ondalığa yuvarlanır; confirmed 0 ise NULL, frontend N/A gösterir.
R03/R04 aggregate öncesi club scope/tarih kontrolü yapılır. Officer yalnız atanmış
kulüpler; admin tüm kulüpler, öğrenci rapor ekranına erişemez.

## 4. Hatalar

| Gerçek constraint veya hata | Frontend mesajı |
|---|---|
| event_registrations_capacity (Event is full.) | This event is full. |
| events_capacity_floor | Capacity cannot be lower than confirmed registrations. |
| event_registrations_user_id_event_id_key | Already registered. |
| registration_attendance_guard | A registration with attendance cannot be changed or deleted. |
| Upcoming event not found. | Registration is closed for this event. |
| events_details_object | Event details must be a JSON object. |

Geri kalan unique/FK/check/not-null hataları da kullanıcıya anlaşılır mesaj olarak döner.
DB exception ayrıntıları frontend'e ham halde gösterilmez.

## 5. Final database / restricted login

Django `DB_USER=club_app_login` örneğini kullanır, bu login `club_app` üyesidir.
`verify_app_role` gerçek login ile yetkileri ve 5 view'a erişimi doğrular. Kurulum owner
ile, uygulama restricted login ile çalışır. Rohat'ın `indexes_and_rbac.sql` dosyası
gerçek GIN ve role grant'lerini içerir, ORM bu SQL'i yeniden yaratmaz.
Bu paket DB, ERD, DuckDB, frontend veya Git değişikliği içermez.
