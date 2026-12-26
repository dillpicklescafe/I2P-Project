"""Optional mobile layout checks. Run with Playwright WebKit and Chromium installed."""
import logging
from tempfile import TemporaryDirectory
from threading import Thread
from werkzeug.serving import make_server
from app import create_app

SIZES = [(w, 800) for w in (320, 360, 375, 390, 393, 414, 430, 768)]
SIZES += [(568, 320), (844, 390), (1024, 768), (1366, 820)]


def check(page, name):
    print(page.context.browser.browser_type.name, name, flush=True)
    page.evaluate("window.scrollTo(0,0)")
    for theme in ("light", "dark"):
        page.evaluate("""theme => {
          document.documentElement.dataset.theme = theme;
          if (typeof updateThemeButton === 'function') updateThemeButton();
        }""", theme)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function("""() => {
              const nav = document.querySelector('.signed-in #app-nav');
              if (!nav || !nav.offsetHeight || innerWidth >= 1000) return true;
              const r = nav.getBoundingClientRect();
              return r.bottom <= innerHeight && r.top >= innerHeight-130;
            }""")
            problems = page.evaluate("""() => {
              const errors = [];
              if (document.documentElement.scrollWidth > innerWidth + 1) errors.push("page");
              // The decorative Lumi illustration extends outside the login dialog.
              // Measure the scrollable form itself and keep checking the outer bounds.
              for (const e of document.querySelectorAll('#auth-section, button, h1, h2, input, .nav-link, dialog, .history-card, .selection-controls, .nav-link > span')) {
                const r = e.getBoundingClientRect();
                if (!r.width || getComputedStyle(e).visibility === 'hidden') continue;
                if (r.left < -1 || r.right > innerWidth+1 || e.scrollWidth > e.clientWidth+2 && e.clientWidth && !e.matches('input, #sample-graph button, #access-dialog'))
                  errors.push(e.id || e.className || e.textContent.slice(0,20));
              }
              const avatar = document.querySelector('#app-nav .account-avatar');
              if (avatar?.offsetWidth && innerWidth < 1000 && getComputedStyle(avatar).visibility !== 'hidden') {
                const a = avatar.getBoundingClientRect(), b = avatar.firstElementChild.getBoundingClientRect();
                const center = r => r.top + r.height/2;
                if (a.width !== a.height || Math.abs(center(a)-center(b)) > 1 ||
                    Math.abs(a.left+a.width/2-b.left-b.width/2)>1 || b.width>a.width ||
                    [...document.querySelectorAll('#app-nav svg')].some(e=>Math.abs(center(e.getBoundingClientRect())-center(a))>1))
                  errors.push(['avatar',a.width,a.height,center(a),center(b),center(document.querySelector('#app-nav svg').getBoundingClientRect())]);
                const nav = document.querySelector('#app-nav').getBoundingClientRect();
                const links = [...document.querySelectorAll('#app-nav .nav-link')];
                if (links.length !== 6 || nav.bottom > innerHeight || nav.top < innerHeight-130 ||
                    links.some(link => link.offsetWidth < 44 || link.offsetHeight < 44 ||
                      Math.abs(link.offsetWidth-links[0].offsetWidth)>1 ||
                      link.lastElementChild.getBoundingClientRect().bottom > nav.bottom))
                  errors.push(['navigation',nav.top,nav.bottom,innerHeight,links.map(l=>l.offsetWidth)]);
                for (const group of document.querySelectorAll('.history-actions')) {
                  if (!group.offsetWidth) continue;
                  const remove = group.querySelector('.record-delete-button').getBoundingClientRect();
                  const action = group.querySelector('.resume-session,.history-redo').getBoundingClientRect();
                  if (Math.abs(center(action)-center(remove)) > 1 || remove.left-action.right > 12 ||
                      Math.abs(remove.right-group.getBoundingClientRect().right)>1)
                    errors.push('workout actions');
                }
                for (const tools of document.querySelectorAll('.selection-controls:not([hidden])')) {
                  const rows = new Set([...tools.children].map(e=>Math.round(center(e.getBoundingClientRect()))));
                  if (rows.size !== (innerWidth <= 460 ? 2 : 1)) errors.push('toolbar');
                }
              }
              return errors;
            }""")
            assert not problems, (name, theme, width, problems[:8])


def run(browser, base):
    page = browser.new_page(is_mobile=True, has_touch=True, reduced_motion="reduce")
    page.set_default_timeout(6000)
    page.on("pageerror", lambda error: print(error))
    page.goto(base)
    check(page, "landing")
    page.goto(base + "/?access#login")
    page.wait_for_selector("#access-dialog[open]")
    check(page, "login")
    page.locator("#access-dialog [data-demo]").click()
    page.wait_for_selector("#sample-results details")
    check(page, "demo")
    page.goto(base + "/#login")
    page.locator('.site-access [data-auth-mode=register]').evaluate("e=>e.click()")
    check(page, "signup")
    response = page.request.post(base + "/api/auth/register", data=dict(
        username="mobile_test", password="test-password-123", first_name="Eva", last_name="Allen"))
    assert response.ok, response.text()
    page.goto(base + "/")
    page.wait_for_selector(".signed-in #app-nav .account-avatar")
    for name in ("home", "build", "library", "profile", "tracker"):
        page.evaluate("name=>showPage(name)", name)
        check(page, name)
        if name == "library":
            page.locator(".library-exercise-card").first.tap()
            check(page, "exercise")
            page.keyboard.press("Escape")
    page.wait_for_selector(".history-empty")
    assert not page.locator("#history-enter-selection").is_visible()
    page.evaluate("""() => {
        const item = {session_id:'example', goal:'accessibility', duration:15, total_duration:15,
          exercises:[{sets:7}], completed_set_keys:[], date:'2026-01-01', total_sets:7, total_exercises:1};
        latestHistory=[item];
        renderHistory(latestHistory);
        renderPausedWorkouts([{...item,goal:'SuperLongWorkoutName'.repeat(3)}]);
    }""")
    check(page, "cards")
    for initials in ("JJ", "EA", "WW", "Z"):
        page.locator("#app-nav .account-avatar > span").evaluate("(e,s)=>e.textContent=s", initials)
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.locator("#app-nav .account-avatar").evaluate("""e=>{
          const a=e.getBoundingClientRect(), range=document.createRange();
          range.selectNodeContents(e.firstElementChild);
          const b=range.getBoundingClientRect();
          return b.left>=a.left && b.right<=a.right && b.top>=a.top && b.bottom<=a.bottom &&
                 Math.abs(b.left+b.width/2-a.left-a.width/2)<1.5 &&
                 Math.abs(b.top+b.height/2-a.top-a.height/2)<2;
        }""")
    page.evaluate("""async () => {
      const e=document.querySelector('#app-nav .account-avatar'), img=e.querySelector('img');
      img.src='/static/illustrations/exercises/exercise-92.webp';
      await img.decode();
      img.hidden=false;
      e.firstElementChild.hidden=true;
    }""")
    assert page.locator("#app-nav .account-avatar img").evaluate("""img=>{
      const r=img.getBoundingClientRect(), s=getComputedStyle(img);
      return r.width===22 && r.height===22 && s.objectFit==='cover' && s.objectPosition==='50% 50%';
    }""")
    page.evaluate("""() => {
      const e=document.querySelector('#app-nav .account-avatar');
      e.querySelector('img').hidden=true;
      e.firstElementChild.hidden=false;
      window.scrollTo(0,document.documentElement.scrollHeight);
    }""")
    assert page.evaluate("""document.querySelector('#logout-button').getBoundingClientRect().bottom <=
                            document.querySelector('#app-nav').getBoundingClientRect().top""")
    for kind in ("paused", "history"):
        def control(action):
            return page.locator(f"#{kind}-{action}")
        for attempt in range(2):
            assert not control("selection-controls").is_visible()
            control("enter-selection").tap()
            assert not control("enter-selection").is_visible()
            assert control("delete-selected").is_disabled()
            assert not page.locator(".record-selection ~ .history-actions:visible").count()
            assert control("selected-count").inner_text() == "0 selected"
            control("select-all").tap()
            assert control("delete-selected").is_enabled()
            assert control("selected-count").inner_text() == "1 selected"
            if not attempt:
                check(page, kind)
            control("cancel-selection").tap()
    page.locator(".record-delete-button").first.tap()
    check(page, "dialog")
    page.locator("#record-delete-cancel").tap()
    prefs = dict(goal="first_pushup", level="beginner", equipment=[], duration=30)
    preview = page.request.post(base + "/api/recommendations", data=prefs).json()
    page.evaluate("args=>{showPage('build');showWorkoutPreview(...args)}", [preview, prefs])
    check(page, "preview")
    prefs.update(structure_mode="stagger", recommendation_seed=preview["recommendation_seed"])
    active = page.request.post(base + "/api/active-workout", data=prefs).json()
    page.evaluate("data=>{renderActiveWorkout(data.active_workout);openWorkoutSheet()}", active)
    check(page, "player")
    for phase in ("Workout", "Rest", "Get Ready"):
        page.evaluate("phase=>{freezeClock();clockState=newClock(phase,15);paintClock()}", phase)
        check(page, phase)
    page.goto(base + "/coach")
    check(page, "coach")
    page.locator("#open-settings").click()
    check(page, "coach settings")
    print(browser.browser_type.name, "done", flush=True)


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with sync_playwright() as pw:
        for engine in (pw.webkit, pw.chromium):
            with TemporaryDirectory() as tmp:
                app = create_app({"TESTING": True, "DATABASE": tmp + "/test.db"})
                server = make_server("127.0.0.1", 0, app, threaded=True)
                Thread(target=server.serve_forever, daemon=True).start()
                browser = engine.launch()
                run(browser, f"http://127.0.0.1:{server.server_port}")
                browser.close()
                server.shutdown()
