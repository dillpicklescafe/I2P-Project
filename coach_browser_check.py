"""Run headless Coach acceptance with a synthetic camera and a temporary account."""
import os
import sys
import time
import tempfile
import subprocess
from pathlib import Path
from threading import Thread
from flask import redirect, session
from werkzeug.serving import make_server
from app import create_app
from workout_storage import create_user

def run(browser):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        path=str(Path(temp)/"test.db")
        app=create_app({"DATABASE":path,"SECRET_KEY":"local-test","TESTING":True})
        uid=create_user("coach_test","test-only",path)
        @app.get("/test-entry")
        def entry():
            session["user_id"]=uid
            return redirect("/coach")
        if os.environ.get("COACH_TEST_CLIPS") == "1":
            import io
            import wave
            from flask import request, jsonify, Response

            # Silent, temporary playback fixture. No Coach production assets are created.
            @app.after_request
            def fixture_manifest(response):
                if request.path == "/static/coach/assets.json":
                    return jsonify(Nova={"ready":{"audio":"/fixture-lesson.wav","credit":"Temporary test"}},Alex={"lesson-4":{
                        "audio":"/fixture-lesson.wav", "video":"/fixture-missing-video.mp4",
                        "caption":"Browser playback fixture", "credit":"Temporary test"}})
                return response

            @app.get("/fixture-lesson.wav")
            def fixture_clip():
                data = io.BytesIO()
                with wave.open(data, "wb") as wav:
                    wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                    wav.writeframes(bytes(8000))
                return Response(data.getvalue(), mimetype="audio/wav")
        server=make_server("127.0.0.1",0,app,threaded=True)
        Thread(target=server.serve_forever,daemon=True).start()
        profile=Path(temp)/"browser"
        proc=subprocess.Popen([browser,"--headless","--disable-gpu","--disable-background-timer-throttling","--disable-renderer-backgrounding","--autoplay-policy=no-user-gesture-required","--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream","--no-first-run","--remote-debugging-port=0","--user-data-dir="+str(profile),f"http://127.0.0.1:{server.server_port}/test-entry"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            portfile=profile/"DevToolsActivePort"
            for _ in range(200):
                if portfile.is_file(): break
                time.sleep(.1)
            result=subprocess.run([str(Path(os.environ["LOCALAPPDATA"])/"Programs/Microsoft VS Code/Code.exe"),"test_coach_browser.cjs",portfile.read_text().splitlines()[0]],env={**os.environ,"ELECTRON_RUN_AS_NODE":"1"},timeout=210 if os.environ.get("COACH_CAMERA_ONLY") else 120,capture_output=True,text=True)
            print(result.stdout, result.stderr,flush=True)
            result.check_returncode()
        finally:
            proc.terminate();proc.wait(timeout=15);server.shutdown()

if __name__=="__main__":
    run(sys.argv[1] if len(sys.argv)>1 else r"C:\Program Files\Google\Chrome\Application\chrome.exe")
