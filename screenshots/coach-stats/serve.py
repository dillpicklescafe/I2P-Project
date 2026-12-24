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
 from datetime import datetime,timezone,timedelta
 import sqlite3,uuid
 client=app.test_client()
 with client.session_transaction() as cookie: cookie["user_id"]=uid
 @app.get("/seed")
 def seed():
  for mode in ["Learn","Exercise"]:
   for i,days in enumerate([0,0,5,16,45,150,500]):
    data=dict(sequence=[11,4,17],items=[dict(count=n,adjust=a,sets=1 if i%2 else 2,ms=90000,observed=35000,losses=0) for n,a in [(8,1),(6,-1),(0,0)]],mode=mode,notes=f"Row {i} <test>",persona="Alex",index=2,autoProgression=True,targets=dict(sets=2,repetitions=50,holdSeconds=60,restSeconds=15))
    kind="draft" if i==4 else "session"
    if i<4: data["completed"]=i%2==0
    key=str(uuid.uuid4())
    result=client.post("/api/coach",headers={"X-LockIn-Coach":token},json=dict(kind=kind,id=key,op="put",revision=0,data=data))
    assert result.status_code==200,result.data
    with sqlite3.connect(db) as conn:
     conn.execute("update coach_records set updated=? where id=?",((datetime.now(timezone.utc)-timedelta(days=days,seconds=i)).strftime("%Y-%m-%d %H:%M:%S"),key))
  return "ok"
 @app.get("/fixture")
 def entry():
  session['user_id']=uid
  return redirect("/")
 token=client.get("/api/coach/context").json["token"]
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
