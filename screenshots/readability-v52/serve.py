import tempfile,subprocess,sys,time,logging
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from app import create_app
from workout_storage import create_user
from flask import session,redirect
from werkzeug.serving import make_server
from threading import Thread
logging.getLogger("werkzeug").setLevel(logging.ERROR)
here=Path(__file__).parent
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
 db=str(Path(tmp)/'test.db')
 app=create_app(dict(DATABASE=db,TESTING=True,TEMPLATES_AUTO_RELOAD=True))
 uid=create_user("reader","fixture",db)
 @app.after_request
 def instrument(r):
  from flask import request
  if request.path == '/static/coach/app.mjs':
   r.direct_passthrough=False
   r.set_data(r.get_data()+b"\nwindow.probe={setPhase,observe,render,get run(){return run},get phase(){return phase},freeze(){clearInterval(demoTimer)},finish,completeCurrentSet};")
  return r
 @app.get("/fixture")
 def entry():
  session['user_id']=uid
  return redirect("/")
 server=make_server('127.0.0.1',0,app,threaded=True)
 Thread(target=server.serve_forever,daemon=True).start()
 profile=Path(tmp)/'profile'
 proc=subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless','--disable-gpu','--no-first-run','--remote-debugging-port=0','--user-data-dir='+str(profile),f'http://127.0.0.1:{server.server_port}/fixture'],stderr=subprocess.DEVNULL)
 try:
  portfile=profile/'DevToolsActivePort'
  for i in range(100):
   if portfile.exists():break
   time.sleep(.1)
  (here/'port').write_text(portfile.read_text().splitlines()[0])
  print('Ready',flush=True)
  for i in range(2400):
   if (here/'finished').exists() or proc.poll()!=None:break
   time.sleep(1)
 finally:
  proc.terminate()
  server.shutdown()
