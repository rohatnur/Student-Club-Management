# Student Club Management — Frontend görev kontrolü

Frontend: Yasemin Yavuz | Branch hedefi: frontend | Önizleme kontrolü: 18.12.2026

## Kaynaklar

- Frontend_Gorev_Plani_Yasemin(1).docx (FE-01–FE-14)
- Student Club Management(4).pdf (proposal; pp. 1–5)
- StudentClubManagement_Week1_UserDesign(1).zip: 01_ERD_Diagram.pdf, 02_Data_Dictionary_and_3NF.pdf (özellikle §4–6), 03_schema.sql, 04_Wireframes_and_JAD_Log.pdf (özellikle JAD Part 1)
- campus-clubs-frontend.zip (başlangıç kodu)

Veritabanı tasarımı: 8 tablo, 38 sütun. Kaynaktaki SQL dosyası değiştirilmeden reference klasöründe tutulmuştur.
Mevcut CSS tasarımı, HTML/CSS/JS ve Django template teknolojisi, fontlar, URL adları (58) korunmuştur. Başlangıç ZIP'i değiştirilmedi. Bu paketteki preview, gerçek backend değildir ve üretime taşınmaz.

## Görevler

| ID | Durum | Kanıt / kalan iş |
|---|---|---|
| FE-01 | Frontend doğrulandı | base, sidebar, C01/C03, 3 rol menüleri, POST logout, mobil navigasyon |
| FE-02 | Mock UI doğrulandı | S01–02, O01–02; başvuru/geri çekme/yeniden başvuru ve onay/ret formları. Gerçek durum değişimi backend'e bağlı. |
| FE-03 | Mock UI doğrulandı | A01–04, A05/O03 CRUD ekranları, referanslı delete gizleme; canlı CRUD bekliyor. |
| FE-04 | Frontend doğrulandı | maxlength, required, email, password 8+, eşleşme, select, event start/end ve pozitif capacity. Sunucu validasyonu backend'e bağlı. |
| FE-05 | Entegrasyon bekliyor | URL/context/form sözleşmesi README'de; POST önizleme testi var. pgAdmin round-trip, duplicate, CHECK, FK/RESTRICT canlı testi yapılmadı. |
| FE-06 | Ortak teslim bekliyor | Gerçek Sprint 1 demo log, Rohat SELECT çıktıları, lab feedback ve Git push yapılmadı; örnek veri canlı çıktı diye sunulmadı. |
| FE-07 | Mock UI doğrulandı | S03/04, O03/04 kayıt/iptal/yeniden kayıt, doluluk, dört sayaç ve katılımcı ekranı. |
| FE-08 | Mock UI doğrulandı | S05/O05/A05 duyuru ekranları, author input yok, event full durumu. Canlı duplicate/capacity işlemleri bekliyor. |
| FE-09 | Mock UI doğrulandı | O06/A05 confirmed liste, Present/Not marked, Save/Remove/Mark present, S06 geçmiş. |
| FE-10 | Mock UI doğrulandı | 5 report tabı, category/date/semester filtreleri, N/A, assigned club scope ve hesaplanan örnek sayılar. SQL report entegrasyonu bekliyor. |
| FE-11 | Frontend doğrulandı | C02 name/email/new password/confirm, readonly role; A05 admin kayıt ve attendance kontrolleri. |
| FE-12 | Mock test başarılı; canlı entegrasyon bekliyor | 3 rol, hata ekranları, rapor filtreleri, form validasyonu; gerçek RBAC ve DB entegrasyonu yapılmadı. |
| FE-13 | Mock test başarılı; canlı final bekliyor | Navigasyon, POST ve tarayıcı kontrolü. Backend bağlanınca tüm akışlar tekrar test edilmeli. |
| FE-14 | Kısmen hazır | README, preview ekran görüntüleri ve test kodu hazır; canlı demo, Git push ve ortak prova yapılmadı. |

## JAD uyumu için gerekli düzeltmeler
1. O03 ve O04'e confirmed, places left, cancelled, attended sayaçları.
2. Liste ekranlarındaki kapsam dışı filtreler kaldırıldı; rapor filtreleri korundu.
3. Student listelerinden üyelik/kayıt badge'leri, club detail'den etkinlik/duyuru listeleri kaldırıldı.
4. C02 current password kaldırıldı, iki yeni parola alanı eşleşme kontrolü eklendi.
5. My memberships menüsü ve örnek route yalnızca student.
6. A04 Add membership formuna status.
7. Mock kayıtlarına göre sayaçlar, yetki ayrımı, tarih filtreleri ve 404 düzeltildi. Mock verilerin değiştirilmesi gerçek DB şemasını değiştirmez.

## Gerçek projeye entegrasyon

Backend lead ile mevcut 58 URL adını, form field names ve view context'leri karşılaştır (README §4).
Gerçek proje yalnızca templates/static klasörlerini kullanır. Üretimde parola doğrulama, CSRF, role + club assignment, POST, FK ve transaction validasyonu backend tarafından yapılır; mock preview içindeki login ve no-op POST gerçek güvenlik veya veri kalıcılığı değildir.
Güncel Django backend ve PostgreSQL bağlantısı bu kaynaklarda bulunmadığı için FE-05/06, FE-12–14 canlı teslim kapıları kapalıdır.

Önizleme screenshot'ları yalnızca örnek veriyi gösterir. Gerçek lab feedback boş olduğu için doldurulmamıştır. Gerçek Sprint 1 Demo Log, ekip canlı uygulama ve pgAdmin SELECT kanıtı hazır olduğunda düzenlenmelidir.
