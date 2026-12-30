import os,tempfile,threading,time,unittest
import app
class Fresh(unittest.TestCase):
 def setUp(self):
  # Sibling suites set DEVON_MOCK=1 at import; mock short-circuit
  # must not mask fresh-proof status here. Save/restore, never leak.
  self._old_mock=app.MOCK; app.MOCK=False
  self._old_home=app.HOME_FILE
  app.HOME_FILE=tempfile.mktemp(suffix=".json")
  app._connector_reset(); app._gateway=None
 def tearDown(self):
  app._connector_reset(); app._gateway=None; app.MOCK=self._old_mock
  for _p in (app.HOME_FILE, app.HOME_FILE+".bak"):
   if os.path.exists(_p): os.remove(_p)
  app.HOME_FILE=self._old_home
 def test_registry_fresh_proof(self):
  app._connector_call("github",lambda:"ok",retries=0)
  st=app.connector_registry_status()["github"]
  self.assertTrue(st["fresh"]); self.assertIsNotNone(st["last_ok_at"]); self.assertLess(st["age_s"],300)
  app._connectors["github"]["last_ok_at"]=time.time()-10000
  st=app.connector_registry_status()["github"]; self.assertFalse(st["fresh"]); self.assertGreater(st["age_s"],300)
  app._connectors["github"]["last_ok_at"]=time.time()+10000
  self.assertFalse(app.connector_registry_status()["github"]["fresh"])
 def test_status_not_cached_forever(self):
  app._gateway="https://example.invalid"
  self.assertEqual(app.connector_status(),"gateway-stale-unproven")
  app._connector_call("github",lambda:"ok",retries=0)
  self.assertEqual(app.connector_status(),"gateway-fresh")
  app._connectors["github"]["state"]="open"
  self.assertEqual(app.connector_status(),"circuit-open")
 def test_half_open_single_probe(self):
  app._connectors["github"].update(state="open",opened_at=time.time()-1000,failures=3)
  started=threading.Event(); release=threading.Event(); calls=[]
  def probe():
   calls.append(1); started.set(); release.wait(5); return "ok"
  t=threading.Thread(target=lambda:app._connector_call("github",probe,retries=0)); t.start()
  self.assertTrue(started.wait(5))
  with self.assertRaises(ValueError): app._connector_call("github",lambda:"stampede",retries=0)
  release.set(); t.join(5); self.assertEqual(len(calls),1)
 def test_toast_clears_stale_reply_click(self):
  # generic toast must not inherit replyPing tap-to-chat handler/cursor
  self.assertIn('el.onclick=null;el.style.cursor="";el.title="";el.style.pointerEvents="";el.classList.remove("clickable")',app.HTML)  # fix60: fix59 toast-clear pin
  self.assertIn('el.onclick=()=>{el.onclick=null;el.classList.remove("clickable");el.style.cursor="";el.title="";_goReplyChat(chatId)}',app.HTML)  # fix60: fix59 reply-ping routing pin
if __name__=="__main__": unittest.main()
