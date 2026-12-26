# PREVIEW ONLY - do not merge

`clubs/week3_preview.py` is a small stand-in for BE-08/09/10. It follows the URL names and context names of
`04_Frontend_Reference` so the Week 3 templates can be run and tested before Berra's views exist.
Berra's real views replace it. It must not go to the team branch.

## Run it on a copy of the Week 2 project

1. Copy the Week 2 project (`03_Source_Code`) to a new folder, then copy the Week 3 files from `../03_Source_Code/` over it.
2. Copy `clubs/week3_preview.py` into the project's `clubs/` folder.
3. In `clubs/urls.py` add the line `from .week3_preview import urlpatterns as week3_urls` under `from . import screens as v`,
   and as the last line of the file: `urlpatterns = week3_urls + urlpatterns`
4. Set up the database and `.env` exactly as in the Week 2 README, then `python manage.py runserver`.
   Demo accounts: admin@example.com, officer1@example.com, student1@example.com (password `Demo1234`).
5. Optional test (needs a fresh database loaded from `schema.sql` and `seed.sql`; it changes data):
   `python tests/e2e_week3.py` from the project folder with the same environment variables as the server.

The preview rules (event must be in the future, capacity checked under a row lock, officer only for assigned clubs,
admin-only create/delete) are a guess at what BE-08/09 should do. Berra's version is the one that counts.
