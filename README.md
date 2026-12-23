# Campus Clubs: kullanıcı arayüzü (frontend)

Django template + CSS + az miktarda JavaScript. Ek kütüphane, derleme adımı ve **yeni veritabanı tablosu yok**.
Arayüz dili İngilizce, telefon ekranına uyumlu.

## 1. Önizleme (backend ve veritabanı gerekmez)

```bash
pip install -r requirements.txt
cd preview
python manage.py runserver
```

Tarayıcıda http://127.0.0.1:8000 adresini aç. Parola olarak herhangi bir şey yazabilirsin:

| E-posta | Rol |
|---|---|
| student@example.edu | Öğrenci |
| officer@example.edu | Kulüp yöneticisi |
| admin@example.edu | Sistem yöneticisi |

Veriler yalnızca önizleme için örnektir (`preview/preview_site/sample_data.py`). Formlar gönderilir ama hiçbir şey kaydedilmez. Gerçek CRUD, parola doğrulama, PostgreSQL bağlantısı ve transaction testleri bu ZIP'in kapsamı dışındadır.
Parola kontrolü yoktur; `preview/` klasörü gerçek projeye **taşınmaz**.

## 2. Dosya yapısı

```
templates/
  base.html               ortak iskelet
  partials/               menü, durum etiketi, etkinlik kartı vb.
  auth/ account/          giriş, profil
  student/                kulüp, etkinlik, kayıt, duyuru, yoklama
  manage/                 kulüp yöneticisi ekranları (admin de kullanır)
  sysadmin/               yalnızca admin ekranları
  reports/                5 rapor
  403.html 404.html
static/  css/ js/ fonts/
preview/                  sadece deneme amaçlı
```

## 3. Dokümandaki ekranların karşılığı

| Kod | Ekran | Template |
|---|---|---|
| C01 | Giriş | auth/login.html |
| C02 | Profil, parola | account/profile.html |
| C03 | Çıkış | menüdeki "Log out" (POST) |
| S01 | Kulüp listesi, detayı | student/club_list.html, club_detail.html |
| S02 | Başvuru, üyeliklerim | student/club_detail.html, memberships.html |
| S03 | Etkinlikler, kayıt olma | student/event_list.html, event_detail.html |
| S04 | Kayıtlarım, iptal | student/registrations.html |
| S05 | Duyurular | student/announcements.html |
| S06 | Yoklama geçmişi | student/attendance.html |
| O01 | Kulüplerim, düzenleme | manage/my_clubs.html, club_edit.html |
| O02 | Başvurular, üyeler | manage/members.html |
| O03 | Etkinlik yönetimi | manage/events.html, event_form.html |
| O04 | Etkinlik kayıtları | manage/registrations.html |
| O05 | Duyuru yönetimi | manage/announcements.html, announcement_form.html |
| O06 | Yoklama alma | manage/attendance.html |
| A01 | Kullanıcılar | sysadmin/users.html, user_form.html |
| A02 | Kategoriler | sysadmin/categories.html |
| A03 | Kulüpler | sysadmin/clubs.html, club_form.html |
| A04 | Üyelikler, officer atama | sysadmin/memberships.html |
| A05 | Kulüp kayıtları | manage/ ekranları (ekleme ve silme düğmeleri admin'e görünür) |
| A06, R01-R05 | Raporlar | reports/ |

## 4. Backend'e bağlama (backend'i yazan arkadaş için)

1. `templates/` ve `static/` klasörlerini Django projesine kopyala; `TEMPLATES["DIRS"]` ve `STATICFILES_DIRS` ayarlarına ekle.
2. URL adlarını `preview/preview_site/urls.py` dosyasındakiyle **aynı** tut. Template'ler `{% url 'ad' id %}` kullanır.
3. Context processor'lar: `request`, `messages` ve oturumdaki kullanıcıyı veren kendi işlevin:

```python
def current_user_context(request):
    # {"user_id": .., "name": .., "email": .., "role": ..} veya None
    return {"current_user": get_logged_in_user(request)}
```

4. Ek tablo gerekmemesi için:

```python
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
```

5. İşlem sonucunu `messages.success(...)` / `messages.error(...)` ile bildir. Form hatalarını
   `errors = {"alan_adı": "mesaj", "form": "genel mesaj"}` olarak gönder.
   Hatada formun dolu kalması için girilen değerleri ilgili nesneyle geri yolla (ör. `event`).
6. Form alan adları sütun adlarıyla aynıdır. Ek alanlar: `password`, `new_password`, `confirm_password`. `current_password` JAD kararı gereği frontend formunda yoktur.
7. Tarihleri metin değil `datetime` nesnesi olarak gönder.

### Her sayfanın beklediği veriler

Liste elemanları sözlük ya da nesne olabilir; anahtarlar sütun adlarıdır. Ek alanlar parantez içindedir.

| URL adı | Context |
|---|---|
| login | values, errors |
| profile | profile (name, email, role) |
| club_list | clubs (+category_name) |
| club_detail | club (+category_name), membership veya None |
| event_list | events (+club_name, confirmed_count, places_left) |
| event_detail | event (+club_name, confirmed_count, places_left, has_started), registration veya None (+can_cancel) |
| my_memberships | memberships (+club_name) |
| my_registrations | registrations (+event_title, start_at, can_cancel, can_register_again) |
| attendance_history | records (event_id, event_title, start_at, attended_at) |
| announcement_list | announcements (+club_name, author_name) |
| my_clubs | clubs (+category_name, member_count, pending_count) |
| manage_* (hepsi) | club (+category_name) |
| manage_members | pending, members (+name, email) |
| manage_events | events (+confirmed_count, places_left, cancelled_count, attended_count, can_delete) |
| manage_event_create / edit | event, is_new (yalnızca create) |
| manage_registrations | event (+confirmed_count, places_left, cancelled_count, attended_count), registrations (+name, email, has_attendance), students (yalnızca admin) |
| manage_attendance | event, rows (registration_id, name, attendance_id, attended_at) |
| manage_announcements | announcements (+author_name) |
| manage_announcement_create / edit | announcement, is_new (yalnızca create) |
| user_list | users (+can_delete) |
| user_create / edit | user_obj, is_new (yalnızca create) |
| category_list | categories (+club_count) |
| admin_club_list | clubs (+category_name, can_delete) |
| admin_club_create / edit | club, categories, is_new (yalnızca create) |
| membership_list | memberships (+name, club_name), users, clubs |
| report_memberships | rows (club_name, category_name, member_count), categories, filters |
| report_places | rows (title, club_name, start_at, capacity, confirmed_count, places_left) |
| report_participation | rows (name, attended_count), filters (from, to) |
| report_activity | rows (club_name, event_count), filters (from, to) |
| report_attendance | rows (title, club_name, confirmed_count, attended_count, rate) |

Django ORM kullanılıyorsa `category_name`, `confirmed_count` gibi ek alanları `annotate()` ile üretmek gerekir.
`can_delete`: bağlı hiçbir satır yoksa `True` (iptal edilmiş kayıtlar da bağlı sayılır).

## 5. Backend'in sorumluluğunda olanlar

Düğmeleri gizlemek **güvenlik değildir**. Her istekte şunlar sunucuda kontrol edilmeli (dokümanın 5. bölümü):
rol ve kulüp yetkisi, kapasite (`SELECT FOR UPDATE`), tekrar eden başvuru/kayıt, onaylanmamış kayda yoklama,
tarih ve durum geçerliliği, parola hash'leme.

## 6. SQL sözleşmesi (doğrulandı)

Week 1 kaynak ZIP'indeki `03_schema.sql` ile aşağıdaki değerler doğrulandı. Orijinal SQL dosyası referans olarak `docs/reference/03_schema.sql` konumunda, değiştirilmeden bulunuyor; frontend çalıştırmak için SQL çalıştırılmaz.

| Sütun | Varsayılan değerler |
|---|---|
| users.role | student, officer, **admin** |
| clubs.status | active, inactive |
| memberships.membership_role | member, officer |
| memberships.status | pending, approved, rejected, withdrawn |
| event_registrations.status | confirmed, cancelled |

Son JAD belgesi ile uyumlu olarak:
- Liste ekranlarında kapsam dışı arama/filtreler yok; R01, R03 ve R04 rapor filtreleri korunur.
- Kulüp/etkinlik liste kartlarında üyelik/kayıt durum etiketi yok; kulüp detayında etkinlik ve duyuru listesi yok.
- C02 yeni parola ve tekrar alanları, eşleşme kontrolü; mevcut parola alanı yok.
- S02 yalnızca student; A04 formunda status; O03/O04 dört sayaç.
- Tüm URL adları korunmuştur. Gerçek backend ekibinin dört sayacı ve yetkili context'i sağlaması gerekir.

## 7. Testler ve kapsam

```bash
python tests/test_preview.py
```

Bu test 3 rolün sayfalarını, şablon linklerini, CSRF'li POST form adreslerini, rol kısıtlamalarını, örnek raporları ve sayaçları kontrol eder. Gerçek backend, şifre doğrulama ve kalıcı CRUD yapmaz.

İsteğe bağlı tarayıcı testi: Playwright ve Chromium kurulu olduğunda `python tests/browser_preview.py`. Gerekirse `CHROMIUM_PATH` ortam değişkenini Chromium çalıştırılabilir dosyasına ayarla. Bu paketler uygulamanın çalışması için gerekli değildir. Test kodu ve sonuçları `tests/` ve `docs/` içinde.

`preview/` yalnızca test/önizlemedir. Gerçek projeye yalnızca `templates/` ve `static/` aktarılır; üretim URL/view entegrasyonu mevcut backend ile yapılır. Gerçek parola, .env ve seed paylaşılmaz. `docs/reference/03_schema.sql` belgelerdeki SQL kaynağıdır; değiştirilmemiştir ve otomatik çalıştırılmaz. `docs/FE_GOREV_KONTROLU.md` hangi görevlerin frontend düzeyinde doğrulandığını açıklar.

