"""Real Chromium checks for the review surfaces and protected workout progression."""
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from werkzeug.serving import WSGIRequestHandler, make_server


class QuietRequests(WSGIRequestHandler):
    def log_request(self,*args,**kwargs):
        pass


def register(page,base,name):
    response=page.request.post(base+"/api/auth/register",data=dict(username=name,password="local-browser-password",
                                                                   first_name="Browser",last_name="Review"))
    assert response.status==201,response.text()


def seed_history(database,username):
    from database import connect
    from workout_storage import insert_completed_workout
    with closing(connect(database)) as db,db:
        owner=db.execute("SELECT id FROM users WHERE username=?",(username,)).fetchone()[0]
        for identifier,when,kit,exercise_name,key,seconds in (
            ("qa-earlier","2026-03-08",[], "Low-impact Squat and Reach",161,520),
            ("qa-latest","2026-03-10",["wall"], "Wall Push-up",1,615),
        ):
            exercise=dict(id=key, name=exercise_name, equipment=kit, phase="main", sets=2, reps=8)
            insert_completed_workout(db,dict(session_id=identifier,date=when,completed_at=when,
                            goal="overall_fitness",notes="",completed=True,elapsed_seconds=seconds,
                            plan=dict(exercises=[exercise],structure_mode="stagger",duration=15,estimated_seconds=600),
                            exercises=[dict(exercise_id=key,name=exercise_name,sets_completed=2,reps_completed=8,
                                            duration_minutes=1.5,notes="")]),owner)


def navigate(page,name):
    page.locator(f'[data-page-target="{name}"]').first.click()
    page.wait_for_function("(name) => !document.querySelector('#page-' + name).hidden",arg=name)


def layout(page,selector,surface,screenshots):
    for width,height in ((375,667),(390,844),(430,932),(1366,850)):
        page.set_viewport_size(dict(width=width,height=height))
        for theme in ("dark","light"):
            page.evaluate("(theme) => document.documentElement.dataset.theme = theme",theme)
            target=page.locator(selector).first
            target.wait_for(state="visible")
            bounds=target.bounding_box()
            assert bounds["width"] <= width+1, (surface,width,theme,bounds)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),(surface,width,theme)
            assert target.evaluate("(box) => box.scrollWidth <= box.clientWidth + 2"),(surface,width,theme)
            if screenshots and width in (390,1366):
                kind="mobile" if width==390 else "desktop"
                target.screenshot(path=screenshots/f"{surface}-{kind}-{theme}.png",animations="disabled")


def review_journey(page,base,database,screenshots):
    register(page,base,"review_browser")
    seed_history(database,"review_browser")
    failures=[]
    requested=[]
    page.on("pageerror",lambda error: failures.append(str(error)))
    page.on("request",lambda request:requested.append(request.url))
    page.goto(base,wait_until="domcontentloaded")
    navigate(page,"library")
    field=page.locator("#library-search")
    page.wait_for_function("libraryExercises.length > 0")
    assert not any("/api/library/search" in url for url in requested)
    field.fill("puhs up")
    page.locator('[data-library-related]').first.wait_for()
    assert page.locator('[data-library-related]').get_by_text("Wall Push-up",exact=True).count()==1
    layout(page,"#library-exercise-grid","library-search",screenshots)
    field.fill("wall push-up")
    assert page.get_by_role("heading",name="Wall Push-up",exact=True).count()==1
    page.route("**/api/library/search?*",lambda route:route.abort("connectionreset"))
    field.fill("squat")
    page.get_by_role("heading",name="Low-impact Squat and Reach",exact=True).wait_for()
    assert page.locator('[data-library-related]').count()==0
    page.unroute("**/api/library/search?*")
    field.fill("")
    page.wait_for_function("libraryExerciseGrid.querySelectorAll('article').length === libraryExercises.length")

    navigate(page,"tracker")
    panel=page.locator("#history-review")
    assert panel.get_attribute("open") is None
    assert not any("/api/history/review/" in url for url in requested)
    panel.locator("summary").click()
    panel.locator('[name="start"]').fill("2026-03-10")
    panel.locator('[name="end"]').fill("2026-03-11")
    panel.get_by_role("button",name="Review dates").click()
    page.locator("#history-review-result").get_by_text("Previous period").wait_for()
    assert panel.get_by_text("Wall Push-up",exact=False).count()>=1
    assert panel.get_by_text("Low-impact Squat and Reach",exact=False).count()>=1
    layout(page,"#history-review","history-review",screenshots)
    panel.locator("summary").click()
    assert page.locator("#history-review-result").is_hidden()

    card=page.locator('[data-review-session="qa-latest"]')
    card.get_by_role("button",name="View exercises +").click()
    compare=card.locator(".history-card-comparison")
    compare.wait_for()
    assert compare.get_attribute("open") is None
    compare.locator("summary").click()
    compare.locator("select").select_option("qa-earlier")
    with page.expect_response(lambda response: "/api/history/review/compare?" in response.url) as matched:
        compare.get_by_role("button",name="Compare",exact=True).click()
    payload = matched.value.json()
    assert matched.value.ok, payload
    assert payload["overlap"]["shared"] == 0, payload["overlap"]
    expected = "0 shared planned exercises \u00b7 1 added \u00b7 1 removed"
    try:
        compare.get_by_text(expected, exact=True).wait_for()
    except Exception:
        raise AssertionError((compare.inner_text(), failures)) from None
    assert compare.get_by_text("Recorded time",exact=False).count()
    layout(page,'[data-review-session="qa-latest"]',"workout-comparison",screenshots)
    assert not failures,failures
    print("Library, History and optional saved-workout comparison passed at four widths in both themes",flush=True)


def build(page,mode,continuation):
    navigate(page,"build")
    page.locator("#goal-trigger").click()
    page.locator('[data-goal="accessibility"]').click()
    page.locator('#level-options input[value="beginner"] + span').click()
    page.locator("#duration").select_option("15")
    page.locator("#equipment-options label").filter(has_text="Low Bar").click()
    page.locator("#structure-mode").select_option(mode)
    page.locator("#continue-mode").select_option(continuation)
    with patch("app.secrets.randbits",return_value=3):
        page.locator("#recommend-button").click()
        page.locator(".swap-action").first.wait_for()
    return page.evaluate("(mode) => previewSequences[mode].map(step => step.key)",mode)


def manual_resume(page,base):
    register(page,base,"manual_review_regression")
    page.goto(base,wait_until="domcontentloaded")
    keys=build(page,"stagger","manual")
    page.locator("#start-button").click()
    page.wait_for_function("currentWorkoutSessionId && workoutSteps.length")
    assert page.evaluate("workoutSteps.map(step => step.key)")==keys
    page.locator("#complete-step-button").click()
    page.wait_for_function("(key) => completedWorkoutSteps.has(key) && !workoutProgressSaving",arg=keys[0])
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("currentWorkoutSessionId && workoutSteps.length")
    assert page.evaluate("workoutSteps[currentWorkoutStepIndex].key")==keys[1]
    navigate(page,"build")
    page.locator("#save-and-clear-button").click()
    page.wait_for_function("!currentWorkoutSessionId && latestPausedId")
    navigate(page,"home")
    page.locator("#home-resume").click()
    page.wait_for_function("currentWorkoutSessionId && workoutSteps.length")
    assert page.evaluate("workoutSteps[currentWorkoutStepIndex].key")==keys[1]
    assert page.evaluate("workoutSteps.map(step => step.key)")==keys
    print("Manual set completion, active refresh and saved resume passed",flush=True)


def auto_journey(page,base,mode):
    register(page,base,"auto_review_"+mode)
    page.goto(base,wait_until="domcontentloaded")
    planned=build(page,mode,"auto")
    page.evaluate("""() => {
      const wall=Date.now(), start=performance.now();
      Date.now=()=>wall+(performance.now()-start)*28;
    }""")
    recorded=[]
    review_requests=[]
    def track(request):
        if request.url.endswith("/api/active-workout") and request.method=="PUT":
            recorded.append(request.post_data_json)
        if "/api/history/review/" in request.url or "/api/library/search" in request.url:
            review_requests.append(request.url)
    page.on("request",track)
    with page.expect_response(lambda r:r.url.endswith("/api/workouts") and r.request.method=="POST",timeout=60_000) as saved:
        page.locator("#start-button").click()
        page.wait_for_function("currentWorkoutSessionId && workoutSteps.length")
        assert page.evaluate("workoutSteps.map(step => step.key)")==planned
    assert saved.value.ok,saved.value.text()
    assert not review_requests,review_requests
    assert any((item.get("clock") or {}).get("phase")=="Rest" for item in recorded)
    assert any((item.get("clock") or {}).get("phase")=="Get Ready" for item in recorded)
    for item in recorded:
        count=len(item["completed_set_keys"])
        assert item["completed_set_keys"]==planned[:count]
    assert recorded[-1]["completed_set_keys"]==planned
    print(f"Auto {mode} completed and saved {len(planned)} sets in the previewed order",flush=True)


def main():
    from playwright.sync_api import sync_playwright

    screenshots=os.environ.get("LOCKIN_REVIEW_SCREENSHOTS")
    screenshots=Path(screenshots) if screenshots else None
    if screenshots:
        screenshots.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder,sync_playwright() as chromium:
        database=str(Path(folder)/"review-browser.sqlite")
        os.environ["LOCKIN_DATABASE"]=database
        from app import create_app

        app=create_app(dict(TESTING=True,DATABASE=database,SESSION_COOKIE_SECURE=False))
        server=make_server("127.0.0.1",0,app,threaded=True,request_handler=QuietRequests)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            with chromium.chromium.launch(executable_path=os.environ.get("LOCKIN_CHROMIUM"),
                    args=["--no-sandbox","--mute-audio"],timeout=15000) as browser:
                def page():
                    result=browser.new_page(viewport=dict(width=1366,height=850),reduced_motion="reduce",
                                            timezone_id="Asia/Taipei")
                    result.set_default_timeout(12000)
                    return result
                if not os.environ.get("LOCKIN_REVIEW_PROTECTED_ONLY"):
                    current=page()
                    review_journey(current,base,database,screenshots)
                    current.close()
                if not os.environ.get("LOCKIN_REVIEW_UI_ONLY"):
                    current=page()
                    manual_resume(current,base)
                    current.close()
                    for mode in ("stagger","block"):
                        current=page()
                        auto_journey(current,base,mode)
                        current.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)


if __name__=="__main__":
    main()
