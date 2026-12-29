import http.client, json, os, sys, tempfile, threading, unittest
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
import app

class Seams(unittest.TestCase):
    def test_research_colon_status_not_briefing(self):
        orig = app.research_job
        app.research_job = lambda me,msg,o: ("Research done [S1].","devon.door.research+test",None)
        try:
            out = app.chat("Research: current status of The Killers touring")
        finally: app.research_job = orig
        self.assertIn("research", out["tool"]); self.assertNotEqual(out["tool"],"briefing")
    def test_greet_calc_suggestions(self):
        for msg in ("hi","calc 12*8"):
            out=app.chat(msg)
            self.assertGreaterEqual(len(out["suggestions"]),2,msg)
            for s in out["suggestions"]: self.assertNotIn("{",s)
    def test_suggestions_never_json_fragment(self):
        reply=("Done.\nWhat would you like next?\n"
               "- {\"title\": \"Wrap up\", \"due\": \"today\"}\n"
               "- Brief me\n- News\n")
        disp,opts=app.extract_suggestions(reply)
        for s in opts:
            self.assertNotIn("{",s); self.assertNotIn('"title"',s)
        self.assertIn("Brief me",opts)
    def test_job_next_actions_sanitized(self):
        orig=app.messy_job
        job={"plan_json":{"next_actions":[
            {"title":'{"deliverable": "raw fragment", "steps": []}'},
            {"title":"Brief me"},{"title":"News"}]}}
        app.messy_job=lambda me,msg,o: ("Job done.","devon.door.day+test",job)
        try: out=app.chat("handle this messy job for me please today")
        finally: app.messy_job=orig
        for s in out["suggestions"]:
            self.assertNotIn("{",s); self.assertNotIn("deliverable",s)
        self.assertIn("Brief me",out["suggestions"])
    def test_session_cookie_reuse_and_body_fallback(self):
        srv=ThreadingHTTPServer(("127.0.0.1",0),app.H)
        t=threading.Thread(target=srv.serve_forever,daemon=True); t.start()
        port=srv.server_address[1]
        def get(path,cookie=None):
            c=http.client.HTTPConnection("127.0.0.1",port,timeout=30)
            h={"Cookie":cookie} if cookie else {}
            c.request("GET",path,headers=h)
            r=c.getresponse(); data=json.loads(r.read()); hd=dict(r.getheaders()); c.close()
            return data,hd
        try:
            d1,h1=get("/api/state")
            sc=h1.get("set-cookie") or h1.get("Set-Cookie") or ""
            self.assertIn("devon_session=",sc)
            for flag in ("HttpOnly","Secure","SameSite=Lax"): self.assertIn(flag,sc)
            cookie=sc.split(";")[0]
            d2,h2=get("/api/state",cookie)
            self.assertEqual(d1["scope_id"],d2["scope_id"])
            # explicit session wins over a bogus cookie (fallback, not lock-in)
            d3,h3=get("/api/state?session="+d1["session"],"devon_session=bogus")
            self.assertEqual(d1["scope_id"],d3["scope_id"])
        finally: srv.shutdown()
    def test_health_marker(self):
        src=open(app.__file__).read()
        self.assertIn('"live_seams": "cookie-session+research-colon+clean-suggestions-v1"',src)
if __name__=="__main__": unittest.main()
