"""Optional Playwright acceptance checks. Uses a temporary database."""
import logging
from tempfile import TemporaryDirectory
from threading import Thread

from werkzeug.serving import make_server

from app import create_app


def check(browser, base):
    page = browser.new_page(reduced_motion="no-preference")
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for width, height in [(1326, 600), (1280, 800), (390, 844), (320, 640)]:
        page.set_viewport_size(dict(width=width, height=height))
        page.goto(base)
        page.wait_for_function("scrollY > 1")
        page.wait_for_timeout(1700)
        for selector in ("#features .chapter", "#feature-heading", "#features .examples"):
            box = page.locator(selector).first.bounding_box()
            top = page.locator(".topbar").bounding_box()
            print(width, selector, box, flush=True)
            assert top["y"] + top["height"] <= box["y"] < height - box["height"]
        assert page.locator(".previews").bounding_box()["y"] < height - 60
        assert page.locator("#features .chapter").bounding_box()["y"] < top["y"] + top["height"] + 25
    page.goto(base)
    page.mouse.wheel(0, 125)
    page.wait_for_timeout(500)
    y = page.evaluate("scrollY")
    page.wait_for_timeout(7400)
    assert page.evaluate("scrollY") == y
    page.emulate_media(reduced_motion="reduce")
    page.goto(base + "/?demo-check=1#login")
    page.locator("#access-dialog [data-demo]").click()
    page.locator("#sample-results details").first.wait_for()
    assert page.locator("#sample-results details").count() == 5
    page.select_option("#sample-period", "30")
    assert page.locator("#sample-results details").count() == 12
    assert page.evaluate("document.querySelector('#sample-report').scrollWidth <= innerWidth")
    page.click("#sample-report button")
    assert page.request.get(base + "/api/stats").status == 401
    assert page.request.post(base + "/api/auth/register", data=dict(
        username="qa_test", password="test-password-123", first_name="Eva", last_name="Allen")).ok
    page.goto(base)
    page.click("#home-tracker")
    page.click("#page-tracker [data-demo]")
    page.locator("#sample-results details").first.wait_for()
    page.click("#sample-report button")
    page.get_by_text("Create Your First Workout", exact=True).click()
    assert page.locator("#goal-note").count() == 0
    original_theme = page.locator("html").get_attribute("data-theme")
    for theme in ("dark", "light"):
        page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
        for width in (1440, 390, 320):
            page.set_viewport_size(dict(width=width, height=800))
            group = page.locator("#planner-form .planner-group").first
            goal = page.locator("#goal-trigger").bounding_box()
            difficulty = page.locator(".difficulty-field").bounding_box()
            assert group.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
            assert abs(goal["width"] - difficulty["width"]) <= 1
            assert difficulty["y"] >= goal["y"] + goal["height"]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("theme => document.documentElement.dataset.theme = theme", original_theme)
    page.set_viewport_size(dict(width=320, height=640))
    page.click("#recommend-button")
    assert "goal" in page.inner_text("#planner-message")
    page.click("#goal-trigger")
    page.click('[data-goal="overall_fitness"]')
    page.locator("#equipment-options label").first.click()
    page.click("#no-equipment")
    assert not page.locator("#equipment-options :checked").count()
    page.evaluate("""() => {
      const original = window.fetch;
      window.calls = 0;
      window.fetch = (url, opts) => {
        if (url !== "/api/recommendations") return original(url, opts);
        window.calls++;
        return new Promise(resolve => window.failPreview = () => {
          window.fetch = original;
          resolve(Response.json({error:"Test error"}, {status:503}));
        });
      };
    }""")
    page.click("#recommend-button")
    page.wait_for_function("!!window.failPreview")
    assert page.is_disabled("#recommend-button")
    assert page.is_visible("#recommend-button .busy-wheel")
    page.evaluate("document.querySelector('#planner-form').requestSubmit()")
    assert page.evaluate("window.calls") == 1
    page.evaluate("window.failPreview()")
    page.wait_for_selector("#recommend-button:enabled")
    assert "Test error" in page.inner_text("#planner-message")
    page.click("#recommend-button")
    page.wait_for_selector("#start-button")
    page.wait_for_timeout(900)
    box = page.locator("#start-button").bounding_box()
    assert 0 < box["y"] < 640 - box["height"], box
    assert not errors, errors
    print("PASS presentation checks")


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        app = create_app(dict(TESTING=True, DATABASE=tmp + "/test.db"))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            check(pw.chromium.launch(), f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
