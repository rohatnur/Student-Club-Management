"""Optional local Chromium checks: install playwright, then run this script.
Requires a Chromium install (set CHROMIUM_PATH if not /usr/bin/chromium).
Preview only. No real backend or database is exercised.
"""
from pathlib import Path
import os, sys, subprocess, time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
base = "http://127.0.0.1:8766"
out = root / "docs" / "preview_screenshots"
out.mkdir(parents=True, exist_ok=True)
server = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8766", "--noreload"],
    cwd=root / "preview", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for i in range(40):
        try:
            with urlopen(base + "/login/", timeout=1) as r:
                assert r.status == 200
            break
        except OSError:
            if i == 39: raise
            time.sleep(.25)
    with sync_playwright() as p:
        exe = os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium")
        browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"], headless=True)
        errors = []
        for role in ("student", "officer", "admin"):
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base+"/login/")
            page.locator("#email").fill(role+"@example.edu")
            page.locator("#password").fill("demo")
            page.get_by_role("button", name="Log in").click()
            assert page.locator(".sidebar-user .role").count() == 1
            if role == "student":
                page.screenshot(path=out/"student-clubs.png", full_page=True)
                page.goto(base+"/clubs/3/")
                page.get_by_role("button", name="Apply for membership").click()
                assert page.get_by_text("Preview mode: form submitted. No data was saved.").count() == 1
                page.goto(base+"/events/2/")
                assert page.get_by_role("button", name="Event is full").is_disabled()
                page.goto(base+"/profile/")
                page.locator("#new_password").fill("TestPass12")
                page.locator("#confirm_password").fill("Different123")
                assert page.locator("#confirm_password").evaluate("(e)=>!e.checkValidity()")
                page.locator("#confirm_password").fill("TestPass12")
                assert page.locator("#confirm_password").evaluate("(e)=>e.checkValidity()")
                page.goto(base+"/events/")
                page.set_viewport_size({"width": 390, "height": 844})
                page.get_by_role("button", name="Menu").click()
                assert page.locator(".menu-toggle").get_attribute("aria-expanded")=="true"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=out/"student-mobile.png", full_page=True)
            elif role == "officer":
                assert page.get_by_role("link", name="My memberships").count() == 0
                page.goto(base+"/manage/clubs/1/events/")
                assert page.get_by_role("columnheader", name="Cancelled").count() == 1
                assert page.get_by_role("columnheader", name="Attended").count() == 1
                page.screenshot(path=out/"officer-events.png", full_page=True)
                page.goto(base+"/manage/clubs/1/events/new/")
                page.locator("#title").fill("Test event")
                page.locator("#start_at").fill("2030-01-05T12:00")
                page.locator("#end_at").fill("2030-01-05T11:00")
                assert page.locator("#end_at").evaluate("(e)=>!e.checkValidity()")
                page.locator("#end_at").fill("2030-01-05T13:00")
                page.locator("#capacity").fill("0")
                assert page.locator("#capacity").evaluate("(e)=>!e.checkValidity()")
                page.locator("#capacity").fill("10")
                assert page.locator("#capacity").evaluate("(e)=>e.checkValidity()")
                page.get_by_role("button", name="Create event").click()
                assert page.get_by_text("Preview mode: form submitted. No data was saved.").count()==1
            else:
                page.goto(base+"/admin/memberships/")
                assert page.locator("#status option").count() == 4
                page.goto(base+"/reports/attendance/")
                assert page.get_by_text("N/A", exact=True).count() >= 1
                page.screenshot(path=out/"admin-report.png", full_page=True)
            page.close()
        assert not errors, errors
        browser.close()
        print("PASS Chromium: student, officer, admin; mobile menu, full event, preview submit, password match, date and capacity constraints, report N/A; no JS exceptions.")
finally:
    server.terminate()
    server.wait(timeout=10)
