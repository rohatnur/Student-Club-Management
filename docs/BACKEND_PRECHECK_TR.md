# Final backend doğrulama — 26 Aralık 2026

**Kaynak:** Rohat'ın Final_Sprint_Database_Aligned(1).zip (SQL kaynakları değiştirilmedi).
**Ortam:** ayrı, geçici PostgreSQL 16.2 veritabanı; Django, gerçek PostgreSQL bağlantısı
ve restricted club_app_login (club_app üyesi). Yasemin'in son önceki templates/static
dosyaları yalnızca test ortamında birleştirildi; ZIP'e eklenmedi.

| Kontrol | Sonuç |
|---|---|
| Django manage.py check | 0 sorun |
| Gerçek RBAC | restricted login ve 5 view erişimi doğrulandı; schema CREATE yok |
| Regresyon + Final Sprint | 39/39 başarılı |
| Stored function, duplicate, capacity ve rollback | başarılı |
| JSONB gerçek PostgreSQL kayıt ve iki filtre | başarılı |
| Eşzamanlı son kontenjan / attendance-cancel | başarılı |
| Beş gerçek view, tarih/category/club scope, N/A | başarılı |
| Seed | 8 tablo, 210 satır, 25 parola hash'i |
| Seeded HTTP | admin/officer/student girişleri; M:N, duplicate email, kayıt/iptal/tekrar kayıt, duyuru/yoklama, yetki ve raporlar |
| Seed korunması | workflow rollback sonrası yine 210 satır |

İlk seeded test çalıştırmasında Django file-session klasörü değişimi nedeniyle login
kontrolü başarısız oldu; geçici session klasörü iki aşama için ortak tutuldu. Düzeltilen
son çalıştırma tamamen başarılıdır. Tam terminal çıktısı BACKEND_TEST_RESULTS.txt içindedir.
Bu testler SQLite veya mock değildir; SQL gerçekten PostgreSQL üzerinde yürütülmüştür.

Sınırlar: test ortamı PostgreSQL 16.2, kullanıcının Windows 18.7 kurulumu değil.
Yasemin'in henüz hazırladığı yeni frontend paketi test edilmedi; Rohat'ın ayrı DuckDB,
EXPLAIN kanıtları ve manual transactions_test.sql işlemleri onun sorumluluğunda.
Cloudflare yayını, son ortak entegrasyon ve teslim kanıtları henüz yapılmadı.
Week 1/2 raporlarını veya orijinal Git branch'lerini değiştirmedik.
