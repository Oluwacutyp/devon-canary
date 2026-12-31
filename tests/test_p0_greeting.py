import os,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class P0(unittest.TestCase):
 def test_greet_regex_pure_only(self):
  for ok in ("hi","hello devon","good morning","good evening!","hey there, how are you?","morning"):
   self.assertTrue(app._GREET_RE.fullmatch(ok),ok)
  for no in ("hi, plan my day","hello, research cats","good morning brief me","hi there friend tell me news"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
 def test_browser_tz_not_utc_taught_wins_invalid_refused(self):
  me={"identity":{},"tasks":[],"facts":[]}
  loc,tz=app._local_now(me,"Africa/Lagos"); self.assertEqual(tz,"Africa/Lagos")
  me["identity"]["timezone"]="America/Phoenix"
  self.assertEqual(app._local_now(me,"Africa/Lagos")[1],"America/Phoenix")
  self.assertIn("UTC",app._local_now({"identity":{}},"../../etc/passwd")[1])
  self.assertNotIn("Africa/Lagos",app._greeting_reply({"identity":{},"tasks":[],"facts":[]},"Africa/Lagos"))
  self.assertNotIn("0 fact",app._greeting_reply({"identity":{},"tasks":[],"facts":[]},"Africa/Lagos"))
 def test_chat_greeting_fast_no_pollution_no_thinking(self):
  t0=time.time(); out=app.chat("good morning",tz="Africa/Lagos"); dt=time.time()-t0
  self.assertEqual(out["tool"],"greet"); self.assertTrue(out["thinking"].strip())
  self.assertNotIn("Africa/Lagos",out["reply"]); self.assertLess(dt,20)
  st=out["state"]; self.assertEqual(st["counts"]["artifacts"],0)
  self.assertEqual(st["counts"]["tasks"],0)
 def test_job_tasks_capped(self):
  me={"tasks":[{"text":f"job task {i}","done":False,"source":"job:x"} for i in range(6)]}
  plan={"next_actions":[{"title":f"new thing {i}"} for i in range(5)]}
  self.assertEqual(app._add_job_tasks(me,plan,"r1"),0)
  me2={"tasks":[]}; self.assertEqual(app._add_job_tasks(me2,plan,"r2"),2)
  me3={"tasks":[]}
  self.assertEqual(app._add_job_tasks(me3,{"next_actions":[{"title":"Follow up"},{"title":"x"*200}]},"r3"),0)
 def test_state_caps_offset_counts(self):
  me=app._blank(); me["tasks"]=[{"text":str(i),"done":False} for i in range(80)]
  me["activity"]=[{"t":"2026-12-29 00:00 UTC","kind":"x","text":"y"}]*300
  st=app._state_of(me,"guest:t",False)
  self.assertEqual(len(st["tasks"]),30); self.assertEqual(st["tasks_offset"],50)
  self.assertEqual(st["counts"]["tasks"],80); self.assertEqual(st["counts"]["facts"],0)
  self.assertLessEqual(len(st["activity"]),30)
 def test_compact_thinking_placeholder(self):
  self.assertNotIn("Real steps appear here when the job finishes",app.HTML+app.SW_JS)
  self.assertIn("compact wait row",app.HTML)
  self.assertIn("timezone:(Intl.DateTimeFormat()",app.HTML)
if __name__=="__main__": unittest.main()
class Breaker(unittest.TestCase):
 def test_compound_not_hijacked(self):
  for no in ("hi, tell me a joke","hello, what is 2+2"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
  for ok in ("good morning, devon","good morning, how’s it going?"):
   self.assertTrue(app._GREET_RE.fullmatch(ok),ok)
 def test_brief_anchor_and_no_judge_beat(self):
  out=app.chat("brief me",tz="Africa/Lagos")
  self.assertEqual(out["tool"],"briefing"); self.assertIn("Africa/Lagos",out["reply"])  # fix7 brief tz line
 def test_time_tz(self):
  out=app.chat("what time is it",tz="Africa/Lagos")
  self.assertIn("Africa/Lagos",out["reply"])
class Greeting2(unittest.TestCase):
 def test_howareyou_briefplease_greetbrief(self):
  for s,tool in (("how are you","greet"),("how's it going","greet"),
                 ("brief me please","briefing"),("please brief me","briefing"),
                 ("hi, brief me","briefing"),("good morning, brief me please","briefing")):
   out=app.chat(s,tz="Africa/Lagos"); self.assertEqual(out["tool"],tool,s)
   self.assertTrue(out["thinking"].strip(),s)  # thinking_truth supersedes
  for no in ("write a brief about cats","briefly explain gravity","hi, tell me a joke"):
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
 def test_time_place_beats_browser_no_thinking(self):
  out=app.chat("what time is it in Lagos",tz="America/Phoenix")
  self.assertEqual(out["tool"],"time"); self.assertIn("Africa/Lagos",out["reply"])
  self.assertTrue(out["thinking"].strip())
  out=app.chat("time in new york",tz="Africa/Lagos")
  self.assertIn("America/New_York",out["reply"])
  out=app.chat("what time is it",tz="Africa/Lagos")
  self.assertIn("Africa/Lagos",out["reply"]); self.assertTrue(out["thinking"].strip())
 def test_tasks_pagination(self):
  me=app._blank(); me["tasks"]=[{"text":str(i),"done":False} for i in range(80)]
  st=app._state_of(me,"guest:t",False,tasks_before=50)
  self.assertEqual((st["tasks_offset"],st["tasks_before"],len(st["tasks"])),(20,50,30))
  self.assertEqual(st["tasks"][0]["text"],"20")
  st=app._state_of(me,"guest:t",False,tasks_before="junk")
  self.assertEqual(st["tasks_offset"],50)
  st=app._state_of(me,"guest:t",False,tasks_before=9999)
  self.assertEqual(st["tasks_offset"],50)
  self.assertIn("oldertasks",app.HTML); self.assertIn("tasks_before",app.HTML)
class Breaker2(unittest.TestCase):
 def test_time_route_no_hijack(self):
  for no in ("time travel tips","date night ideas","timer 5 minutes",
             "what is the time complexity of quicksort",
             "what time does the store close","time to cook eggs"):
   self.assertNotEqual(app.chat(no,tz="America/Phoenix")["tool"],"time",no)
 def test_time_place_iana_utc_unknown(self):
  for s,want in (("what time is it in America/New_York","America/New_York"),
                 ("time in asia/hong_kong","Asia/Hong_Kong"),
                 ("time in UTC","UTC"),("time in lagos please","Africa/Lagos"),
                 ("time in denver","America/Denver")):
   out=app.chat(s,tz="America/Phoenix"); self.assertIn(want,out["reply"],s)
  out=app.chat("time in paris texas",tz="America/Phoenix")
  self.assertIn("America/Chicago",out["reply"])
  out=app.chat("what time is it in my timezone",tz="Africa/Lagos")
  self.assertIn("Africa/Lagos",out["reply"])
 def test_gaps(self):
  for s,tool in (("how are you feeling today","greet"),("how are you today","greet"),
                 ("hi how are you today","greet"),("hey there brief me","briefing"),
                 ("my status","briefing")):
   self.assertEqual(app.chat(s,tz="Africa/Lagos")["tool"],tool,s)
class Greeting3(unittest.TestCase):
 def test_whatsup_briefnow_no_pollution(self):
  for s,tool in (("what's up","greet"),("sup","greet"),("greetings","greet"),
                 ("hello there devon","greet"),("how's your day","greet"),
                 ("brief me now","briefing"),("daily brief","briefing"),
                 ("today's brief","briefing"),("give me my morning brief","briefing"),
                 ("show my brief","briefing"),("what's my day","briefing"),
                 ("status update","briefing"),("update me","briefing"),
                 ("brief me devon","briefing")):
   out=app.chat(s,tz="Africa/Lagos"); self.assertEqual(out["tool"],tool,s)
   self.assertTrue(out["thinking"].strip(),s)  # thinking_truth supersedes
  for no in ("update me on cats","status update on the project",
             "daily brief about cats","what's up with the server",
             "supper ideas","greetings card designs"):
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
  me={"identity":{},"tasks":[],"facts":[],"wallet":{"balance":1},
      "reminders":[],"artifacts":[],"judge_events":[]}
  app._brief_reply(me,"Africa/Lagos")
  self.assertEqual(me["artifacts"],[]); self.assertEqual(me["judge_events"],[])
 def test_time_place2_lower_tz(self):
  self.assertEqual(app._valid_tz("africa/lagos"),"Africa/Lagos")
  self.assertEqual(app._local_now({"identity":{}},"africa/lagos")[1],"Africa/Lagos")
  for s,want in (("what time is it in Lagos Nigeria","Africa/Lagos"),
                 ("time in London UK","Europe/London"),
                 ("time in WAT","Africa/Lagos"),
                 ("time in New York City","America/New_York"),
                 ("time in San Francisco","ambiguous"),
                 ("current time in Lagos","Africa/Lagos"),
                 ("tell me the time in Lagos","Africa/Lagos"),
                 ("what's today's date in Tokyo","Asia/Tokyo"),
                 ("date in Tokyo","Asia/Tokyo")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
   self.assertTrue(out["thinking"].strip(),s)  # thinking_truth supersedes
  for no in ("time travel tips","date night ideas","current time complexity",
             "tell me the time complexity of quicksort","update me on cats"):
   self.assertNotEqual(app.chat(no,tz="America/Phoenix")["tool"],"time",no)
 def test_pagination_guards_reminders_page(self):
  me=app._blank(); me["tasks"]=[{"text":str(i),"done":False} for i in range(80)]
  me["reminders"]=[{"text":str(i)} for i in range(20)]
  for tb in (-5,0,"50.5",True,"junk"):
   st=app._state_of(me,"guest:t",False,tasks_before=tb)
   self.assertEqual(st["tasks_offset"],50,tb); self.assertEqual(len(st["tasks"]),30,tb)
  st=app._state_of(me,"guest:t",False,reminders_before=15)
  self.assertEqual((st["reminders_offset"],st["reminders_before"],len(st["reminders"])),(10,15,5))
  self.assertEqual(st["reminders"][0]["text"],"10")
  self.assertEqual(st["counts"]["reminders"],20)
  self.assertIn("olderrems",app.HTML); self.assertIn("reminders_before",app.HTML)
class Breaker3(unittest.TestCase):
 def test_breaker_gaps(self):
  for s,tool in (("tell me the time in Lagos","time"),("show me the time","time"),
                 ("what time is it now","time"),("time in lagos now","time"),
                 ("what’s my day","briefing"),("today’s brief","briefing"),
                 ("what's up devon","greet"),("hi team","greet"),
                 ("brief me right now","briefing"),("daily briefing","briefing"),
                 ("devon brief me","briefing")):
   self.assertEqual(app.chat(s,tz="America/Phoenix")["tool"],tool,s)
  for s,want in (("time in GMT+1","GMT+1"),("time in paris france","Europe/Paris"),
                 ("time in cape town","Africa/Johannesburg"),
                 ("time in new-york","America/New_York")):
   out=app.chat(s,tz="America/Phoenix"); self.assertIn(want,out["reply"],s)
  for no in ("give me time","please time","date in the diary",
             "what is the date in the email"):
   self.assertNotEqual(app.chat(no,tz="America/Phoenix")["tool"],"time",no)
  me={"identity":{},"tasks":[{"done":False}],"facts":[],
      "wallet":{"balance":"lots"},"reminders":[],"artifacts":[],"judge_events":[]}
  self.assertIn("Your brief",app._brief_reply(me,"Africa/Lagos"))
class Greeting4(unittest.TestCase):
 def test_greet_brief_variants(self):
  for s,tool in (("good day","greet"),("g'day","greet"),("what's good","greet"),
                 ("how goes it","greet"),("hello hello","greet"),("hi again devon","greet"),
                 ("what's up everyone","greet"),("how are you, devon","greet"),
                 ("brief me please now","briefing"),("brief me devon please","briefing"),
                 ("can you brief me","briefing"),("my morning brief","briefing"),
                 ("give me an update","briefing"),("daily update","briefing"),
                 ("what's new","briefing"),("good morning everyone, brief me","briefing"),
                 ("brief  me","briefing")):
   out=app.chat(s,tz="Africa/Lagos"); self.assertEqual(out["tool"],tool,s)
   self.assertTrue(out["thinking"].strip(),s)  # thinking_truth supersedes
  for no in ("good night","give me an update on cats","daily update about cats",
             "what's new in tech","good day to buy a car"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
 def test_time_comma_offset_country(self):
  for s,want in (("time in lagos, nigeria","Africa/Lagos"),
                 ("time in paris, france","Europe/Paris"),
                 ("time in utc+05:30","UTC+05:30"),("time in gmt-3:30","GMT-3:30"),
                 ("time in ibadan","Africa/Lagos"),("time in nigeria","Africa/Lagos"),
                 ("time in seoul","Asia/Seoul"),("time in eastern time","America/New_York"),
                 ("what is the current time in lagos","Africa/Lagos"),
                 ("devon, what time is it in lagos","Africa/Lagos"),
                 ("what date is it","Africa/Lagos"),("today's date","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("lagos"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("WAT"),"Africa/Lagos")
 def test_crash_shapes_wallet(self):
  for me in ({"identity":"x","tasks":[],"facts":[],"wallet":"lots","reminders":"abc"},
             {"identity":{"name":123},"tasks":[{"text":123,"done":False}],"facts":[],
              "wallet":{"balance":"2,500"},"reminders":[]},
             {"identity":{"name":["A"]},"tasks":[],"facts":[],
              "wallet":{"balance":2500.0},"reminders":[]}):
   self.assertIn("Your brief",app._brief_reply(me,"Africa/Lagos"))
  self.assertIn("2,500 coins",app._brief_reply(
   {"identity":{},"tasks":[],"facts":[],"wallet":{"balance":"2,500"},"reminders":[]},"Africa/Lagos"))
 def test_notes_page_livepoll_cursor(self):
  me=app._blank(); me["notes"]=[{"text":str(i)} for i in range(50)]
  st=app._state_of(me,"guest:t",False,notes_before=30)
  self.assertEqual((st["notes_offset"],st["notes_before"],len(st["notes"])),(10,30,20))
  self.assertIn("oldernotes",app.HTML)
  poll=app.HTML.split("async function livePoll")[1].split("setInterval")[0]
  self.assertIn("tasks_before",poll); self.assertIn("notes_before",poll)
class Greeting5(unittest.TestCase):
 def test_greet_brief_variants(self):
  for s,tool in (("hey devon what's up","greet"),("afternoon","greet"),
                 ("evening all","greet"),("what's happening","greet"),
                 ("how's everything","greet"),("nice to see you","greet"),
                 ("long time no see","greet"),("can you give me a brief","briefing"),
                 ("what's on today","briefing"),("what's on my plate","briefing"),
                 ("any updates","briefing"),("catch me up","briefing"),
                 ("summary of my day","briefing")):
   out=app.chat(s,tz="Africa/Lagos"); self.assertEqual(out["tool"],tool,s)
   self.assertTrue(out["thinking"].strip(),s)  # thinking_truth supersedes
  for no in ("any updates on cats","catch me up on the news","summary of my day at work",
             "what's happening in tech","nice to see you at the party"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
 def test_time_offset_qualifier_taught(self):
  for s,want in (("time in +01:00","UTC+01:00"),("time in new york, usa","America/New_York"),
                 ("time in london, england","Europe/London"),
                 ("time in sydney australia","Australia/Sydney"),
                 ("time in west africa","Africa/Lagos"),("time in adt","ADT (UTC-03:00)"),
                 ("whats the time","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in ist",):
   out=app.chat(s,tz="America/Phoenix"); self.assertTrue("ambiguous" in out["reply"] or "don't recognise" in out["reply"],s)
  self.assertEqual(app._valid_tz("utc+05:30"),"UTC+05:30")
  self.assertEqual(app._valid_tz("New York"),"America/New_York")
  self.assertEqual(app._valid_tz("Lagos, Nigeria"),"Africa/Lagos")
  self.assertEqual(app._local_now({"identity":{"timezone":"utc+05:30"}})[1],"UTC+05:30")
  self.assertEqual(app._valid_tz("../../etc/passwd"),"")
 def test_pageseq(self):
  self.assertIn("_pageSeq",app.HTML)
  poll=app.HTML.split("async function livePoll")[1].split("setInterval")[0]
  self.assertIn("seq0!==_pageSeq",poll)
class Breaker5(unittest.TestCase):
 def test_breaker_silent_time(self):
  for s,want in (("time at lagos","Africa/Lagos"),("what time is it at tokyo","Asia/Tokyo"),
                 ("time in -05:00","UTC-05:00"),("time in sao paulo","America/Sao_Paulo")):
   out=app.chat(s,tz="America/Phoenix"); self.assertIn(want,out["reply"],s)
  for s in ("time in lagos ghana","time in paris germany","time in factory"):
   out=app.chat(s,tz="America/Phoenix"); self.assertIn("don't recognise",out["reply"],s)
  self.assertEqual(app._valid_tz("UTC-0130"),"UTC-01:30")
  self.assertEqual(app._valid_tz("UTC+01:00"),"UTC+01:00")
  for s,tool in (("how do you do","greet"),("sitrep","briefing"),
                 ("brief me on today","briefing"),("evening brief","briefing")):
   self.assertEqual(app.chat(s,tz="Africa/Lagos")["tool"],tool,s)
  self.assertIn("Your brief",app._brief_reply(None,"Africa/Lagos"))
  self.assertNotIn("\n• Wallet 💰",app._brief_reply(
   {"identity":{"name":"A\n• Wallet 💰 9"},"tasks":[],"facts":[],"wallet":{},"reminders":[]},"Africa/Lagos"))

class Greeting6(unittest.TestCase):
 def test_abbrev_truth_qualifier(self):
  for s,want in (("time in pst","PST (UTC-08:00)"),("time in pdt","PDT (UTC-07:00)"),
                 ("time in aest","AEST (UTC+10:00)"),("time in aedt","AEDT (UTC+11:00)"),
                 ("time in cambridge, england","Europe/London"),
                 ("time in portland, oregon","America/Los_Angeles"),
                 ("time in paris, texas","America/Chicago"),
                 ("time in lagos, nigeria right now","Africa/Lagos"),
                 ("time in lagos please now","Africa/Lagos"),
                 ("time in indian standard time","Asia/Kolkata"),
                 ("time in british summer time","BST (UTC+01:00)")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in cst","time in ist","time in lagos, ghana right now",
            "time in paris, germany please","time in lagos, atlantis"):
   out=app.chat(s,tz="America/Phoenix")
   self.assertTrue("ambiguous" in out["reply"] or "don't recognise" in out["reply"],s)
  self.assertEqual(app._valid_tz("PST"),"UTC-08:00")
  self.assertEqual(app._valid_tz("CST"),"")
  self.assertEqual(app._valid_tz("lagos, ghana"),"")
  self.assertEqual(app._valid_tz("cambridge, england"),"Europe/London")
  self.assertEqual(app._valid_tz("british summer time"),"UTC+01:00")
 def test_variants_no_hijack(self):
  for s,tool in (("hey devon, good morning","greet"),("how you doing","greet"),
                 ("good night devon","greet"),("what's my day look like","briefing"),
                 ("anything new","briefing"),("what did i miss","briefing"),
                 ("give me the rundown","briefing"),("day and date","time"),
                 ("time where i am","time")):
   self.assertEqual(app.chat(s,tz="Africa/Lagos")["tool"],tool,s)
  for no in ("anything new in tech","what did i miss in the meeting",
             "rundown of the cats","how you doing on the report"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
class Breaker6(unittest.TestCase):
 def test_breaker6(self):
  self.assertEqual(app._local_now({"identity":{"timezone":"UTC-00:30"}})[0].utcoffset().total_seconds(),-1800)
  for s in ("time in lagos, nigeria, ghana","time in 05:30","time in utc-14:00"):
   self.assertIn("don't recognise",app.chat(s,tz="America/Phoenix")["reply"],s)
  for s,want in (("time in central africa","Africa/Harare"),("time in wet","WET (UTC+00:00)"),
                 ("time in eastern standard time","UTC-05:00"),("time in paris texas","America/Chicago")):
   self.assertIn(want,app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("lagos, nigeria"+" "*50+", ghana"),"")
  self.assertEqual(app._valid_tz("São Paulo"),"America/Sao_Paulo")
  self.assertTrue(app._GREET_RE.fullmatch("evening"))
  self.assertFalse(app._GREET_RE.fullmatch("good night"))

class Greeting7(unittest.TestCase):
 def test_ambig_multizone_named(self):
  for s,want in (("time in pst","PST (UTC-08:00) Pacific"),
                 ("time in bangladesh standard time","UTC+06:00"),
                 ("time in philippine standard time","UTC+08:00"),
                 ("time in pacific daylight time","UTC-07:00"),
                 ("time in chst","CHST (UTC+10:00)"),("time in npt","NPT (UTC+05:45)"),
                 ("time in wib","WIB (UTC+07:00)"),("time in pst time","PST (UTC-08:00)"),
                 ("time in manchester uk","Europe/London"),
                 ("time in manchester new hampshire","America/New_York"),
                 ("time in birmingham alabama","America/Chicago"),
                 ("time in lagos portugal","Europe/Lisbon"),
                 ("time in washington state","America/Los_Angeles"),
                 ("time in kansas city","America/Chicago"),
                 ("time in st louis","America/Chicago"),
                 ("time in abu dhabi","Asia/Dubai"),("time in pakistan","Asia/Karachi"),
                 ("time in nepal","Asia/Kathmandu"),("time for lagos","Africa/Lagos"),
                 ("time in [lagos]","Africa/Lagos"),("time in lagos devon","Africa/Lagos")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in cambridge","time in portland","time in washington",
            "time in georgia","time in australia","time in canada","time in usa",
            "time in sst"):
   out=app.chat(s,tz="America/Phoenix")
   self.assertTrue("ambiguous" in out["reply"] or "don't recognise" in out["reply"],s)
  self.assertEqual(app._valid_tz("bangladesh standard time"),"UTC+06:00")
  self.assertEqual(app._valid_tz("CHST"),"UTC+10:00")
  self.assertEqual(app._valid_tz("australia"),"")
  self.assertEqual(app._valid_tz("cambridge"),"")
  self.assertEqual(app._valid_tz("manchester uk"),"Europe/London")
 def test_variants_no_hijack7(self):
  for s,tool in (("top of the morning","greet"),("salutations","greet"),
                 ("welcome back devon","greet"),("devon hello","greet"),
                 ("nice to meet you","greet"),("update","briefing"),
                 ("my schedule today","briefing"),("the time","time"),
                 ("time check","time"),("do you have the time","time")):
   self.assertEqual(app.chat(s,tz="Africa/Lagos")["tool"],tool,s)
  for no in ("update the report","my schedule for tomorrow","time check on the build",
             "welcome back to the office","devon hello world program"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
   self.assertFalse(app._TIME_RE.fullmatch(no),no)

class Breaker7(unittest.TestCase):
 def test_breaker7(self):
  for s in ("time in kiribati","time in micronesia","time in mongolia",
            "time in papua new guinea","time in alaska","time in spain",
            "time in new zealand","time in samoa","time in texas"):
   self.assertIn("ambiguous",app.chat(s,tz="America/Phoenix")["reply"],s)
  for s,want in (("time in eastern","America/New_York"),
                 ("time in washington d.c.","America/New_York"),
                 ("time in st. john's","America/St_Johns"),
                 ("time in lagos city","Africa/Lagos")):
   self.assertIn(want,app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("pst time"),"UTC-08:00")
  self.assertEqual(app._valid_tz("lagos city"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("kiribati"),"Pacific/Tarawa")
  self.assertEqual(app._valid_tz(10**5000),"")
  self.assertEqual(app._valid_tz(None),"")
  out=app._brief_reply({"reminders":[{"text":"\ud800bad"}]},"UTC")
  out.encode("utf-8")
  app._time_reply({},"UTC","time in \ud800").encode("utf-8")

class Greeting8(unittest.TestCase):
 def test_multiplace_qualtruth(self):
  for s,want in (("time in lagos and tokyo","Africa/Lagos"),
                 ("time in lagos, tokyo and paris","Asia/Tokyo"),
                 ("time in lagos/tokyo","Asia/Tokyo"),
                 ("time in trinidad and tobago","America/Port_of_Spain"),
                 ("time in ottawa","America/Toronto"),
                 ("time in united kingdom","Europe/London"),
                 ("time in poland","Europe/Warsaw"),
                 ("time in ivory coast","Africa/Abidjan"),
                 ("time in springfield illinois","America/Chicago"),
                 ("time in salem oregon","America/Los_Angeles"),
                 ("time in sydney canada","America/Halifax"),
                 ("time in lagos nigeria africa","Africa/Lagos"),
                 ("time in lagos africa","Africa/Lagos"),
                 ("time in cst time","ambiguous"),
                 ("time in congo","Africa/Brazzaville"),
                 ("time in south africa time","UTC+02:00")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in springfield","time in salem","time in richmond",
            "time in columbus","time in chile","time in france",
            "time in portugal","time in hdt"):  # congo dominant Brazzaville breaker18
   self.assertIn("ambiguous",app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("springfield"),"")
  self.assertEqual(app._valid_tz("trinidad and tobago"),"America/Port_of_Spain")
  self.assertEqual(app._valid_tz("lagos and tokyo"),"")
 def test_variants8(self):
  for s,tool in (("aloha","greet"),("namaste devon","greet"),
                 ("what's going on","greet"),("hello everybody","greet"),
                 ("whats new","briefing"),("my agenda","briefing"),
                 ("my tasks","briefing"),("what time","time"),
                 ("time pls","time"),("what time is it now in london","time")):
   self.assertEqual(app.chat(s,tz="Africa/Lagos")["tool"],tool,s)
  for no in ("what's new in tech","catch me up on the news","how's work",
             "agenda for the meeting","time for jobs","my schedule tomorrow"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)
   self.assertFalse(app._BRIEF_RE.fullmatch(no),no)
   self.assertFalse(app._TIME_RE.fullmatch(no),no)

class Breaker8(unittest.TestCase):
 def test_breaker8(self):
  for s in ("time in london usa","time in berlin usa","time in sydney europe",
            "time in tokyo europe","time in lagos asia","time in paris africa"):
   self.assertIn("don't recognise",app.chat(s,tz="America/Phoenix")["reply"],s)
  for s,want in (("time in london canada","America/Toronto"),
                 ("time in victoria canada","America/Vancouver"),
                 ("time in st john's","America/St_Johns"),
                 ("time in washington, d.c.","America/New_York"),
                 ("time in new_york","America/New_York"),
                 ("time in cambridge,england","Europe/London")):
   self.assertIn(want,app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("london usa"),"")
  self.assertEqual(app._valid_tz("sydney europe"),"")
  self.assertEqual(app._valid_tz("sydney canada"),"America/Halifax")

class Greeting9(unittest.TestCase):
 def test_multiplace9(self):
  for s,want in (("time in lagos, springfield and tokyo","Asia/Tokyo"),
                 ("time in lagos/springfield","ambiguous"),
                 ("time in trinidad and tobago and lagos","America/Port_of_Spain"),
                 ("time in lagos and trinidad and tobago","Africa/Lagos"),
                 ("time in lagos, tokyo, paris, berlin and sydney","Australia/Sydney"),
                 ("time in lagos; tokyo","Asia/Tokyo"),
                 ("time in lagos + tokyo","Asia/Tokyo"),
                 ("time in lagos | tokyo","Asia/Tokyo"),
                 ("time in lagos, tokyo","Asia/Tokyo"),
                 ("time in lagos and utc+2","UTC+2"),
                 ("time in pacific/auckland","Pacific/Auckland"),
                 ("time in benin city","Africa/Lagos"),
                 ("time in benin","Africa/Porto-Novo"),
                 ("time in glasgow","Europe/London"),
                 ("time in galway","Europe/Dublin"),
                 ("time in hobart","ambiguous"),
                 ("time in wellington","ambiguous"),
                 ("time in argentina","America/Argentina/Buenos_Aires"),
                 ("time in kazakhstan","Asia/Almaty"),
                 ("time in jos","Africa/Lagos"),
                 ("time in maiduguri","Africa/Lagos"),
                 ("time in newcastle england","Europe/London"),
                 ("time in newcastle australia","Australia/Sydney"),
                 ("time in kingston jamaica","America/Jamaica"),
                 ("time in alexandria egypt","Africa/Cairo"),
                 ("time in alexandria","ambiguous"),
                 ("time in oxford england","Europe/London"),
                 ("time in las palmas spain","Atlantic/Canary"),
                 ("time in ulaanbaatar mongolia","Asia/Ulaanbaatar"),
                 ("time in almaty kazakhstan","Asia/Almaty"),
                 ("time in act","ambiguous"),
                 ("time in cat time","Africa/Harare"),
                 ("time in utc+05:30","UTC+05:30")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in newcastle","time in york",
            "time in hamilton","time in kingston",
            "time in oxford"):  # durham/plymouth dominant-UK breaker17; alexandria dominant Cairo breaker18
   self.assertIn("ambiguous",app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("newcastle"),"")
  self.assertEqual(app._valid_tz("newcastle england"),"Europe/London")
  self.assertEqual(app._valid_tz("act"),"")
  self.assertEqual(app._valid_tz("benin city"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("pacific/auckland"),"Pacific/Auckland")
 def test_variants9(self):
  for s in ("heyy","hiii devon","hey hey hey","how far","wetin dey",
            "e kaabo","welcome devon","been a minute","good morning 🌞"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)
  for no in ("how far is lagos","welcome to lagos","heyy tell me news"):
   self.assertFalse(app._GREET_RE.fullmatch(no),no)

class Breaker9(unittest.TestCase):
 def test_breaker9(self):
  for s in ("time in lagos nigeria asia","time in lagos, ghana",
            "time in paris, germany","time in cambridge, massachusetts europe"):
   self.assertIn("don't recognise",app.chat(s,tz="America/Phoenix")["reply"],s)
  for s,want in (("time in cambridge, england, lagos","Europe/London"),
                 ("time in paris, texas, lagos","America/Chicago"),
                 ("time in newcastle, england and lagos","Europe/London"),
                 ("time in trinidad and tobago, lagos","America/Port_of_Spain"),
                 ("time in lagos, xyzville","Africa/Lagos"),
                 ("time in cambridge europe","Europe/London"),
                 ("time in port harcourt nigeria","Africa/Lagos"),
                 ("time in africa / lagos","Africa/Lagos")):
   self.assertIn(want,app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertEqual(app._valid_tz("Benin City Nigeria"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("lagos nigeria asia"),"")
  for s in ("afternoon","evening","hello hello hello"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)
  for s in ("summary","list tasks","give me a rundown please"):
   self.assertTrue(app._BRIEF_RE.fullmatch(s),s)
  for s in ("time","what's time in lagos","the time in lagos"):
   self.assertTrue(app._TIME_RE.fullmatch(s),s)
  for s in ("time for coffee","time in history"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)

class Greeting10(unittest.TestCase):
 def test_greeting10(self):
  for s,want in (("time in kigali","Africa/Kigali"),("time in kigali rwanda","Africa/Kigali"),
                 ("lagos time","Africa/Lagos"),("time lagos","Africa/Lagos"),
                 ("lagos local time","Africa/Lagos"),("hour in lagos","Africa/Lagos"),
                 ("time in barcelona","Europe/Madrid"),("time in philadelphia","America/New_York"),
                 ("time in ghana","Africa/Accra"),("time in benin","Africa/Porto-Novo"),
                 ("time in atlantic city","America/New_York"),("time in saint kitts & nevis","America/St_Kitts"),
                 ("time in durham, nc","America/New_York"),("time in lagos ng","Africa/Lagos"),
                 ("time in africa/lagos/europe/london","Europe/London")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("time in hyderabad","time in san jose"):  # cordoba dominant Argentina greeting39/40, fix42 stale pin
   self.assertIn("ambiguous",app.chat(s,tz="America/Phoenix")["reply"],s)
  self.assertIn("don't recognise",app.chat("time in kigali ghana",tz="America/Phoenix")["reply"])
  for s in ("heyoo","molo","kia ora","wagwan","hi bro","gm","salaam alaikum","ohayo"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)
  for s in ("brief please","brief me please","agenda please","show agenda","calendar","due tomorrow"):
   self.assertTrue(app._BRIEF_RE.fullmatch(s),s)
  self.assertEqual(app._valid_tz("kigali rwanda"),"Africa/Kigali")
  self.assertEqual(app._valid_tz("trinidad & tobago"),"America/Port_of_Spain")
  self.assertEqual(app._valid_tz("port-au-prince"),"America/Port-au-Prince")

class Breaker10(unittest.TestCase):
 def test_breaker10(self):
  for s in ("time to go","time for coffee","time travel tips","what time does the store close",
            "party time","dinner time","now in trouble","time in history","date for prayer"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)
  for s in ("bye","goodbye","see ya later","sleep well","sweet dreams"):
   self.assertFalse(app._GREET_RE.fullmatch(s),s)
  for s,want in (("time in lagos abuja","abuja"),("time in tokyo osaka","osaka"),
                 ("what time is it now in london","ambiguous"),
                 ("time in lagos timezone","Africa/Lagos"),
                 ("time in cambridge, england, uk","Europe/London"),
                 ("time in lagos, nigeria, africa","Africa/Lagos"),
                 ("time in georgia asia","Asia/Tbilisi"),("time in us/eastern","America/New_York"),
                 ("time in lagos and tokyo and paris and berlin and sydney and london and new york","America/New_York")):
   self.assertIn(want,app.chat(s,tz="America/Phoenix")["reply"],s)
  for s in ("france time","georgia time","denmark time","lagos abuja"):  # panama city dominant greeting19
   self.assertEqual(app._valid_tz(s),"",s)

class Greeting11(unittest.TestCase):
 def test_greeting11(self):
  for s,want in (("time in utc","UTC"),("time in gmt","GMT"),
                 ("what time is it in utc","UTC"),("time in lagos utc","Africa/Lagos"),
                 ("time in alice springs","Australia/Darwin"),("time in scotland","Europe/London"),
                 ("time in wales","Europe/London"),("time in northern ireland","Europe/London"),
                 ("time in mexico city","America/Mexico_City"),("time in quebec city","America/Toronto"),
                 ("time in saint john","ambiguous"),("time in lord howe island","Australia/Lord_Howe"),
                 ("pls time in lagos","Africa/Lagos"),("time lagos pls","Africa/Lagos"),
                 ("lagos time pls","Africa/Lagos"),("wat time lagos","Africa/Lagos"),
                 ("time in lagos pls","Africa/Lagos")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
   self.assertNotIn("Indianapolis",out["reply"],s)
  for s in ("good night","night","peace out","bye"):
   self.assertFalse(app._GREET_RE.fullmatch(s),s)
  for s in ("good night devon","👋 devon","👋"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)
  self.assertEqual(app._valid_tz("mexico city"),"America/Mexico_City")
  self.assertEqual(app._valid_tz("quebec city"),"America/Toronto")
  self.assertEqual(app._valid_tz("alice springs"),"Australia/Darwin")
  self.assertEqual(app._valid_tz("utc"),"UTC")

class Breaker11(unittest.TestCase):
 def test_breaker11(self):
  self.assertEqual(app._valid_tz("lagos, nigeria, africa"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("lagos, nigeria, europe"),"")
  self.assertEqual(app._valid_tz("cambridge, england, uk"),"Europe/London")
  for s in ("nowhereville, ny",):
   self.assertEqual(app._valid_tz(s),"",s)
  self.assertEqual(app._valid_tz("cet"),"CET")
  self.assertEqual(app._valid_tz("durham, nc"),"America/New_York")
  for s,want in (("time in new york, ny and los angeles, ca","America/New_York"),
                 ("time in durham, nc and oxford, ms","America/Chicago"),
                 ("lagos and tokyo time","Asia/Tokyo"),
                 ("time in africa/lagos and europe/london","Europe/London"),
                 ("time in caribbean nl","America/Kralendijk"),
                 ("time in victoria, ca","America/Vancouver"),
                 ("time in hamilton, nz","Pacific/Auckland"),
                 ("tell me the time","Phoenix"),("what's the time","Phoenix"),
                 ("what time is it please","Phoenix")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("what is my timezone","time in my life","time in prison","hour in prison","time in space"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)
  for s in ("brief me!","my tasks!","brief me devon"):
   self.assertTrue(app._BRIEF_RE.fullmatch(s),s)
  for s in ("hi ❤️","good morning ☀️"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)

class Greeting12(unittest.TestCase):
 def test_greeting12(self):
  for s,want in (("time in south pole","Pacific/Auckland"),("south pole time","Pacific/Auckland"),
                 ("lagos vs london time","ambiguous"),("lagos london time","ambiguous"),
                 ("lagos, london time","ambiguous"),("time in lagos london tokyo","Asia/Tokyo"),
                 ("time in london, on","America/Toronto"),("time in perth, wa","Australia/Perth"),
                 ("utc time","UTC"),("gmt time","GMT"),("time in the gambia","Africa/Banjul"),
                 ("time in the hague","Europe/Amsterdam"),("timezone in lagos","Africa/Lagos"),
                 ("time now in lagos","Africa/Lagos"),("time check in lagos","Africa/Lagos"),
                 ("time in la","America/Los_Angeles"),("time in ksa","Asia/Riyadh"),
                 ("time in dr congo","Africa/Kinshasa")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("south pole"),"Pacific/Auckland")
  self.assertEqual(app._valid_tz("victoria ca"),"America/Vancouver")
  self.assertEqual(app._valid_tz("london, on"),"America/Toronto")
  for s in ("thanks","thank you devon","cheers"):
   self.assertTrue(app._GREET_RE.fullmatch(s),s)
  for s in ("how's my day been","whats on today","todo list"):
   self.assertTrue(app._BRIEF_RE.fullmatch(s),s)

class Breaker12(unittest.TestCase):
 def test_breaker12(self):
  for s,want in (("time in africa/lagos, europe/london","Europe/London"),
                 ("time in lagos, london, uk","Europe/London"),
                 ("time in lagos and in london","ambiguous"),
                 ("time in lagos plus london","ambiguous"),
                 ("time in kansas city, mo","America/Chicago"),
                 ("time in sydney, nsw","Australia/Sydney"),
                 ("what time zone is lagos","Africa/Lagos"),
                 ("wht time is it in lagos","Africa/Lagos"),
                 ("wat time in lagos","Africa/Lagos"),
                 ("what timezone is lagos in","Africa/Lagos"),
                 ("time in lagos, devon","Africa/Lagos"),
                 ("time in united states","ambiguous")):
   out=app.chat(s,tz="America/Phoenix")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  for s in ("morning time","time difference between lagos and london","time to go"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)

class Greeting13(unittest.TestCase):
 def test_greeting13(self):
  for s,want in (("what time is it","Africa/Lagos"),("what time is it in lagos","Africa/Lagos"),
                 ("what time is it now in london","ambiguous"),("what is the time","Africa/Lagos"),
                 ("time in lagos as well as london","ambiguous"),
                 ("compare lagos and london time","ambiguous"),
                 ("africa/lagos europe/london time","Europe/London"),
                 ("timezone of lagos","Africa/Lagos"),("offset in lagos","Africa/Lagos"),
                 ("time in troll station","Antarctica/Troll"),("time in victoria falls","Africa/Harare"),
                 ("time in praia","Atlantic/Cape_Verde"),("time in kiev","Europe/Kyiv"),
                 ("time in toledo","ambiguous"),("time in toledo spain","Europe/Madrid"),
                 ("time in albany","ambiguous"),("time in albany ny","America/New_York"),
                 ("time in newcastle upon tyne","Europe/London"),
                 ("time in lagos unknownville","unknownville"),
                 ("time in sydney australia","Australia/Sydney")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("antarctica/south_pole"),"Pacific/Auckland")
  self.assertEqual(app._valid_tz("toledo"),"")
  self.assertTrue(app._BRIEF_RE.fullmatch("how is my day"))
  for s in ("time to go","morning time","brief history of rome"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)

class Breaker13(unittest.TestCase):
 def test_breaker13(self):
  for s,want in (("time in athens, ohio","America/New_York"),("time in london, fr","don't recognise"),
                 ("lagos & london time","ambiguous"),("times in lagos and london","ambiguous"),
                 ("time in albany new york","America/New_York"),("time in clinton","ambiguous"),
                 ("time in saint john's","America/St_Johns"),("saint john's time","America/St_Johns"),
                 ("time in nicosia","Asia/Nicosia"),("time in suva","Pacific/Fiji"),
                 ("timezone of lagos","Africa/Lagos"),("time right now","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("utc+1 time"),"UTC+01:00")
  self.assertEqual(app._valid_tz("new york south america"),"")
  self.assertTrue(app._GREET_RE.fullmatch("many thanks"))
  self.assertTrue(app._BRIEF_RE.fullmatch("todo"))

class Greeting14(unittest.TestCase):
 def test_greeting14(self):
  for s,want in (("athens ohio time","America/New_York"),("lagos | london time","ambiguous"),
                 ("utc+1 time","UTC+1"),("africa/lagos time","Africa/Lagos"),
                 ("kansas city, kansas time","America/Chicago"),("atlanta georgia time","America/New_York"),
                 ("what time is it devon","Africa/Lagos"),("wat time is it","Africa/Lagos"),
                 ("time in halley","Etc/GMT+3"),("time in new jersey","America/New_York"),
                 ("time in toronto usa","don't recognise"),("time in africa/lagos, europe/london","Europe/London"),
                 ("time in portland or","America/Los_Angeles"),("time in lagos, france","don't recognise"),
                 ("time in reading","ambiguous"),("local time in lagos","Africa/Lagos"),
                 ("please tell me the time","Africa/Lagos"),("time in brasilia","America/Sao_Paulo"),
                 ("time in oregon","ambiguous")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("portland or"),"America/Los_Angeles")
  self.assertEqual(app._valid_tz("new york state"),"America/New_York")
  self.assertTrue(app._GREET_RE.fullmatch("appreciate you"))
  self.assertTrue(app._BRIEF_RE.fullmatch("what is on today"))
  for s in ("lagos or time","time to go","morning time"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)
   self.assertFalse(app._GREET_RE.fullmatch(s),s)
  self.assertFalse(app._TIME_RE.fullmatch("good night devon"))

class Breaker14(unittest.TestCase):
 def test_breaker14(self):
  for s,want in (("time in new south wales","ambiguous"),("time in lagos, nigeria, europe","don't recognise"),
                 ("time in atlantic/south_georgia","Atlantic/South_Georgia"),("lagos v london time","ambiguous"),
                 ("time in naples florida","America/New_York"),("do you know what time it is in lagos","Africa/Lagos"),
                 ("time in sanaa","Asia/Aden"),("time in honolulu, north america","Pacific/Honolulu")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)

class Greeting15(unittest.TestCase):
 def test_greeting15(self):
  for s,want in (("the time please","Africa/Lagos"),("tell me the current time","Africa/Lagos"),
                 ("show me the time","Africa/Lagos"),("check the time","Africa/Lagos"),
                 ("time in jerusalem israel","Asia/Jerusalem"),("time in san antonio texas","America/Chicago"),
                 ("time in detroit michigan","America/Detroit"),("time in saskatoon","America/Regina"),
                 ("lagos time now please","Africa/Lagos"),("times lagos london","ambiguous")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("jerusalem israel"),"Asia/Jerusalem")
  self.assertTrue(app._GREET_RE.fullmatch("nice one"))
  self.assertTrue(app._BRIEF_RE.fullmatch("any news"))

class Breaker15(unittest.TestCase):
 def test_breaker15(self):
  for s,want in (("time in victoria australia bc","don't recognise"),("time in africa tx","don't recognise"),
                 ("time in barcelona spain","Europe/Madrid"),("lagos plus london time","ambiguous"),
                 ("time in cambridge, england and paris, texas","America/Chicago"),
                 ("time in michigan","ambiguous"),("time in mcmurdo station","Antarctica/McMurdo"),
                 ("time in hagatna","Pacific/Guam"),("time in et","America/New_York"),
                 ("time in pyt","UTC-03:00"),("check the time in lagos","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("cambridge or"),"")
  self.assertEqual(app._valid_tz("springfield or"),"America/Los_Angeles")
  self.assertTrue(app._GREET_RE.fullmatch("welcome everyone"))
  for s in ("time in lagos weather","good morning time","hi time"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)

class Greeting16(unittest.TestCase):
 def test_greeting16(self):
  for s,want in (("time in banff","America/Edmonton"),("time in bulawayo","Africa/Harare"),
                 ("time in sydney nsw","Australia/Sydney"),("time in edmonton ab","America/Edmonton"),
                 ("time in gaborone botswana","Africa/Gaborone"),("current time please","Africa/Lagos"),
                 ("time please devon","Africa/Lagos"),("time in washington dc","America/New_York")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("hello!"))
  self.assertTrue(app._GREET_RE.fullmatch("salam"))
  self.assertTrue(app._BRIEF_RE.fullmatch("recap please"))

class Breaker16(unittest.TestCase):
 def test_breaker16(self):
  for s,want in (("time in prague czech republic","Europe/Prague"),
                 ("time in austin oklahoma","don't recognise"),
                 ("time in las vegas california","don't recognise"),
                 ("time in central america","ambiguous"),
                 ("time in neumayer station","UTC+03:00"),
                 ("time in springfield il","America/Chicago"),
                 ("time in lagos-paris-tokyo","Asia/Tokyo"),
                 ("show me the time in lagos","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("washington dc"),"America/New_York")
  self.assertEqual(app._valid_tz("las vegas california"),"")
  self.assertTrue(app._GREET_RE.fullmatch("good morning!"))
  for s in ("time in lagos weather please","time in lagos tomorrow","time in lagos restaurants"):
   self.assertFalse(app._TIME_RE.fullmatch(s),s)

class Greeting17(unittest.TestCase):
 def test_greeting17(self):
  for s,want in (("time in bendigo","Australia/Melbourne"),("time in cairns","Australia/Brisbane"),
                 ("time in invercargill","Pacific/Auckland"),("time in syracuse","ambiguous"),
                 ("time in cotonou","Africa/Porto-Novo"),("time in halifax nova scotia","America/Halifax"),
                 ("time in st johns antigua","America/Antigua"),("whats the date","Africa/Lagos"),
                 ("what is todays date","Africa/Lagos")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("bonjour"))
  self.assertTrue(app._GREET_RE.fullmatch("guten tag"))
  self.assertTrue(app._BRIEF_RE.fullmatch("brief me"))
  self.assertEqual(app._valid_tz("halifax nova scotia"),"America/Halifax")
  self.assertEqual(app._valid_tz("lagos ghana"),"")

class Breaker17(unittest.TestCase):
    def test_breaker17(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in kyoto japan","Asia/Tokyo"),("time in kyoto, japan","Asia/Tokyo"),("time in east london","Africa/Johannesburg"),("time in lhr","Europe/London"),("time in los","Africa/Lagos"),("time in brighton","ambiguous"),("time in tromsø","Europe/Oslo")]:
            self.assertIn(z,T(q),q)
        self.assertIn("ambiguous",T("time in siberia")); self.assertIn("ambiguous",T("time in the pacific"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos traffic"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos schools"))
        self.assertIsNotNone(g["_TIME_RE"].fullmatch("what are the times in lagos and paris"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("recap today"))
        self.assertEqual(g["_valid_tz"]("kyoto japan"),"Asia/Tokyo")

class Greeting18(unittest.TestCase):
 def test_greeting18(self):
  for s,want in (("time in nelson","ambiguous"),("time in puebla","America/Mexico_City"),
                 ("time in medellin","America/Bogota"),("time in cali","America/Bogota"),
                 ("time in arequipa","America/Lima"),("time in trujillo peru","America/Lima"),
                 ("time in cusco","America/Lima"),("time in barranquilla","America/Bogota"),
                 ("time in eldoret","Africa/Nairobi"),("time in indore","Asia/Kolkata"),
                 ("time in denpasar","Asia/Makassar"),("time in katowice","Europe/Warsaw"),
                 ("time in cluj","Europe/Bucharest"),("whats the clock","Africa/Lagos"),
                 ("time in nelson canada","America/Vancouver"),("time in medellin peru","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("as-salamu alaykum"))
  self.assertTrue(app._BRIEF_RE.fullmatch("briefing please"))
  self.assertEqual(app._valid_tz("medellin colombia"),"America/Bogota")
  self.assertEqual(app._valid_tz("medellin peru"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in lagos sports"))

class Breaker18(unittest.TestCase):
    def test_breaker18(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in nagoya japan","Asia/Tokyo"),("time in lgw","Europe/London"),("time in dome fuji","UTC+03:00"),("time in şanlıurfa","Europe/Istanbul"),("time in alexandria","ambiguous")]:
            self.assertIn(z,T(q),q)
        self.assertIn("ambiguous",T("time in andes"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos movie times"))
        self.assertIsNotNone(g["_TIME_RE"].fullmatch("time rn"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("bonsoir"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("show todos"))
        self.assertEqual(g["_valid_tz"]("nagoya japan"),"Asia/Tokyo")

class Greeting19(unittest.TestCase):
 def test_greeting19(self):
  for s,want in (("time in nadi","Pacific/Fiji"),("time in willemstad","America/Curacao"),
                 ("time in oranjestad","America/Aruba"),("time in guatemala city","America/Guatemala"),
                 ("time in panama city","America/Panama"),("time in rosario","America/Argentina/Cordoba"),
                 ("time in curitiba","America/Sao_Paulo"),("time in antofagasta","America/Santiago"),
                 ("time in fernando de noronha","America/Noronha"),("home time","Africa/Lagos"),
                 ("time in willemstad aruba","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("hello there friend"))
  self.assertTrue(app._GREET_RE.fullmatch("marhaba"))
  self.assertTrue(app._BRIEF_RE.fullmatch("my priorities"))
  self.assertEqual(app._valid_tz("willemstad curacao"),"America/Curacao")
  self.assertEqual(app._valid_tz("willemstad aruba"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in lagos elections"))

class Breaker19(unittest.TestCase):
    def test_breaker19(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in antofagasta","America/Santiago"),("time in abz","Europe/London"),
                    ("time in são luís","America/Fortaleza"),("time in accra and kumasi","Africa/Accra")]:
            self.assertIn(z,T(q),q)
        self.assertEqual(T("time in accra and kumasi").count("Africa/Accra"),1)
        self.assertIn("ambiguous",T("time in carpathians"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos visa appointment"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("coucou"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("the briefing"))
        self.assertEqual(g["_valid_tz"]("antofagasta chile"),"America/Santiago")

class Greeting20(unittest.TestCase):
 def test_greeting20(self):
  for s,want in (("time in lamu","Africa/Nairobi"),("time in kasama","Africa/Lusaka"),
                 ("time in inhambane","Africa/Maputo"),("time in antsirabe","Indian/Antananarivo"),
                 ("time in kutaisi","Asia/Tbilisi"),("time in samarkand","Asia/Tashkent"),
                 ("time in pokhara","Asia/Kathmandu"),("time in mandalay","Asia/Yangon"),
                 ("current local time","Africa/Lagos"),("time in lamu tanzania","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("good day to you"))
  self.assertTrue(app._GREET_RE.fullmatch("mambo vipi"))
  self.assertTrue(app._BRIEF_RE.fullmatch("weekly recap"))
  self.assertEqual(app._valid_tz("lamu kenya"),"Africa/Nairobi")
  self.assertEqual(app._valid_tz("lamu tanzania"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in nairobi elections"))

class Breaker20(unittest.TestCase):
    def test_breaker20(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in lamu","Africa/Nairobi"),("time in nbo","Africa/Nairobi"),
                    ("time in são paulo","America/Sao_Paulo"),("time in lamu and wajir","Africa/Nairobi")]:
            self.assertIn(z,T(q),q)
        self.assertEqual(T("time in lamu and wajir").count("Africa/Nairobi"),1)
        self.assertIn("ambiguous",T("time in pemba"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos petrol prices"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("good day to you"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("weekly recap"))
        self.assertEqual(g["_valid_tz"]("lamu kenya"),"Africa/Nairobi")

class Greeting21(unittest.TestCase):
 def test_greeting21(self):
  for s,want in (("time in galway","Europe/Dublin"),("time in porto","Europe/Lisbon"),
                 ("time in bologna","Europe/Rome"),("time in antalya","Europe/Istanbul"),
                 ("time in sendai","Asia/Tokyo"),("time in busan","Asia/Seoul"),
                 ("time in pune","Asia/Kolkata"),("time in lahore","Asia/Karachi"),
                 ("time check","Africa/Lagos"),("time in galway scotland","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("rise and shine"))
  self.assertTrue(app._GREET_RE.fullmatch("top of the day"))
  self.assertTrue(app._BRIEF_RE.fullmatch("morning briefing"))
  self.assertEqual(app._valid_tz("galway ireland") if False else app._valid_tz("bangor wales"),"Europe/London")
  self.assertEqual(app._valid_tz("galway scotland"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in galway festival"))

class Breaker21(unittest.TestCase):
    def test_breaker21(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in bergen","Europe/Oslo"),("time in bgo","Europe/Oslo"),
                    ("time in næstved","Europe/Copenhagen"),("time in bergen and trondheim","Europe/Oslo")]:
            self.assertIn(z,T(q),q)
        self.assertEqual(T("time in bergen and trondheim").count("Europe/Oslo"),1)
        self.assertIn("ambiguous",T("time in hamilton"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in london festival"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("rise and shine"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("morning briefing"))
        self.assertEqual(g["_valid_tz"]("bergen norway"),"Europe/Oslo")

class Greeting22(unittest.TestCase):
 def test_greeting22(self):
  for s,want in (("time in zanzibar","Africa/Dar_es_Salaam"),("time in jinja","Africa/Kampala"),
                 ("time in ndola","Africa/Lusaka"),("time in bulawayo","Africa/Harare"),
                 ("time in bamako","Africa/Bamako"),("time in nassau","America/Nassau"),
                 ("time in nadi","Pacific/Fiji"),("time in apia","Pacific/Apia"),
                 ("time in aqaba","Asia/Amman"),("time in batumi","Asia/Tbilisi"),
                 ("tell me the time","Africa/Lagos"),("time in zanzibar kenya","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("jambo devon"))
  self.assertTrue(app._GREET_RE.fullmatch("kia ora devon"))
  self.assertTrue(app._BRIEF_RE.fullmatch("morning roundup"))
  self.assertEqual(app._valid_tz("walvis bay"),"Africa/Windhoek")
  self.assertEqual(app._valid_tz("zanzibar kenya"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in zanzibar safari tours"))

class Breaker22(unittest.TestCase):
    def test_breaker22(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in zanzibar","Africa/Dar_es_Salaam"),("time in nadi","Pacific/Fiji"),
                    ("time in thika","Africa/Nairobi"),("time in moshi","Africa/Dar_es_Salaam"),
                    ("tml time","Africa/Accra"),("time at srt airport","Africa/Kampala"),
                    ("time in uyt","America/Montevideo"),("time in lubango, angola","Africa/Luanda"),
                    ("time in bahia blanca","America/Argentina/Buenos_Aires"),
                    ("time in zanzibar and arusha","Africa/Dar_es_Salaam")]:
            self.assertIn(z,T(q),q)
        self.assertEqual(T("time in zanzibar and arusha").count("Africa/Dar_es_Salaam"),1)
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in zanzibar safari tours"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in lagos visa rules"))
        self.assertIn("ambiguous",T("time in san francisco"))
        self.assertIn("Africa/Dar_es_Salaam",T("time in lagos and thika and moshi"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("jambo devon"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("morning roundup"))
        self.assertEqual(g["_valid_tz"]("zanzibar"),"Africa/Dar_es_Salaam")

class Greeting23(unittest.TestCase):
 def test_greeting23(self):
  for s,want in (("time in tampere","Europe/Helsinki"),("time in akranes","Atlantic/Reykjavik"),
                 ("time in labasa","Pacific/Fiji"),("time in gizo","Pacific/Guadalcanal"),
                 ("time in madang","Pacific/Port_Moresby"),("time in luganville","Pacific/Efate"),
                 ("time in pokhara","Asia/Kathmandu"),("island time","Africa/Lagos"),
                 ("time in tampere sweden","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("terve devon"))
  self.assertTrue(app._GREET_RE.fullmatch("bula vinaka devon"))
  self.assertTrue(app._BRIEF_RE.fullmatch("island update"))
  self.assertEqual(app._valid_tz("tampere"),"Europe/Helsinki")
  self.assertEqual(app._valid_tz("tampere sweden"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in tampere sauna prices"))

class Breaker23(unittest.TestCase):
    def test_breaker23(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in tampere","Europe/Helsinki"),("time in labasa","Pacific/Fiji"),
                    ("time in moundou","Africa/Ndjamena"),("time in exeter","ambiguous"),
                    ("sou time","Europe/London"),("time at huy airport","Europe/London"),
                    ("what is the hour","Africa/Lagos"),("time in my zone","Africa/Lagos")]:
            self.assertIn(z,T(q),q)
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in accra property tax"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("terve devon"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("island update"))
        self.assertEqual(g["_valid_tz"]("tampere"),"Europe/Helsinki")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"people call me anu"}]}).get("name"),"anu")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"my base is exeter"}]}).get("timezone"),"Europe/London")

class Greeting24(unittest.TestCase):
 def test_greeting24(self):
  for s,want in (("time in sapele","Africa/Lagos"),("time in shinyanga","Africa/Dar_es_Salaam"),
                 ("time in arua","Africa/Kampala"),("time in liverpool, england","Europe/London"),
                 ("time in london","ambiguous"),("mate what's the time","Africa/Lagos"),
                 ("time in pretoria namibia","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("night devon"))
  self.assertTrue(app._BRIEF_RE.fullmatch("show me a briefing devon"))
  self.assertEqual(app._valid_tz("sapele"),"Africa/Lagos")
  self.assertEqual(app._valid_tz("london"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in nairobi party planning"))

class Breaker24(unittest.TestCase):
    def test_breaker24(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in sapele","Africa/Lagos"),("time in nalerigu","Africa/Accra"),
                    ("time in görlitz","Europe/Berlin"),("sct time","Asia/Aden"),
                    ("time at wat airport","Europe/Dublin"),("mate what's the time","Africa/Lagos"),
                    ("time in west africa time lagos","Africa/Lagos"),
                    ("time in thies with surat","Asia/Kolkata")]:
            self.assertIn(z,T(q),q)
        self.assertIn("ambiguous",T("time in london"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in nairobi party planning"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("night devon"))
        self.assertIsNotNone(g["_BRIEF_RE"].fullmatch("show me a briefing devon"))
        self.assertEqual(g["_valid_tz"]("göppingen"),"Europe/Berlin")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"name anu"}]}).get("name"),"anu")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"i am residing in kitwe"}]}).get("timezone"),"Africa/Lusaka")

class Greeting25(unittest.TestCase):
 def test_greeting25(self):
  for s,want in (("time in robertsport","Africa/Monrovia"),("time in tapeta","Africa/Monrovia"),
                 ("time in bath","ambiguous"),("current hour","Africa/Lagos"),
                 ("time in omdurman south sudan","don't recognise")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertTrue(app._GREET_RE.fullmatch("gruss gott devon"))
  self.assertEqual(app._valid_tz("robertsport"),"Africa/Monrovia")
  self.assertEqual(app._valid_tz("bath"),"")
  self.assertFalse(app._TIME_RE.fullmatch("time in brikama stock prices"))

class Breaker25(unittest.TestCase):
    def test_breaker25(self):
        g=vars(app)
        def T(q): return app.chat(q,tz="Africa/Lagos")["reply"]
        for q,z in [("time in robertsport","Africa/Monrovia"),("time in mattru jong","Africa/Freetown"),
                    ("time in gbarnga beside kakata","Africa/Monrovia"),("current hour","Africa/Lagos"),
                    ("time in ast doha","Asia/Qatar"),("time in gambia time banjul","Africa/Banjul")]:
            self.assertIn(z,T(q),q)
        self.assertIn("ambiguous",T("time in bath"))
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in brikama stock prices"))
        self.assertIsNotNone(g["_GREET_RE"].fullmatch("gruss gott devon"))
        self.assertEqual(g["_facts17"]({"facts":[{"text":"mates call me anu"}]}).get("name"),"anu")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"i am domiciled in gbarnga"}]}).get("timezone"),"Africa/Monrovia")
        self.assertEqual(g["_facts17"]({"facts":[{"text":"set my timezone to africa/porto-novo"}]}).get("timezone"),"Africa/Porto-Novo")

class Greeting26(unittest.TestCase):
 def test_greeting26(self):
  for s,want in (("time in chongwe","Africa/Lusaka"),("time in karoi","Africa/Harare"),
                 ("time in chegutu zimbabwe","Africa/Harare")):
   out=app.chat(s,tz="Africa/Lagos")
   self.assertEqual(out["tool"],"time",s); self.assertIn(want,out["reply"],s)
  self.assertEqual(app._valid_tz("chongwe"),"Africa/Lusaka")

def T(q):
    return app.chat(q,tz='Africa/Lagos')['reply']
g=vars(app)
class Breaker26(unittest.TestCase):
    def test_breaker26(self):
        for q,z in [("time in chongwe","Africa/Lusaka"),("time in karoi","Africa/Harare"),
                    ("time in dedza","Africa/Blantyre"),("time in kanye","Africa/Gaborone"),
                    ("time in chipata alongside petauke","Africa/Lusaka"),
                    ("time in chegutu, zimbabwe","Africa/Harare")]:
            self.assertIn(z,T(q),q)
        self.assertEqual(g["_valid_tz"]("chongwe"),"Africa/Lusaka")
        self.assertIsNone(g["_TIME_RE"].fullmatch("time in chipata pool fees"))

class Greeting27(unittest.TestCase):
 def test_greeting27(self):
  out=app.chat('time in chinsali',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in chinsali'); self.assertIn('Africa/Lusaka',out["reply"],'time in chinsali')
  out=app.chat('time in mporokoso',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in mporokoso'); self.assertIn('Africa/Lusaka',out["reply"],'time in mporokoso')
  out=app.chat('time in samfya',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in samfya'); self.assertIn('Africa/Lusaka',out["reply"],'time in samfya')
  self.assertEqual(app._valid_tz('hexham'),"")

class Breaker27(unittest.TestCase):
    def test_breaker27(self):
        self.assertIn('Africa/Lusaka',app.chat('time in chinsali',tz="Africa/Lagos")["reply"],'time in chinsali')
        self.assertIn('Africa/Lusaka',app.chat('time in mporokoso',tz="Africa/Lagos")["reply"],'time in mporokoso')
        self.assertIn("ambiguous",app.chat('time in hexham',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in chinsali dentist appointment'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('dumelang devon'))

class Greeting28(unittest.TestCase):
 def test_greeting28(self):
  out=app.chat('time in chikankata',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in chikankata'); self.assertIn('Africa/Lusaka',out["reply"],'time in chikankata')
  out=app.chat('time in raffingora',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in raffingora'); self.assertIn('Africa/Harare',out["reply"],'time in raffingora')
  out=app.chat('time in madisi',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in madisi'); self.assertIn('Africa/Blantyre',out["reply"],'time in madisi')
  self.assertEqual(app._valid_tz('haringey'),"")

class Breaker28(unittest.TestCase):
    def test_breaker28(self):
        self.assertIn('Africa/Lusaka',app.chat('time in chikankata',tz="Africa/Lagos")["reply"],'time in chikankata')
        self.assertIn("ambiguous",app.chat('time in haringey',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in kaporo plumber prices'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon mate'))

class Greeting29(unittest.TestCase):
 def test_greeting29(self):
  out=app.chat('time in chibombo',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in chibombo'); self.assertIn('Africa/Lusaka',out["reply"],'time in chibombo')
  out=app.chat('time in luangwa',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in luangwa'); self.assertIn('Africa/Lusaka',out["reply"],'time in luangwa')
  out=app.chat('time in nyimba',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in nyimba'); self.assertIn('Africa/Lusaka',out["reply"],'time in nyimba')
  self.assertEqual(app._valid_tz('hammersmith'),"")

class Breaker29(unittest.TestCase):
    def test_breaker29(self):
        self.assertIn('Africa/Lusaka',app.chat('time in chibombo',tz="Africa/Lagos")["reply"],'time in chibombo')
        self.assertIn("ambiguous",app.chat('time in hammersmith',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in chibombo dentist prices'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon skipper'))

class Greeting30(unittest.TestCase):
 def test_greeting30(self):
  out=app.chat('time in pongola',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in pongola'); self.assertIn('Africa/Johannesburg',out["reply"],'time in pongola')
  out=app.chat('time in melmoth',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in melmoth'); self.assertIn('Africa/Johannesburg',out["reply"],'time in melmoth')
  out=app.chat('time in eshowe',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in eshowe'); self.assertIn('Africa/Johannesburg',out["reply"],'time in eshowe')
  self.assertEqual(app._valid_tz('wellington'),"")

class Breaker30(unittest.TestCase):
    def test_breaker30(self):
        self.assertIn('Africa/Johannesburg',app.chat('time in pongola',tz="Africa/Lagos")["reply"],'time in pongola')
        self.assertIn("ambiguous",app.chat('time in wellington',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in gingindlovu ferry fares'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon cartographer'))

class Greeting31(unittest.TestCase):
 def test_greeting31(self):
  out=app.chat('time in mwihoko',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in mwihoko'); self.assertIn('Africa/Nairobi',out["reply"],'time in mwihoko')
  out=app.chat('time in kasarani',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in kasarani'); self.assertIn('Africa/Nairobi',out["reply"],'time in kasarani')
  out=app.chat('time in bedok',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in bedok'); self.assertIn('Asia/Singapore',out["reply"],'time in bedok')
  self.assertEqual(app._valid_tz('eugene'),"")

class Breaker31(unittest.TestCase):
    def test_breaker31(self):
        self.assertIn('Africa/Nairobi',app.chat('time in mwihoko',tz="Africa/Lagos")["reply"],'time in mwihoko')
        self.assertIn("ambiguous",app.chat('time in eugene',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in kasarani minibus fares'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon locksmith'))

class Greeting32(unittest.TestCase):
 def test_greeting32(self):
  out=app.chat('time in sidi bernoussi',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in sidi bernoussi'); self.assertIn('Africa/Casablanca',out["reply"],'time in sidi bernoussi')
  self.assertEqual(app._valid_tz('fairview'),"")

class Breaker32(unittest.TestCase):
    def test_breaker32(self):
        self.assertIn('Africa/Casablanca',app.chat('time in sidi bernoussi',tz="Africa/Lagos")["reply"],'time in sidi bernoussi')
        self.assertIn("ambiguous",app.chat('time in fairview',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in sidi bernoussi ferry fares'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon apothecary'))

class Greeting33(unittest.TestCase):
 def test_greeting33(self):
  out=app.chat('time in abokobi',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in abokobi'); self.assertIn('Africa/Accra',out["reply"],'time in abokobi')
  self.assertEqual(app._valid_tz('riverside'),"")

class Breaker33(unittest.TestCase):
    def test_breaker33(self):
        self.assertIn('Africa/Accra',app.chat('time in abokobi',tz="Africa/Lagos")["reply"],'time in abokobi')
        self.assertIn("ambiguous",app.chat('time in riverside',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in abokobi train fares'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon blacksmith'))

class Greeting34(unittest.TestCase):
 def test_greeting34(self):
  out=app.chat('time in sangotedo lagos',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in sangotedo lagos'); self.assertIn('Africa/Lagos',out["reply"],'time in sangotedo lagos')
  self.assertEqual(app._valid_tz('elmwood'),"")

class Breaker34(unittest.TestCase):
    def test_breaker34(self):
        self.assertIn('Africa/Lagos',app.chat('time in sangotedo lagos',tz="Africa/Lagos")["reply"],'time in sangotedo lagos')
        self.assertIn("ambiguous",app.chat('time in elmwood',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in sangotedo lagos bus timetables'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon falcon keeper'))

class Greeting35(unittest.TestCase):
 def test_greeting35(self):
  out=app.chat('time in osu accra',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in osu accra'); self.assertIn('Africa/Accra',out["reply"],'time in osu accra')
  self.assertEqual(app._valid_tz('kingsley'),"")

class Breaker35(unittest.TestCase):
    def test_breaker35(self):
        self.assertIn('Africa/Accra',app.chat('time in osu accra',tz="Africa/Lagos")["reply"],'time in osu accra')
        self.assertIn("ambiguous",app.chat('time in kingsley',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in labone accra coach timetables'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon osprey keeper'))

class Greeting36(unittest.TestCase):
 def test_greeting36(self):
  out=app.chat('time in tooting london',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in tooting london'); self.assertIn('Europe/London',out["reply"],'time in tooting london')
  self.assertEqual(app._valid_tz('phoenix'),"")

class Breaker36(unittest.TestCase):
    def test_breaker36(self):
        self.assertIn('Europe/London',app.chat('time in tooting london',tz="Africa/Lagos")["reply"],'time in tooting london')
        self.assertIn("ambiguous",app.chat('time in phoenix',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in ealing london bus departures'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon garnet keeper'))

class Greeting37(unittest.TestCase):
 def test_greeting37(self):
  out=app.chat('time in caballito buenos aires',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in caballito buenos aires'); self.assertIn('America/Argentina/Buenos_Aires',out["reply"],'time in caballito buenos aires')
  self.assertEqual(app._valid_tz('doverton'),"")

class Breaker37(unittest.TestCase):
    def test_breaker37(self):
        self.assertIn('America/Argentina/Buenos_Aires',app.chat('time in caballito buenos aires',tz="Africa/Lagos")["reply"],'time in caballito buenos aires')
        self.assertIn("ambiguous",app.chat('time in doverton',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in mataderos buenos aires tram departures'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon iolite keeper'))

class Greeting38(unittest.TestCase):
 def test_greeting38(self):
  out=app.chat('time in zona rio tijuana',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in zona rio tijuana'); self.assertIn('America/Tijuana',out["reply"],'time in zona rio tijuana')
  self.assertEqual(app._valid_tz('beacon'),"")

class Breaker38(unittest.TestCase):
    def test_breaker38(self):
        self.assertIn('America/Tijuana',app.chat('time in zona rio tijuana',tz="Africa/Lagos")["reply"],'time in zona rio tijuana')
        self.assertIn("ambiguous",app.chat('time in beacon',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in sanchez taboada tijuana cable car departures'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon citrine keeper'))

class Greeting39(unittest.TestCase):
 def test_greeting39(self):
  out=app.chat('time in ahwatukee phoenix',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in ahwatukee phoenix'); self.assertIn('America/Phoenix',out["reply"],'time in ahwatukee phoenix')
  self.assertEqual(app._valid_tz('dexter'),"")

class Breaker39(unittest.TestCase):
    def test_breaker39(self):
        self.assertIn('America/Phoenix',app.chat('time in ahwatukee phoenix',tz="Africa/Lagos")["reply"],'time in ahwatukee phoenix')
        self.assertIn("ambiguous",app.chat('time in dexter',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in arcadia lite phoenix ice rink hours'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('hello devon hobby keeper'))

class Greeting40(unittest.TestCase):
 def test_greeting40(self):
  out=app.chat('time in hippodrome bamako',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in hippodrome bamako'); self.assertIn('Africa/Bamako',out["reply"],'time in hippodrome bamako')
  self.assertEqual(app._valid_tz('essex'),"")

class Breaker40(unittest.TestCase):
    def test_breaker40(self):
        self.assertIn('Africa/Bamako',app.chat('time in hippodrome bamako',tz="Africa/Lagos")["reply"],'time in hippodrome bamako')
        self.assertIn("ambiguous",app.chat('time in essex',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in sebenikoro bamako bowling alley hours'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('howdy devon quokka shepherd'))

class Greeting41(unittest.TestCase):
 def test_greeting41(self):
  out=app.chat('time in roma maseru',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in roma maseru'); self.assertIn('Africa/Maseru',out["reply"],'time in roma maseru')
  self.assertEqual(app._valid_tz('bloomington'),"")

class Breaker41(unittest.TestCase):
    def test_breaker41(self):
        self.assertIn('Africa/Maseru',app.chat('time in roma maseru',tz="Africa/Lagos")["reply"],'time in roma maseru')
        self.assertIn("ambiguous",app.chat('time in bloomington',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in khubetsoana maseru trampoline park hours'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon axolotl guardian'))

class Greeting42(unittest.TestCase):
 def test_greeting42(self):
  out=app.chat('time in kirovsky irkutsk',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in kirovsky irkutsk'); self.assertIn('Asia/Irkutsk',out["reply"],'time in kirovsky irkutsk')
  self.assertEqual(app._valid_tz('clarksville'),"")

class Breaker42(unittest.TestCase):
    def test_breaker42(self):
        self.assertIn('Asia/Irkutsk',app.chat('time in kirovsky irkutsk',tz="Africa/Lagos")["reply"],'time in kirovsky irkutsk')
        self.assertIn("ambiguous",app.chat('time in clarksville',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in sverdlovsky irkutsk bouldering wall hours'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon numbat guardian'))

class Greeting43(unittest.TestCase):
 def test_greeting43(self):
  out=app.chat('time in escaldes engordany andorra la vella',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in escaldes engordany andorra la vella'); self.assertIn('Europe/Andorra',out["reply"],'time in escaldes engordany andorra la vella')
  self.assertEqual(app._valid_tz('mason'),"")

class Breaker43(unittest.TestCase):
    def test_breaker43(self):
        self.assertIn('Europe/Andorra',app.chat('time in escaldes engordany andorra la vella',tz="Africa/Lagos")["reply"],'time in escaldes engordany andorra la vella')
        self.assertIn("ambiguous",app.chat('time in mason',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in la massana andorra la vella trampoline arena hours'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pangolin sentinel'))

class Greeting44(unittest.TestCase):
 def test_greeting44(self):
  out=app.chat('time in benzu ceuta',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in benzu ceuta'); self.assertIn('Africa/Ceuta',out["reply"],'time in benzu ceuta')
  self.assertEqual(app._valid_tz('zanesville'),"")

class Breaker44(unittest.TestCase):
    def test_breaker44(self):
        self.assertIn('Africa/Ceuta',app.chat('time in benzu ceuta',tz="Africa/Lagos")["reply"],'time in benzu ceuta')
        self.assertIn("ambiguous",app.chat('time in zanesville',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in barriada juan carlos ceuta bouldering gym sessions'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka warden'))

class Greeting45(unittest.TestCase):
 def test_greeting45(self):
  out=app.chat('time in villa carlos paz cordoba',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in villa carlos paz cordoba'); self.assertIn('America/Argentina/Cordoba',out["reply"],'time in villa carlos paz cordoba')
  self.assertEqual(app._valid_tz('ashtabula'),"")

class Breaker45(unittest.TestCase):
    def test_breaker45(self):
        self.assertIn('America/Argentina/Cordoba',app.chat('time in villa carlos paz cordoba',tz="Africa/Lagos")["reply"],'time in villa carlos paz cordoba')
        self.assertIn("ambiguous",app.chat('time in ashtabula',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in san francisco cordoba kayak rental docks'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon wombat sentinel'))

class Greeting46(unittest.TestCase):
 def test_greeting46(self):
  out=app.chat('time in san lorenzo salta',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in san lorenzo salta'); self.assertIn('America/Argentina/Salta',out["reply"],'time in san lorenzo salta')
  self.assertEqual(app._valid_tz('wilkes barre'),"")

class Breaker46(unittest.TestCase):
    def test_breaker46(self):
        self.assertIn('America/Argentina/Salta',app.chat('time in san lorenzo salta',tz="Africa/Lagos")["reply"],'time in san lorenzo salta')
        self.assertIn("ambiguous",app.chat('time in wilkes barre',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in metan salta paddleboard rental piers'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pangolin bellringer'))

class Greeting47(unittest.TestCase):
 def test_greeting47(self):
  out=app.chat('time in tinogasta catamarca',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in tinogasta catamarca'); self.assertIn('America/Argentina/Catamarca',out["reply"],'time in tinogasta catamarca')
  self.assertEqual(app._valid_tz('hattiesburg'),"")

class Breaker47(unittest.TestCase):
    def test_breaker47(self):
        self.assertIn('America/Argentina/Catamarca',app.chat('time in tinogasta catamarca',tz="Africa/Lagos")["reply"],'time in tinogasta catamarca')
        self.assertIn("ambiguous",app.chat('time in hattiesburg',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in fiambala catamarca kayak launch ramps'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon axolotl bellringer'))

class Greeting48(unittest.TestCase):
 def test_greeting48(self):
  out=app.chat('time in tolhuin ushuaia',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in tolhuin ushuaia'); self.assertIn('America/Argentina/Ushuaia',out["reply"],'time in tolhuin ushuaia')
  self.assertEqual(app._valid_tz('baton rouge'),"")

class Breaker48(unittest.TestCase):
    def test_breaker48(self):
        self.assertIn('America/Argentina/Ushuaia',app.chat('time in tolhuin ushuaia',tz="Africa/Lagos")["reply"],'time in tolhuin ushuaia')
        self.assertIn("ambiguous",app.chat('time in baton rouge',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in lago escondido ushuaia ferry timetable offices'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon numbat bellfounder'))

class Greeting49(unittest.TestCase):
 def test_greeting49(self):
  out=app.chat('time in sapawe atikokan',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in sapawe atikokan'); self.assertIn('America/Atikokan',out["reply"],'time in sapawe atikokan')
  self.assertEqual(app._valid_tz('columbus mississippi'),"")

class Breaker49(unittest.TestCase):
    def test_breaker49(self):
        self.assertIn('America/Atikokan',app.chat('time in sapawe atikokan',tz="Africa/Lagos")["reply"],'time in sapawe atikokan')
        self.assertIn("ambiguous",app.chat('time in columbus mississippi',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in heart lake ontario atikokan lighthouse keeper rosters'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pangolin glassblower'))

class Greeting50(unittest.TestCase):
 def test_greeting50(self):
  out=app.chat('time in villa manihuales coyhaique',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in villa manihuales coyhaique'); self.assertIn('America/Coyhaique',out["reply"],'time in villa manihuales coyhaique')
  self.assertEqual(app._valid_tz('knoxville tennessee'),"")

class Breaker50(unittest.TestCase):
    def test_breaker50(self):
        self.assertIn('America/Coyhaique',app.chat('time in villa manihuales coyhaique',tz="Africa/Lagos")["reply"],'time in villa manihuales coyhaique')
        self.assertIn("ambiguous",app.chat('time in knoxville tennessee',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in puerto gala coyhaique coral spawning surveys'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka cooper'))

class Greeting51(unittest.TestCase):
 def test_greeting51(self):
  out=app.chat('time in station nord danmarkshavn',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in station nord danmarkshavn'); self.assertIn('America/Danmarkshavn',out["reply"],'time in station nord danmarkshavn')
  self.assertEqual(app._valid_tz('evansville indiana'),"")

class Breaker51(unittest.TestCase):
    def test_breaker51(self):
        self.assertIn('America/Danmarkshavn',app.chat('time in station nord danmarkshavn',tz="Africa/Lagos")["reply"],'time in station nord danmarkshavn')
        self.assertIn("ambiguous",app.chat('time in evansville indiana',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in shannon island danmarkshavn tidepool anemone surveys'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon echidna tinker'))

class Greeting52(unittest.TestCase):
 def test_greeting52(self):
  out=app.chat('time in laval montreal',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in laval montreal'); self.assertIn('America/Montreal',out["reply"],'time in laval montreal')
  self.assertEqual(app._valid_tz('kayenta arizona'),"")

class Breaker52(unittest.TestCase):
    def test_breaker52(self):
        self.assertIn('America/Montreal',app.chat('time in laval montreal',tz="Africa/Lagos")["reply"],'time in laval montreal')
        self.assertIn("ambiguous",app.chat('time in kayenta arizona',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in repentigny montreal mangrove propagule counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pademelon cooper'))

class Greeting53(unittest.TestCase):
 def test_greeting53(self):
  out=app.chat('time in alton marengo indiana',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in alton marengo indiana'); self.assertIn('America/Indiana/Marengo',out["reply"],'time in alton marengo indiana')
  self.assertEqual(app._valid_tz('ironwood upper peninsula michigan'),"")

class Breaker53(unittest.TestCase):
    def test_breaker53(self):
        self.assertIn('America/Indiana/Marengo',app.chat('time in alton marengo indiana',tz="Africa/Lagos")["reply"],'time in alton marengo indiana')
        self.assertIn("ambiguous",app.chat('time in ironwood upper peninsula michigan',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in fredonia marengo indiana bog pool dipwell readings'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka ashworth'))

class Greeting54(unittest.TestCase):
 def test_greeting54(self):
  out=app.chat('time in bailey peninsula casey station wilkes land',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in bailey peninsula casey station wilkes land'); self.assertIn('Antarctica/Casey',out["reply"],'time in bailey peninsula casey station wilkes land')
  self.assertEqual(app._valid_tz('bonners ferry idaho panhandle'),"")

class Breaker54(unittest.TestCase):
    def test_breaker54(self):
        self.assertIn('Antarctica/Casey',app.chat('time in bailey peninsula casey station wilkes land',tz="Africa/Lagos")["reply"],'time in bailey peninsula casey station wilkes land')
        self.assertIn("ambiguous",app.chat('time in bonners ferry idaho panhandle',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in peterson island casey station wilkes land estuary mudflat core samples'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon wombat fairholme'))

class Greeting55(unittest.TestCase):
 def test_greeting55(self):
  out=app.chat('time in lake vostok north shore vostok station princess elizabeth land',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in lake vostok north shore vostok station princess elizabeth land'); self.assertIn('Antarctica/Vostok',out["reply"],'time in lake vostok north shore vostok station princess elizabeth land')
  self.assertEqual(app._valid_tz('gary city indiana northwest'),"")

class Breaker55(unittest.TestCase):
    def test_breaker55(self):
        self.assertIn('Antarctica/Vostok',app.chat('time in lake vostok north shore vostok station princess elizabeth land',tz="Africa/Lagos")["reply"],'time in lake vostok north shore vostok station princess elizabeth land')
        self.assertIn("ambiguous",app.chat('time in gary city indiana northwest',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in vostok weather mast vostok station princess elizabeth land glacial moraine boulder counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka hartfield'))

class Greeting56(unittest.TestCase):
 def test_greeting56(self):
  out=app.chat('time in mindelo town praia santiago island',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in mindelo town praia santiago island'); self.assertIn('Etc/GMT+1',out["reply"],'time in mindelo town praia santiago island')
  self.assertEqual(app._valid_tz('scottsbluff city nebraska panhandle'),"")

class Breaker56(unittest.TestCase):
    def test_breaker56(self):
        self.assertIn('Etc/GMT+1',app.chat('time in mindelo town praia santiago island',tz="Africa/Lagos")["reply"],'time in mindelo town praia santiago island')
        self.assertIn("ambiguous",app.chat('time in scottsbluff city nebraska panhandle',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in espargos town praia santiago island tidepool anemone tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings to you devon pangolin bramblewick'))

class Greeting57(unittest.TestCase):
 def test_greeting57(self):
  out=app.chat('time in evanston city chicago cook county lakeshore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in evanston city chicago cook county lakeshore'); self.assertIn('CST6CDT',out["reply"],'time in evanston city chicago cook county lakeshore')
  self.assertEqual(app._valid_tz('pensacola city florida panhandle gulf coast'),"")

class Breaker57(unittest.TestCase):
    def test_breaker57(self):
        self.assertIn('CST6CDT',app.chat('time in evanston city chicago cook county lakeshore',tz="Africa/Lagos")["reply"],'time in evanston city chicago cook county lakeshore')
        self.assertIn("ambiguous",app.chat('time in pensacola city florida panhandle gulf coast',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in berwyn city chicago cook county lakeshore dune grass rhizome counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings to you devon ocelot briarcombe'))

class Greeting58(unittest.TestCase):
 def test_greeting58(self):
  out=app.chat('time in petaling jaya city kuala lumpur klang valley basin',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in petaling jaya city kuala lumpur klang valley basin'); self.assertIn('Asia/Kuala_Lumpur',out["reply"],'time in petaling jaya city kuala lumpur klang valley basin')
  self.assertEqual(app._valid_tz('burns city eastern oregon high desert basin'),"")

class Breaker58(unittest.TestCase):
    def test_breaker58(self):
        self.assertIn('Asia/Kuala_Lumpur',app.chat('time in petaling jaya city kuala lumpur klang valley basin',tz="Africa/Lagos")["reply"],'time in petaling jaya city kuala lumpur klang valley basin')
        self.assertIn("ambiguous",app.chat('time in burns city eastern oregon high desert basin',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in ampang town kuala lumpur klang valley basin mangrove propagule counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings to you devon pangolin quillhaven'))

class Greeting59(unittest.TestCase):
 def test_greeting59(self):
  out=app.chat('time in maardu city tallinn harju coastal plain reach',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in maardu city tallinn harju coastal plain reach'); self.assertIn('Europe/Tallinn',out["reply"],'time in maardu city tallinn harju coastal plain reach')
  self.assertEqual(app._valid_tz('dickinson city southwest north dakota badlands border'),"")

class Breaker59(unittest.TestCase):
    def test_breaker59(self):
        self.assertIn('Europe/Tallinn',app.chat('time in maardu city tallinn harju coastal plain reach',tz="Africa/Lagos")["reply"],'time in maardu city tallinn harju coastal plain reach')
        self.assertIn("ambiguous",app.chat('time in dickinson city southwest north dakota badlands border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in loksa town tallinn harju coastal plain reach tide wrack amphipod counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon bandicoot cindercombe'))

class Greeting60(unittest.TestCase):
 def test_greeting60(self):
  out=app.chat('time in fremantle city perth swan river coastal plain',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in fremantle city perth swan river coastal plain'); self.assertIn('Australia/Perth',out["reply"],'time in fremantle city perth swan river coastal plain')
  self.assertEqual(app._valid_tz('miles city city southeast montana powder river border'),"")

class Breaker60(unittest.TestCase):
    def test_breaker60(self):
        self.assertIn('Australia/Perth',app.chat('time in fremantle city perth swan river coastal plain',tz="Africa/Lagos")["reply"],'time in fremantle city perth swan river coastal plain')
        self.assertIn("ambiguous",app.chat('time in miles city city southeast montana powder river border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in ellenbrook city perth swan river coastal plain mudflat lugworm cast counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pangolin aldermere'))

class Greeting61(unittest.TestCase):
 def test_greeting61(self):
  out=app.chat('time in abovyan town yerevan hrazdan gorge plateau',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in abovyan town yerevan hrazdan gorge plateau'); self.assertIn('Asia/Yerevan',out["reply"],'time in abovyan town yerevan hrazdan gorge plateau')
  self.assertEqual(app._valid_tz('valentine city north central nebraska loess hills border'),"")

class Breaker61(unittest.TestCase):
    def test_breaker61(self):
        self.assertIn('Asia/Yerevan',app.chat('time in abovyan town yerevan hrazdan gorge plateau',tz="Africa/Lagos")["reply"],'time in abovyan town yerevan hrazdan gorge plateau')
        self.assertIn("ambiguous",app.chat('time in valentine city north central nebraska loess hills border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in byureghavan town yerevan hrazdan gorge plateau heathland adder basking tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon kinkajou hazelcombe'))

class Greeting62(unittest.TestCase):
 def test_greeting62(self):
  out=app.chat('time in launceston town hobart derwent estuary foothills',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in launceston town hobart derwent estuary foothills'); self.assertIn('Australia/Hobart',out["reply"],'time in launceston town hobart derwent estuary foothills')
  self.assertEqual(app._valid_tz('hays city central kansas smoky hills border'),"")

class Breaker62(unittest.TestCase):
    def test_breaker62(self):
        self.assertIn('Australia/Hobart',app.chat('time in launceston town hobart derwent estuary foothills',tz="Africa/Lagos")["reply"],'time in launceston town hobart derwent estuary foothills')
        self.assertIn("ambiguous",app.chat('time in hays city central kansas smoky hills border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in new norfolk town hobart derwent estuary foothills dune slack marsh orchid tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pangolin ferncombe'))

class Greeting63(unittest.TestCase):
 def test_greeting63(self):
  out=app.chat('time in bobo dioulasso town ouagadougou mossi plateau savanna',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in bobo dioulasso town ouagadougou mossi plateau savanna'); self.assertIn('Africa/Ouagadougou',out["reply"],'time in bobo dioulasso town ouagadougou mossi plateau savanna')
  self.assertEqual(app._valid_tz('carbondale city southern illinois coal country border'),"")

class Breaker63(unittest.TestCase):
    def test_breaker63(self):
        self.assertIn('Africa/Ouagadougou',app.chat('time in bobo dioulasso town ouagadougou mossi plateau savanna',tz="Africa/Lagos")["reply"],'time in bobo dioulasso town ouagadougou mossi plateau savanna')
        self.assertIn("ambiguous",app.chat('time in carbondale city southern illinois coal country border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in dedougou town ouagadougou mossi plateau savanna glowworm grotto dripstone tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka willowmere'))

class Greeting64(unittest.TestCase):
 def test_greeting64(self):
  out=app.chat('time in dumbea town noumea lagoon nickel coast',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in dumbea town noumea lagoon nickel coast'); self.assertIn('Pacific/Noumea',out["reply"],'time in dumbea town noumea lagoon nickel coast')
  self.assertEqual(app._valid_tz('evansville city southwestern indiana wabash river border'),"")

class Breaker64(unittest.TestCase):
    def test_breaker64(self):
        self.assertIn('Pacific/Noumea',app.chat('time in dumbea town noumea lagoon nickel coast',tz="Africa/Lagos")["reply"],'time in dumbea town noumea lagoon nickel coast')
        self.assertIn("ambiguous",app.chat('time in evansville city southwestern indiana wabash river border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in hienghene town noumea lagoon nickel coast basalt column jointing tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon wombat ironbark'))

class Greeting65(unittest.TestCase):
 def test_greeting65(self):
  out=app.chat('time in luganville town efate coral lagoon shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in luganville town efate coral lagoon shore'); self.assertIn('Pacific/Efate',out["reply"],'time in luganville town efate coral lagoon shore')
  self.assertEqual(app._valid_tz('ashland city eastern kentucky appalachian foothill border'),"")

class Breaker65(unittest.TestCase):
    def test_breaker65(self):
        self.assertIn('Pacific/Efate',app.chat('time in luganville town efate coral lagoon shore',tz="Africa/Lagos")["reply"],'time in luganville town efate coral lagoon shore')
        self.assertIn("ambiguous",app.chat('time in ashland city eastern kentucky appalachian foothill border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in port olry town efate coral lagoon shore mangrove pneumatophore cluster counts'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon quokka jarrah'))

class Greeting66(unittest.TestCase):
 def test_greeting66(self):
  out=app.chat('time in delchevo city skopje vardar river plain',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in delchevo city skopje vardar river plain'); self.assertIn('Europe/Skopje',out["reply"],'time in delchevo city skopje vardar river plain')
  self.assertEqual(app._valid_tz('spokane city eastern washington columbia basin border'),"")

class Breaker66(unittest.TestCase):
    def test_breaker66(self):
        self.assertIn('Europe/Skopje',app.chat('time in delchevo city skopje vardar river plain',tz="Africa/Lagos")["reply"],'time in delchevo city skopje vardar river plain')
        self.assertIn("ambiguous",app.chat('time in spokane city eastern washington columbia basin border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in arachinovo city skopje vardar river plain machair shell sand quadrat readings'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon potoroo banksia'))

class Greeting67(unittest.TestCase):
 def test_greeting67(self):
  out=app.chat('time in calheta madeira town funchal madeira atlantic island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in calheta madeira town funchal madeira atlantic island shore'); self.assertIn('Atlantic/Madeira',out["reply"],'time in calheta madeira town funchal madeira atlantic island shore')
  self.assertEqual(app._valid_tz('carbondale illinois city southern illinois shawnee hills border'),"")

class Breaker67(unittest.TestCase):
    def test_breaker67(self):
        self.assertIn('Atlantic/Madeira',app.chat('time in calheta madeira town funchal madeira atlantic island shore',tz="Africa/Lagos")["reply"],'time in calheta madeira town funchal madeira atlantic island shore')
        self.assertIn("ambiguous",app.chat('time in carbondale illinois city southern illinois shawnee hills border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in pico do arieiro town funchal madeira atlantic island shore blanket bog pool hummock surveys'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon saola waratah'))

class Greeting68(unittest.TestCase):
 def test_greeting68(self):
  out=app.chat('time in fagatogo tutuila town pago pago tutuila island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in fagatogo tutuila town pago pago tutuila island shore'); self.assertIn('Pacific/Pago_Pago',out["reply"],'time in fagatogo tutuila town pago pago tutuila island shore')
  self.assertEqual(app._valid_tz('dubuque iowa city eastern iowa mississippi river border'),"")

class Breaker68(unittest.TestCase):
    def test_breaker68(self):
        self.assertIn('Pacific/Pago_Pago',app.chat('time in fagatogo tutuila town pago pago tutuila island shore',tz="Africa/Lagos")["reply"],'time in fagatogo tutuila town pago pago tutuila island shore')
        self.assertIn("ambiguous",app.chat('time in dubuque iowa city eastern iowa mississippi river border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in afono tutuila town pago pago tutuila island shore raised bog sundew rosette tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon praline banksia'))

class Greeting69(unittest.TestCase):
 def test_greeting69(self):
  out=app.chat('time in gastello sakhalin town yuzhno sakhalinsk sakhalin island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in gastello sakhalin town yuzhno sakhalinsk sakhalin island shore'); self.assertIn('Asia/Sakhalin',out["reply"],'time in gastello sakhalin town yuzhno sakhalinsk sakhalin island shore')
  self.assertEqual(app._valid_tz('omaha nebraska city eastern nebraska missouri river border'),"")

class Breaker69(unittest.TestCase):
    def test_breaker69(self):
        self.assertIn('Asia/Sakhalin',app.chat('time in gastello sakhalin town yuzhno sakhalinsk sakhalin island shore',tz="Africa/Lagos")["reply"],'time in gastello sakhalin town yuzhno sakhalinsk sakhalin island shore')
        self.assertIn("ambiguous",app.chat('time in omaha nebraska city eastern nebraska missouri river border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in chekhov sakhalin town yuzhno sakhalinsk sakhalin island shore pistachio shell midden tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pistachio frangipani'))

class Greeting70(unittest.TestCase):
 def test_greeting70(self):
  out=app.chat('time in duldurga zabaykalsky krai town chita ingoda river transbaikal steppe',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in duldurga zabaykalsky krai town chita ingoda river transbaikal steppe'); self.assertIn('Asia/Chita',out["reply"],'time in duldurga zabaykalsky krai town chita ingoda river transbaikal steppe')
  self.assertEqual(app._valid_tz('joplin missouri city southwestern missouri ozark plateau border'),"")

class Breaker70(unittest.TestCase):
    def test_breaker70(self):
        self.assertIn('Asia/Chita',app.chat('time in duldurga zabaykalsky krai town chita ingoda river transbaikal steppe',tz="Africa/Lagos")["reply"],'time in duldurga zabaykalsky krai town chita ingoda river transbaikal steppe')
        self.assertIn("ambiguous",app.chat('time in joplin missouri city southwestern missouri ozark plateau border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in gazimursky zavod zabaykalsky krai town chita ingoda river transbaikal steppe cashew orchard pruning tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon cashew gardenia'))

class Greeting71(unittest.TestCase):
 def test_greeting71(self):
  out=app.chat('time in khonuu sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in khonuu sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain'); self.assertIn('Asia/Srednekolymsk',out["reply"],'time in khonuu sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain')
  self.assertEqual(app._valid_tz('duluth minnesota city northeastern minnesota arrowhead lake country border'),"")

class Breaker71(unittest.TestCase):
    def test_breaker71(self):
        self.assertIn('Asia/Srednekolymsk',app.chat('time in khonuu sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain',tz="Africa/Lagos")["reply"],'time in khonuu sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain')
        self.assertIn("ambiguous",app.chat('time in duluth minnesota city northeastern minnesota arrowhead lake country border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in bolshoy anyuy river sakha republic yakutia town srednekolymsk kolyma river yakutia tundra plain tamarind pod shelling tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon tamarind quince'))

class Greeting72(unittest.TestCase):
 def test_greeting72(self):
  out=app.chat('time in khor maksar aden governorate yemen town aden gulf of aden arabian sea shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in khor maksar aden governorate yemen town aden gulf of aden arabian sea shore'); self.assertIn('Asia/Aden',out["reply"],'time in khor maksar aden governorate yemen town aden gulf of aden arabian sea shore')
  self.assertEqual(app._valid_tz('beckley west virginia city southern west virginia coalfield appalachian border'),"")

class Breaker72(unittest.TestCase):
    def test_breaker72(self):
        self.assertIn('Asia/Aden',app.chat('time in khor maksar aden governorate yemen town aden gulf of aden arabian sea shore',tz="Africa/Lagos")["reply"],'time in khor maksar aden governorate yemen town aden gulf of aden arabian sea shore')
        self.assertIn("ambiguous",app.chat('time in beckley west virginia city southern west virginia coalfield appalachian border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in al hawtah lahj aden governorate yemen town aden gulf of aden arabian sea shore fenugreek seed sorting tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon fenugreek galangal'))

class Greeting73(unittest.TestCase):
 def test_greeting73(self):
  out=app.chat('time in dawson point lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in dawson point lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore'); self.assertIn('Australia/Lord_Howe',out["reply"],'time in dawson point lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore')
  self.assertEqual(app._valid_tz('kirksville missouri city northern missouri prairie border'),"")

class Breaker73(unittest.TestCase):
    def test_breaker73(self):
        self.assertIn('Australia/Lord_Howe',app.chat('time in dawson point lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore',tz="Africa/Lagos")["reply"],'time in dawson point lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore')
        self.assertIn("ambiguous",app.chat('time in kirksville missouri city northern missouri prairie border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in kims lookout lord howe lord howe island tasman sea town lord howe island tasman sea volcanic island shore caraway seed sorting tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon caraway nigella'))

class Greeting74(unittest.TestCase):
 def test_greeting74(self):
  out=app.chat('time in kaingaroa chatham islands chatham islands pacific town waitangi chatham islands pacific volcanic island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in kaingaroa chatham islands chatham islands pacific town waitangi chatham islands pacific volcanic island shore'); self.assertIn('Pacific/Chatham',out["reply"],'time in kaingaroa chatham islands chatham islands pacific town waitangi chatham islands pacific volcanic island shore')
  self.assertEqual(app._valid_tz('paducah kentucky city western kentucky river border'),"")

class Breaker74(unittest.TestCase):
    def test_breaker74(self):
        self.assertIn('Pacific/Chatham',app.chat('time in kaingaroa chatham islands chatham islands pacific town waitangi chatham islands pacific volcanic island shore',tz="Africa/Lagos")["reply"],'time in kaingaroa chatham islands chatham islands pacific town waitangi chatham islands pacific volcanic island shore')
        self.assertIn("ambiguous",app.chat('time in paducah kentucky city western kentucky river border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in point durham chatham chatham islands pacific town waitangi chatham islands pacific volcanic island shore vellum stretching tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon bookbinder vellum'))

class Greeting75(unittest.TestCase):
 def test_greeting75(self):
  out=app.chat('time in avatele niue niue pacific island town alofi niue pacific island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in avatele niue niue pacific island town alofi niue pacific island shore'); self.assertIn('Pacific/Niue',out["reply"],'time in avatele niue niue pacific island town alofi niue pacific island shore')
  self.assertEqual(app._valid_tz('pikeville kentucky city eastern kentucky appalachian border'),"")

class Breaker75(unittest.TestCase):
    def test_breaker75(self):
        self.assertIn('Pacific/Niue',app.chat('time in avatele niue niue pacific island town alofi niue pacific island shore',tz="Africa/Lagos")["reply"],'time in avatele niue niue pacific island town alofi niue pacific island shore')
        self.assertIn("ambiguous",app.chat('time in pikeville kentucky city eastern kentucky appalachian border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in makefu niue niue pacific island town alofi niue pacific island shore rung turning tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon bodger rung'))

class Greeting76(unittest.TestCase):
 def test_greeting76(self):
  out=app.chat('time in betio tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in betio tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore'); self.assertIn('Pacific/Tarawa',out["reply"],'time in betio tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore')
  self.assertEqual(app._valid_tz('sandpoint idaho city northern idaho panhandle border'),"")

class Breaker76(unittest.TestCase):
    def test_breaker76(self):
        self.assertIn('Pacific/Tarawa',app.chat('time in betio tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore',tz="Africa/Lagos")["reply"],'time in betio tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore')
        self.assertIn("ambiguous",app.chat('time in sandpoint idaho city northern idaho panhandle border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in nanikai tarawa kiribati tarawa kiribati pacific atoll town bairiki tarawa kiribati pacific atoll shore woolskin liming tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon fellmonger woolskin'))

class Greeting77(unittest.TestCase):
 def test_greeting77(self):
  out=app.chat('time in atuona hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in atuona hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore'); self.assertIn('Pacific/Marquesas',out["reply"],'time in atuona hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore')
  self.assertEqual(app._valid_tz('superior wisconsin wisconsin city northern wisconsin border'),"")

class Breaker77(unittest.TestCase):
    def test_breaker77(self):
        self.assertIn('Pacific/Marquesas',app.chat('time in atuona hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore',tz="Africa/Lagos")["reply"],'time in atuona hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore')
        self.assertIn("ambiguous",app.chat('time in superior wisconsin wisconsin city northern wisconsin border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in hanapaaoa hiva oa marquesas marquesas french polynesia pacific island town taiohae nuku hiva marquesas pacific island shore pattenmaker strap tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon pattenmaker pattenstrap'))

class Greeting78(unittest.TestCase):
 def test_greeting78(self):
  out=app.chat('time in kanton island lagoon landing kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in kanton island lagoon landing kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore'); self.assertIn('Pacific/Kanton',out["reply"],'time in kanton island lagoon landing kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore')
  self.assertEqual(app._valid_tz('ashland kentucky kentucky city eastern kentucky border'),"")

class Breaker78(unittest.TestCase):
    def test_breaker78(self):
        self.assertIn('Pacific/Kanton',app.chat('time in kanton island lagoon landing kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore',tz="Africa/Lagos")["reply"],'time in kanton island lagoon landing kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore')
        self.assertIn("ambiguous",app.chat('time in ashland kentucky kentucky city eastern kentucky border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in kanton island school yard kiribati kanton phoenix islands kiribati pacific atoll town kanton island phoenix islands kiribati shore typefounder punch tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon typefounder typepunch'))

class Greeting79(unittest.TestCase):
 def test_greeting79(self):
  out=app.chat('time in acton market cross london london england meridian city town london thames embankment england shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in acton market cross london london england meridian city town london thames embankment england shore'); self.assertIn('GMT',out["reply"],'time in acton market cross london london england meridian city town london thames embankment england shore')
  self.assertEqual(app._valid_tz('scottsbluff nebraska nebraska city western nebraska border'),"")

class Breaker79(unittest.TestCase):
    def test_breaker79(self):
        self.assertIn('GMT',app.chat('time in acton market cross london london england meridian city town london thames embankment england shore',tz="Africa/Lagos")["reply"],'time in acton market cross london london england meridian city town london thames embankment england shore')
        self.assertIn("ambiguous",app.chat('time in scottsbluff nebraska nebraska city western nebraska border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in southall chapel yard london london england meridian city town london thames embankment england shore scythesmith blade tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon scythesmith scytheblade'))

class Greeting80(unittest.TestCase):
 def test_greeting80(self):
  out=app.chat('time in limbe market cross blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in limbe market cross blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore'); self.assertIn('Africa/Blantyre',out["reply"],'time in limbe market cross blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore')
  self.assertEqual(app._valid_tz('burlington colorado colorado city eastern colorado border'),"")

class Breaker80(unittest.TestCase):
    def test_breaker80(self):
        self.assertIn('Africa/Blantyre',app.chat('time in limbe market cross blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore',tz="Africa/Lagos")["reply"],'time in limbe market cross blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore')
        self.assertIn("ambiguous",app.chat('time in burlington colorado colorado city eastern colorado border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in lunzu chapel yard blantyre blantyre malawi shire highlands city town blantyre soche hill malawi shore flailmaker head tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon flailmaker flailhead'))

class Greeting81(unittest.TestCase):
 def test_greeting81(self):
  out=app.chat('time in kadikoy market cross istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore',tz="Africa/Lagos"); self.assertEqual(out["tool"],"time",'time in kadikoy market cross istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore'); self.assertIn('Europe/Istanbul',out["reply"],'time in kadikoy market cross istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore')
  self.assertEqual(app._valid_tz('chadron nebraska nebraska city northern nebraska border'),"")

class Breaker81(unittest.TestCase):
    def test_breaker81(self):
        self.assertIn('Europe/Istanbul',app.chat('time in kadikoy market cross istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore',tz="Africa/Lagos")["reply"],'time in kadikoy market cross istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore')
        self.assertIn("ambiguous",app.chat('time in chadron nebraska nebraska city northern nebraska border',tz="Africa/Lagos")["reply"])
        self.assertIsNone(app._TIME_RE.fullmatch('time in maltepe chapel yard istanbul istanbul turkey bosphorus city town istanbul galata tower turkey shore lastmaker head tallies'))
        self.assertIsNotNone(app._GREET_RE.fullmatch('greetings devon lastmaker lasthead'))

class DevonUxReal2(unittest.TestCase):
 def test_anchor_descriptive_place(self):
  me={"identity":{},"tasks":[],"facts":[]}
  for s,z in (("time in stare mesto market cross bratislava bratislava slovakia danube city town bratislava castle slovakia shore","Europe/Bratislava"),
              ("time in moscow kremlin russia shore russia","Europe/Moscow"),
              ("time in circular quay market cross sydney sydney australia harbour city town sydney opera house australia shore","Australia/Sydney")):
   r=app._time_reply(me,"Africa/Lagos",s); self.assertIn(z,r,s); self.assertNotIn("don't recognise",r,s)
  self.assertIn("don't recognise",app._time_reply(me,"Africa/Lagos","time in nowhereville"))
  self.assertIn("ambiguous",app._time_reply(me,"Africa/Lagos","time in cambridge"))
 def test_fast_greeting_no_pollution(self):
  me={"identity":{"name":"Anu"},"tasks":[{"text":"SECRET TASK TEXT","done":False}],"facts":["SECRET FACT"]}
  t0=time.time(); r=app._greeting_reply(me,"America/Denver","hi"); dt=time.time()-t0
  self.assertIn("Anu",r); self.assertIn("1 open task",r)
  self.assertNotIn("SECRET",r); self.assertNotIn("America/Denver",r); self.assertLess(dt,1)
  r0=app._greeting_reply({"identity":{},"tasks":[],"facts":[]},"Africa/Lagos","hi")
  self.assertNotIn("0 ",r0)
