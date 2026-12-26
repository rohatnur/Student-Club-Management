# Frontend - Week 4 (Yasemin Yavuz, branch `frontend`)

`03_Source_Code/` = Week 3 dosyaların + Week 4. Aynı yollarla proje üzerine kopyalanır.

## Durum
| Görev | Durum |
|---|---|
| FE-09 Yoklama (officer/admin ve öğrenci geçmişi) | Şablon hazır |
| FE-10 R01–R05 rapor sayfası | Şablon hazır |
| FE-11 Menü, butonlar, CSRF | Şablon hazır; 403/404 yetki kontrolü backend'de |
| FE-12 Canlı bağlantı ve üç rolle test | **YAPILMADI**, Berra'nın backend'i gerekiyor |

## Week 3'e göre değişenler
Yeni: `manage/attendance.html`, `manage/reports.html`, `student/attendance.html`.
Değişen: `partials/navigation.html` (My attendance, Reports), `partials/club_tabs.html` (Events işareti),
`manage/registrations.html` (Manage attendance butonu), `static/ui/css/main.css` (sona 2 kural).

## Birleştirme uyarısı
Menü `my_attendance` ve `reports` URL adlarını kullanır. Berra'nın Week 4 backend'i gelmeden
kopyalanırsa sayfalar `NoReverseMatch` hatası verir. Week 3 `PREVIEW_ONLY` da bu iki adı içermez.
Sözleşme gereği Week 3 main'e merge edilmeden Week 4 main'e gönderilmemeli.

## Yapılan kontroller
- `python frontend_checks/check_templates.py` (önce `pip install django`): 14 test geçti. Week 3 sayfalarının
  render edilmesi de dahil.
- Week 4 sayfaları ve kayıt listesi gerçek `main.css` + `ui.js` ile 1100 ve 390 px genişlikte açıldı:
  sayfa taşması ve JS hatası yok. Dar ekranda tablolar Week 3'teki gibi kendi içinde yana kayar.
- Remove onay soruyor; etkinlik saatleri dışındaki giriş gönderilmiyor, bitiş saati kabul ediliyor.

Veriler sahtedir; `base.html`, `badge.html`, `seats.html` taklit edildi. PostgreSQL ve gerçek view'lar kullanılmadı.

## Berra ile doğrulanacaklar
- [ ] URL adları ve context alanları sözleşmeyle aynı
- [ ] Ek olarak kullanılan alanlar: `row.event.start_at` (öğrenci geçmişi), R02/R05'te `start_at`
- [ ] `filter_form` tarih alanları `type="date"` widget'ı kullanıyor mu
- [ ] Üç rol; yanlış rol 403, yabancı kulüp 404
- [ ] Mark present / Edit / Remove PostgreSQL'e yansıyor, mesajlar görünüyor
- [ ] R01–R05 aynı filtrelerle Rohat'ın SQL sonuçlarıyla eşleşiyor
