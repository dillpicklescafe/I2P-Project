"""Optional local Chromium regression check (Playwright is a test-only tool).

Run: LOCKIN_CHROMIUM=/path/to/chromium python test_critical_browser.py
Without LOCKIN_CHROMIUM, use Playwright's installed Chromium. No physical
camera, production database, or remote account is touched.
"""
import os
import tempfile
import threading
from datetime import date
from pathlib import Path

from flask import redirect, session
from werkzeug.serving import make_server

from app import create_app
from test_workout_analytics import sample
from workout_storage import create_user, save_workout


def main():
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory() as folder:
        db = str(Path(folder) / "critical.db")
        app = create_app(dict(TESTING=True, DATABASE=db, SECRET_KEY="local-browser-test",
                              SESSION_COOKIE_SECURE=False))
        owner = create_user("browser-test", "test", db)
        save_workout(sample(date.today().isoformat(), count=3, target=4), db, owner)

        @app.get("/critical-test-login")
        def test_login():
            session["user_id"] = owner
            return redirect("/coach")

        server = make_server("127.0.0.1", 0, app)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as pw:
                options = dict(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
                if os.environ.get("LOCKIN_CHROMIUM"):
                    options.update(executable_path=os.environ["LOCKIN_CHROMIUM"])
                browser = pw.chromium.launch(**options)
                page = browser.new_page(viewport=dict(width=390, height=844),
                                        reduced_motion="reduce")
                page.goto(base + "/coach")
                expect(page).to_have_url(base + "/#login")
                expect(page.locator("#auth-section")).to_be_visible()
                assert page.request.get(base + "/api/coach").status == 401
                page.goto(base + "/critical-test-login")
                page.wait_for_function("document.querySelector('#camera').onclick!==null")
                expect(page.locator("#begin")).to_be_hidden()
                expect(page.locator("#begin")).to_be_disabled()
                assert "practice without camera" not in page.locator("body").inner_text().lower()
                page.evaluate("""() => {navigator.mediaDevices.getUserMedia=async()=>{
                    throw new DOMException('denied','NotAllowedError'); };}""")
                page.locator("#camera").click()
                expect(page.locator("#status")).to_contain_text("declined")
                expect(page.locator("#camera")).to_be_visible()
                expect(page.locator("#begin")).to_be_hidden()
                page.select_option("#move", "17")
                page.locator("#automatic-progression").uncheck()
                page.locator("#open-settings").click()
                page.locator("#sample").click()
                page.wait_for_function("document.querySelector('#studio').dataset.positionReady==='true'")
                page.locator("#begin").click()
                expect(page.locator("#studio")).to_have_attribute("data-phase", "active", timeout=10000)
                page.wait_for_function("Number(document.querySelector('#live-value').textContent.split(':')[1])>=2",
                                       timeout=10000)
                # Pause browser time after the real sample timer has advanced.
                # This keeps the synthetic demo from changing phase while resizing.
                page.clock.install()
                page.clock.pause_at(page.evaluate("Date.now()") + 100)
                for theme in ("dark", "light"):
                    page.evaluate("(theme)=>document.documentElement.dataset.theme=theme", theme)
                    for width, height in ((375, 667), (390, 844), (430, 932), (1440, 900)):
                        page.set_viewport_size(dict(width=width, height=height))
                        page.evaluate("scrollTo({top:0,behavior:'instant'})")
                        result = page.evaluate("""() => {
                          const controls = document.querySelector('#studio .controls:not(.setup-controls)');
                          const readout = document.querySelector('.session-readout');
                          const box = e => e.getBoundingClientRect();
                          const blur = e => getComputedStyle(e).backdropFilter;
                          const visible = ['#live-value','#status','.coach-feedback','#pause','#set','#end']
                            .every(s=>{const r=box(document.querySelector(s)); return r.top>=0&&r.bottom<=innerHeight+1&&r.width>0&&r.height>0});
                          return {visible, bounds:['#live-value','#status','.coach-feedback','#pause','#set','#end'].map(s=>{const r=box(document.querySelector(s));return [s,r.top,r.bottom]}), noOverlap:box(controls).top>=box(readout).bottom-1,
                            preview:blur(document.querySelector('#studio .preview')),
                            button:blur(document.querySelector('#pause')),
                            outer:blur(document.querySelector('#studio')),
                            noOverflow:document.documentElement.scrollWidth<=innerWidth+1};
                        }""")
                        assert result["visible"] and result["noOverlap"] and result["noOverflow"], (theme,width,height,result)
                        assert result["preview"] == result["button"] == "none" and result["outer"] != "none", result
                        print("Coach", theme, width, height, "PASS", flush=True)
                        if os.environ.get("LOCKIN_SCREENSHOTS") and width in (375,1440):
                            page.screenshot(path=str(Path(os.environ["LOCKIN_SCREENSHOTS"])/f"coach-{theme}-{width}.png"))
                page.clock.resume()
                page.locator("#end").click()
                expect(page.locator("#save")).to_be_hidden()
                expect(page.locator("#save")).to_be_disabled()
                page.locator("#discard").click()
                expect(page.locator("#studio")).to_have_attribute("data-phase","setup")
                page.goto(base + "/")
                page.locator("[data-page-target=tracker]").first.click()
                expect(page.locator("#stat-rate")).to_have_text("100%")
                expect(page.locator("#stat-rate-detail")).to_have_text("1 of 1 sessions finished")
                expect(page.locator("#execution-summary .metric-gauge")).to_have_text("75%")
                expect(page.locator("#execution-summary")).to_contain_text("Planned sets completed")
                for theme in ("dark", "light"):
                    page.evaluate("(theme)=>document.documentElement.dataset.theme=theme", theme)
                    for width,height in ((375,667),(390,844),(430,932),(1440,900)):
                        page.set_viewport_size(dict(width=width,height=height))
                        page.evaluate("scrollTo({top:0,behavior:'instant'})")
                        result = page.evaluate("""() => {
                          const blur = e=>getComputedStyle(e).backdropFilter;
                          const nested=[...document.querySelectorAll('#page-tracker .prism select')].filter(e=>e.getClientRects().length);
                          return {sidebar:blur(document.querySelector('.topbar')), nested:nested.map(blur),
                            outer:blur(document.querySelector('#analytics .prism')),
                            noOverflow:document.documentElement.scrollWidth<=innerWidth+1};
                        }""")
                        assert result["sidebar"] == result["outer"] == "none", result
                        assert result["nested"] and all(v=="none" for v in result["nested"]), result
                        assert result["noOverflow"], (theme,width,height,result)
                        print("Tracker",theme,width,height,"PASS",flush=True)
                        if os.environ.get("LOCKIN_SCREENSHOTS") and width in (375,1440):
                            page.screenshot(path=str(Path(os.environ["LOCKIN_SCREENSHOTS"])/f"tracker-{theme}-{width}.png"))
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
