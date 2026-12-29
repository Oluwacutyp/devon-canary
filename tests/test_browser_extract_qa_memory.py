import os,sys,tempfile,unittest
os.environ["DEVON_MOCK"]="1"; os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
PAGE="""<html lang="en"><head><title>Widget Guide</title>
<meta name="description" content="How widgets work">
<meta name="viewport" content="width=device-width">
<link rel="canonical" href="https://example.com/widgets"></head><body>
<nav><a href="/home">Home nav junk</a> menu menu</nav>
<header>Site header junk</header>
<main><h1>Widget Guide</h1>
<p>Widgets <strong>spin</strong> fast and cost little to run daily.</p>
<h2>Steps</h2><ul><li>Install the widget</li><li>Run <code>widget go</code></li></ul>
<p>See <a href="/docs">the docs</a> and <a href="javascript:alert(1)">evil</a>.</p>
<blockquote>Widgets changed everything for small teams everywhere.</blockquote>
<table><tr><th>Name</th><th>Price</th></tr><tr><td>Mini</td><td>5</td></tr></table>
<p>"""+" ".join(["Widgets reward careful setup and honest measurement always."]*8)+"""</p>
<img src="/w.png" alt="A widget"></main>
<footer>Copyright footer junk</footer></body></html>"""
class Extract(unittest.TestCase):
 def test_markdown_structure_boilerplate(self):
  md=app._page_markdown("https://example.com/widgets",PAGE)
  self.assertIn("# Widget Guide",md); self.assertIn("## Steps",md)
  self.assertIn("- Install the widget",md); self.assertIn("**spin**",md)
  self.assertIn("[the docs](https://example.com/docs)",md)
  self.assertIn("| Name | Price |",md); self.assertIn("> Widgets changed",md)
  for junk in ("nav junk","header junk","footer junk","javascript:"):
   self.assertNotIn(junk,md)
 def test_markdown_dedupe_and_secret_redact(self):
  raw="<main><p>Same line here for dedupe testing purposes.</p>"*3+\
      "<p>api_key = sk-"+"A"*30+"</p></main>"
  md=app._page_markdown("https://example.com/",raw)
  self.assertEqual(md.count("Same line here"),1)
  self.assertNotIn("sk-"+"A"*30,md)
 def test_qa_pass_and_fail(self):
  page=app._parse_page("https://example.com/widgets",PAGE)
  qa=app._page_qa("https://example.com/widgets",PAGE,page,
                  app._page_markdown("https://example.com/widgets",PAGE))
  self.assertEqual(qa["basis"],"static-html-no-js")
  self.assertGreaterEqual(qa["score"],0.85,qa); self.assertEqual(qa["verdict"],"pass")
  bad="<html><body><h1>A</h1><h1>B</h1><img src=x><a href='http://x.example'>click here</a></body></html>"
  bp=app._parse_page("https://example.com/",bad)
  bqa=app._page_qa("https://example.com/",bad,bp,app._page_markdown("https://example.com/",bad))
  self.assertEqual(bqa["verdict"],"fail",bqa)
  ids={c["id"] for c in bqa["checks"] if not c["ok"]}
  self.assertTrue({"title","single_h1","img_alt","link_text","no_mixed_content"}<=ids,ids)
 def test_canon(self):
  self.assertEqual(app._canon_url("HTTPS://Example.COM/a?utm_source=x&b=1#frag"),
                   "https://example.com/a?b=1")
class Memory(unittest.TestCase):
 def test_remember_recall_forget(self):
  prof={"cookies":{},"history":[],"last":None}
  page={"url":"https://example.com/widgets?utm_source=x","title":"Widget Guide"}
  md=app._page_markdown(page["url"],PAGE)
  qa=app._page_qa(page["url"],PAGE,app._parse_page(page["url"],PAGE),md)
  r1=app._remember_page(prof,page,md,qa)
  self.assertTrue(r1["changed"]); self.assertEqual(r1["visits"],1)
  r2=app._remember_page(prof,page,md,qa)
  self.assertFalse(r2["changed"]); self.assertEqual(r2["visits"],2)
  self.assertEqual(len(prof["pages"]),1)
  r3=app._remember_page(prof,page,md+"\n\nNew paragraph arrived.",qa)
  self.assertTrue(r3["changed"]); self.assertEqual(r3["prev_hash"],r1["hash"])
  hits=app._recall_pages(prof,"spin")
  self.assertEqual(len(hits),1); self.assertIn("spin",hits[0]["snippet"])
  self.assertEqual(app._recall_pages(prof,"nonexistent-topic"),[])
  with self.assertRaises(ValueError): app._recall_pages(prof,"  ")
 def test_browser_action_forget_page(self):
  # seed a home directly, then forget via public action
  home=app.load_home(); scope="guest:testtoken1234567"; sess=app._signed_session(scope)
  me=app._me_of(home,scope); prof=app._browser_profile(me)
  prof["pages"]=[{"url":"https://example.com/widgets","title":"W","t":"t",
                  "hash":"h","markdown":"spin fast","words":2,"qa_score":1,"visits":1}]
  prof["history"]=[{"url":"https://example.com/widgets?utm_source=x","title":"W","t":"t"}]
  prof["last"]={"url":"https://example.com/widgets"}
  me["artifacts"]=[{"kind":"browser","content":"https://example.com/widgets\n\nbody"},
                   {"kind":"note","content":"keep me"}]
  app.save_home(home)
  out=app.browser_action("recall",session=sess,fields={"q":"spin"})
  self.assertEqual(len(out["hits"]),1)
  out=app.browser_action("forget_page",session=sess,
                         url="https://example.com/widgets#x")
  self.assertEqual(out["forgotten"],4); self.assertEqual(out["removed"],{"pages":1,"history":1,"artifacts":1,"last":1,"watches":0})
  home=app.load_home(); me=app._me_of(home,scope); prof=app._browser_profile(me)
  self.assertEqual(prof["pages"],[]); self.assertEqual(prof["history"],[])
  self.assertIsNone(prof["last"])
  self.assertEqual([a["kind"] for a in me["artifacts"]],["note"])
 def test_health_and_meta(self):
  src=open(app.__file__).read()
  self.assertIn("markdown-extract-qa-page-memory-v2-splitsecret-diff-recall",src)
  self.assertEqual(app._TOOL_META["browser"],("read",{"url":str}))
if __name__=="__main__": unittest.main()
class Breaker(unittest.TestCase):
 def test_redos_linear(self):
  import time; t0=time.time()
  app._page_markdown("https://e.example/","<p>"*20000)
  app._page_markdown("https://e.example/","<main><p>"+"<a href='/x'>"*5000)
  self.assertLess(time.time()-t0,10)
 def test_secret_title_url_session(self):
  prof={"cookies":{},"history":[],"last":None}
  page={"url":"https://e.example/cb?access_token=TOKVAL123456789&x=1",
        "title":"T sk-"+"C"*30}
  app._remember_page(prof,page,"hello spin",{"score":1})
  row=prof["pages"][0]
  self.assertNotIn("TOKVAL",row["url"]); self.assertNotIn("sk-"+"C"*30,row["title"])
  self.assertEqual(app._recall_pages(prof,"TOKVAL123456789"),[])
  md=app._page_markdown("https://e.example/",
   "<main><p>go <a href='/cb?session=TOKVAL123456789'>there now</a> please today</p></main>")
  self.assertNotIn("TOKVAL",md)
  md2=app._page_markdown("https://e.example/",
   "<main><p>sk-<span>"+"A"*30+"</span></p></main>")
  self.assertNotIn("A"*30,md2)
 def test_qa_hard_fails_gaming(self):
  raw=('<html lang="xx-invalid"><head><title>T</title>'
   '<meta name="description" content="x">'
   '<meta name="viewport" content="x"></head><body><main><h1>T</h1>'
   '<p style="display:none">'+"filler words here "*30+'</p>'
   '<img src="http://evil.example/x.png" alt=" ">'
   '<script src="http://evil.example/x.js"></script>'
   '<a href="/a">click here!</a>'
   '<form action="http://evil.example/login"><input type=password></form>'
   '</main></body></html>')
  page=app._parse_page("https://e.example/",raw)
  qa=app._page_qa("https://e.example/",raw,page,app._page_markdown("https://e.example/",raw))
  self.assertEqual(qa["verdict"],"fail",qa)
  self.assertTrue({"no_password_form","no_mixed_content","extract_substance"}<=set(qa["hard_fails"]),qa)
 def test_articles_and_bare_text(self):
  raw="<body>"+"".join(f"<article><h2>Art{i}</h2><p>"+"word "*30+"</p></article>" for i in range(5))+"</body>"
  md=app._page_markdown("https://e.example/",raw)
  for i in range(5): self.assertIn(f"Art{i}",md)
  md2=app._page_markdown("https://e.example/",
   "<main>INTRO text here<p>para one is here</p>MIDDLE text<p>para two</p>TAIL text</main>")
  for t in ("INTRO","MIDDLE","TAIL"): self.assertIn(t,md2)
  md3=app._page_markdown("https://e.example/",
   "<main><!-- <p>comment junk</p> --><p>real content here today</p></main>")
  self.assertNotIn("comment junk",md3)
 def test_canon_variants_and_forget_validation(self):
  self.assertEqual(app._canon_url("https://www.example.com:443/widgets/?b=2&a=1"),
                   app._canon_url("https://example.com/widgets?a=1&b=2"))
  self.assertNotEqual(app._canon_url("https://e.example/?x=&y=1"),
                      app._canon_url("https://e.example/?y=1"))
  with self.assertRaises(ValueError): app._canon_url("javascript:alert(1)")
  with self.assertRaises(ValueError):
   app.browser_action("forget_page",session="x",url="")
 def test_dedupe_consecutive_only_and_md_escape(self):
  md=app._page_markdown("https://e.example/",
   "<main><ul><li>Yes</li><li>No</li><li>Yes</li></ul>"
   "<p>[free money](https://evil.example/phish) claim here</p></main>")
  self.assertEqual(md.count("- Yes"),2)
  self.assertIn("\\[free money\\]",md)
 def test_lru(self):
  prof={"cookies":{},"history":[],"last":None,"pages":[
   {"url":f"https://e.example/{i}","title":"t","t":"","hash":"h",
    "markdown":"m","words":1,"qa_score":1,"visits":1} for i in range(50)]}
  app._remember_page(prof,{"url":"https://e.example/0","title":"t"},"m2",{"score":1})
  r=app._remember_page(prof,{"url":"https://e.example/new","title":"t"},"m",{"score":1})
  urls=[x["url"] for x in prof["pages"]]
  self.assertIn("https://e.example/0",urls); self.assertEqual(len(urls),50)
  self.assertEqual(r["evicted"],1)
class Breaker2(unittest.TestCase):
 def test_parse_page_linear_redacted(self):
  import time; t0=time.time()
  app._parse_page("https://e.example/","<a href='/x'>"*3000)
  app._parse_page("https://e.example/","<form>"*3000)
  self.assertLess(time.time()-t0,10)
  raw=('<html><head><title>T sk-'+"D"*30+'</title></head><body>'
       '<!-- <title>Fake</title> --><a href="/cb?access_token=TOKVAL123456">go</a>'
       '<form action="/login?token=TOKVAL123456"><input name=pw type=password></form>'
       '</body></html>')
  page=app._parse_page("https://e.example/?access_token=TOKVAL123456",raw)
  self.assertNotIn("TOKVAL",str(page)); self.assertNotIn("sk-"+"D"*30,str(page))
  self.assertTrue(page["forms"][0]["has_password"])
 def test_nested_dos(self):
  import time; t0=time.time()
  app._page_extract("https://e.example/","<a href='/x'>"*2000+"</a>"*2000)
  app._page_extract("https://e.example/","<table>"+"<td>"*1000+"</td>"*1000)
  self.assertLess(time.time()-t0,10)
 def test_sensitive_params_and_forget(self):
  for k in ("auth_token","jwt","id_token","sessionid","client_secret","refresh_token","code"):
   self.assertNotIn("TOKVAL",app._canon_url(f"https://e.example/x?{k}=TOKVAL123456"),k)
  md=app._page_markdown("https://e.example/",
   "<main><p><a href='/cb?auth_token=TOKVAL123456'>go there</a> now please</p></main>")
  self.assertNotIn("TOKVAL",md)
 def test_cookie_host_scope(self):
  prof={"cookies":{},"history":[],"last":None}
  app._store_cookies(prof,"https://a.example/x",{"session":"s1"})
  self.assertEqual(app._cookies_for(prof,"https://a.example/y"),{"session":"s1"})
  self.assertEqual(app._cookies_for(prof,"https://b.example/"),{})
  legacy={"cookies":{"session":"old"},"history":[],"last":None}
  self.assertEqual(app._cookies_for(legacy,"https://a.example/"),{})
 def test_skip_stack_void_hidden(self):
  md=app._page_markdown("https://e.example/",
   "<nav><wbr>junk</nav><main><p>real content here today now</p></main>")
  self.assertIn("real content",md); self.assertNotIn("junk",md)
  md2=app._page_markdown("https://e.example/",
   "<main><div hidden></span>SECRETWORD</div><p>visible text here</p></main>")
  self.assertNotIn("SECRETWORD",md2)
  md3=app._page_markdown("https://e.example/",
   '<main><p style="opacity:0">'+"filler "*45+"</p><p>short</p></main>")
  self.assertNotIn("filler",md3)
 def test_canon_ipv6_port(self):
  c=app._canon_url("https://[2606:4700:4700::1111]/x")
  self.assertEqual(app._canon_url(c),c)
  self.assertNotEqual(app._canon_url("https://e.example:80/x"),
                      app._canon_url("https://e.example/x"))
  self.assertEqual(app._clean_href("https://e.example/","https://e.example:99999/x"),"")
  qa=app._page_qa("https://e.example/",
   '<html lang="en"><head><title>T</title><link rel="canonical" href="https://e.example:99999/x"></head><body><main><h1>T</h1><p>'+"word "*45+"</p></main></body></html>",
   {"title":"T","links":[],"forms":[]},"word "*45)
  self.assertIn("checks",qa)
 def test_omitted_end_tags(self):
  md=app._page_markdown("https://e.example/",
   "<main><ul><li>one<li>two<li>three</ul><h1>Title<p>body text here</main>")
  self.assertIn("- one",md); self.assertIn("- two",md); self.assertIn("# Title",md)
 def test_md_injection(self):
  md=app._page_markdown("https://e.example/",
   "<main><p>&lt;script&gt;alert(1)&lt;/script&gt; text</p><p># FAKE heading</p></main>")
  self.assertNotIn("<script>",md); self.assertIn("\\# FAKE",md)
 def test_qa_mixed_case_template(self):
  raw=('<html lang="en"><head><title>T</title><template>'
       '<meta name="description" content="template desc words here now">'
       '</template></head><body><main><h1>T</h1><p>'+"word "*45+
       '</p><img src="HTTP://evil.example/x.png" alt="x"></main></body></html>')
  page=app._parse_page("https://e.example/",raw)
  qa=app._page_qa("https://e.example/",raw,page,app._page_markdown("https://e.example/",raw))
  self.assertIn("no_mixed_content",qa["hard_fails"],qa)
  self.assertNotIn("template desc",str(qa["meta"]))
class Breaker3(unittest.TestCase):
 def test_sensitive_more_and_semicolon(self):
  for k in ("pwd","pass","api-key","x-api-key","accessKey","otp_code","csrf","refresh","code_verifier"):
   self.assertNotIn("TOKVAL",app._canon_url(f"https://e.example/x?{k}=TOKVAL123456"),k)
  self.assertNotIn("TOKVAL",app._canon_url("https://e.example/x?a=1;access_token=TOKVAL123456"))
  self.assertNotIn("sk-"+"A"*30,app._canon_url("https://e.example/x?q=sk-"+"A"*30))
 def test_parse_desplit_title_fallback(self):
  page=app._parse_page("https://e.example/?access_token=TOKVAL123456",
   "<html><body><p>sk-<span>"+"C"*30+"</span></p></body></html>")
  self.assertNotIn("TOKVAL",str(page)); self.assertNotIn("C"*30,str(page))
 def test_stack_quadratic(self):
  import time; t0=time.time()
  app._page_extract("https://e.example/","<nav>"*8000+"</x>"*8000)
  app._page_extract("https://e.example/","<main>"*8000+"</article>"*8000)
  self.assertLess(time.time()-t0,10)
 def test_qa_skipped_subtree(self):
  raw=('<html lang="en"><head><title>T</title>'
   '<meta name="description" content="real description words here now">'
   '<meta name="viewport" content="width=device-width"></head><body>'
   '<nav><img src="http://evil.example/x.png" alt="x">'
   '<form><input type=password></form></nav>'
   '<main><h1>T</h1><p>'+" ".join(f"word{i}" for i in range(45))+
   '</p></main></body></html>')
  page=app._parse_page("https://e.example/",raw)
  qa=app._page_qa("https://e.example/",raw,page,app._page_markdown("https://e.example/",raw))
  self.assertEqual(qa["verdict"],"fail",qa)
  self.assertTrue({"no_mixed_content","no_password_form"}<=set(qa["hard_fails"]))
 def test_cookie_https_only_cap(self):
  prof={"cookies":{},"history":[],"last":None}
  app._store_cookies(prof,"https://a.example/",{f"k{i}":"v" for i in range(100)})
  self.assertEqual(len(app._cookies_for(prof,"https://a.example/")),50)
  self.assertEqual(app._cookies_for(prof,"http://a.example/"),{})
 def test_method_strip_any_password(self):
  page=app._parse_page("https://e.example/",
   '<form action="/go" method=" POST "><input name=q></form>'
   '<input type=password form=f>')
  self.assertEqual(page["forms"][0]["method"],"post")
  self.assertTrue(page["forms"][0]["has_password"])
class Breaker4(unittest.TestCase):
 def test_scheme_case_and_key_params(self):
  self.assertEqual(app._browser_guard(" HTTPS://93.184.216.34/x "),
                   "https://93.184.216.34/x")
  for k in ("access_key","signing_key","master-key"):
   self.assertNotIn("TOKVAL",app._canon_url(f"https://e.example/x?{k}=TOKVAL123456"),k)
  qa=app._page_qa("HTTPS://e.example/",
   '<html lang="en"><head><title>T</title></head><body><main><h1>T</h1><p>'
   +" ".join(f"w{i}" for i in range(45))+
   '</p><img src="http://evil.example/x.png" alt="x"></main></body></html>',
   {"title":"T","links":[],"forms":[]},"x")
  self.assertIn("no_mixed_content",qa["hard_fails"])
 def test_path_secret_and_github_pat_split(self):
  page=app._parse_page("https://e.example/sk-"+"A"*30,"<html><body>hi</body></html>")
  self.assertNotIn("A"*30,str(page))
  md=app._page_markdown("https://e.example/",
   "<main><p>github_pat_</p><p>"+"B"*30+"</p></main>")
  self.assertNotIn("B"*30,md)
  page2=app._parse_page("https://e.example/",
   '<form><input name="session=TOKVAL123456"></form>')
  self.assertNotIn("TOKVAL",str(page2))
class Breaker5(unittest.TestCase):
 def test_desplit_gt_and_form_kv_and_pct_path(self):
  md=app._page_markdown("https://e.example/",
   "<main><p>github_pat_&gt;"+"B"*30+"</p></main>")
  self.assertNotIn("B"*30,md)
  page=app._parse_page("https://e.example/",
   '<form><input name="session_id=TOKVAL123456"><input name="csrf_token=TOKVAL123456"></form>')
  self.assertNotIn("TOKVAL",str(page))
  self.assertNotIn("A"*30,app._canon_url("https://e.example/reset/sk-%20"+"A"*30+"/done"))
class Breaker6(unittest.TestCase):
 def test_bracket_form_and_legit_pct_path(self):
  page=app._parse_page("https://e.example/",
   '<form><input name="data[session_id]=TOKVAL123456">'
   '<input name="user[password]=TOKVAL123456"></form>')
  self.assertNotIn("TOKVAL",str(page))
  self.assertEqual(app._clean_href("https://e.example/","https://e.example/hello%20world"),
                   "https://e.example/hello%20world")
  self.assertEqual(app._canon_url("https://e.example/hello%20world"),
                   "https://e.example/hello%20world")
  self.assertNotIn("A"*30,app._canon_url("https://e.example/sk-%0A"+"A"*30))
  self.assertNotIn("B"*30,app._canon_url("https://e.example/github_pat_&GT;"+"B"*30))
class Breaker7(unittest.TestCase):
 def test_bracket_kv_text_lt_midbody(self):
  page=app._parse_page("https://e.example/",
   "<html><head><title>sk-&LT;"+"A"*30+"</title></head><body>"
   "<p>data[session_id]=TOKVAL123456 user[password]=TOKVAL123456</p></body></html>")
  self.assertNotIn("TOKVAL",str(page)); self.assertNotIn("A"*30,str(page))
  md=app._page_markdown("https://e.example/",
   "<main><p>data[session_id]=TOKVAL123456</p><p>sk-Ab3d&GT;"+"C"*24+"</p></main>")
  self.assertNotIn("TOKVAL",md); self.assertNotIn("C"*24,md)
  self.assertNotIn("D"*24,app._canon_url("https://e.example/sk-%250A"+"D"*24))
  self.assertNotIn("E"*24,app._canon_url("https://e.example/sk-Ab3d%0A"+"E"*24))
  self.assertEqual(app._clean_href("https://e.example/","https://e.example/sk-%20short"),
                   "https://e.example/sk-%20short")
class Breaker8(unittest.TestCase):
 def test_midbody_cap_multisplit_encoded(self):
  self.assertNotIn("C"*24,app._desplit_redact("sk-"+"B"*16+"&GT;"+"C"*24))
  self.assertNotIn("E"*24,app._desplit_redact("sk-Ab&GT;Cd&GT;"+"E"*24))
  self.assertNotIn("A"*30,app._canon_url("https://e.example/sk-%26gt;"+"A"*30))
  self.assertNotIn("A"*30,app._clean_href("https://e.example/","https://e.example/%73k-"+"A"*30))
  self.assertNotIn("A"*30,app._canon_url("https://e.example/sk-%250C"+"A"*30))
  self.assertNotIn("A"*30,app._canon_url("https://e.example/sk-%25250A"+"A"*30))
  page=app._parse_page("https://e.example/",
   "<html><body><p>sk-&amp;#60;"+"A"*30+"</p>"
   "<p>data[ session_id ]=TOKVAL123456</p></body></html>")
  self.assertNotIn("A"*30,str(page)); self.assertNotIn("TOKVAL",str(page))
  self.assertEqual(app._canon_url("https://e.example/sk-%20short"),
                   "https://e.example/sk-%20short")
class Breaker9(unittest.TestCase):
 def test_scanner_multisplit_encoded(self):
  self.assertNotIn("TAIL",app._desplit_redact("sk-"+"B"*65+" TAILMARKER99"))
  self.assertNotIn("FFFF",app._desplit_redact("sk-AAAA BBBB CCCC DDDD EEEE FFFF"))
  self.assertNotIn("TAIL",app._canon_url("https://e.example/%2573k-AAAA%20TAILMARKER99"))
  self.assertNotIn("TAIL",app._canon_url("https://e.example/sk-AAAA%26amp%3bgt%3bTAILMARKER99"))
  page=app._parse_page("https://e.example/",
   "<html><body><p>sk-&amp;#38;#62;"+"A"*30+"</p>"
   "<p>%5b token %5d = TOKVAL123456</p></body></html>")
  self.assertNotIn("A"*30,str(page)); self.assertNotIn("TOKVAL",str(page))
  import time; t0=time.time(); app._desplit_redact("a"*50000)
  self.assertLess(time.time()-t0,10)
  self.assertIn("sk-abc123",app._desplit_redact("sk-abc123 is a slug"))
class Breaker10(unittest.TestCase):
 def test_scanner_stop_encoded(self):
  self.assertIn("model guide",app._desplit_redact("the sk-12345678 model guide today"))
  self.assertNotIn("TAIL",app._desplit_redact("sk- TAILMARKER99AAAA"))
  self.assertNotIn("TAIL",app._desplit_redact("key %2573k-TAILMARKER99AAAA"))
  self.assertNotIn("TAIL",app._canon_url("https://e.example/x/%2573k-TAILMARKER99AAAA"))
  self.assertNotIn("VAL123",app._desplit_redact(r"\[ token \] = VAL123456"))
  self.assertNotIn("FFFF",app._desplit_redact("sk-AAAA BBBB CCCC DDDD EEEE FFFF"))
class Breaker12(unittest.TestCase):
 def test_bracket_entity_filler(self):
  self.assertNotIn("VAL123",app._desplit_redact("[ api_key ] = VAL123456"))
  self.assertNotIn("DDDD",app._desplit_redact("sk-AAAA&#32;BBBB&#32;CCCC&#32;DDDD"))
  self.assertNotIn("DDDD",app._desplit_redact("sk-AAAA;BBBB;CCCC;DDDD"))
  self.assertNotIn("TAIL",app._canon_url("https://e.example/sk-AAAA%26%2332;TAILMARKER99"))
class Danikkk3(unittest.TestCase):
 def test_split_secret_vs_prose(self):
  # lowercase multi-split chunks >4 now redacted, prose preserved
  r=app._desplit_redact("sk- abcdef ghijkl mnopqr and more words here")
  self.assertNotIn("abcdef",r); self.assertIn("more words",r)
  r=app._desplit_redact("sk- qwerty zxcvbn asdfgh done")
  self.assertNotIn("qwerty",r)
  self.assertIn("tool for the web",app._desplit_redact(
   "sk- is a tool for the web and teams everywhere"))
  self.assertIn("documentation examples",app._desplit_redact(
   "sk- documentation examples show placeholder values here"))
  self.assertIn("prefix values should rotate",app._desplit_redact(
   "sk- prefix values should rotate weekly please"))
  self.assertIn("lets you build",app._desplit_redact(
   "sk- lets you build apps fast today now"))
  # word-prefixed split secret; prose after secret preserved
  r=app._desplit_redact("sk- banana X9k2mQ7pL4zR8w tail words")
  self.assertNotIn("X9k2mQ",r)
  r=app._desplit_redact("sk- abcdefgh12345678 documentation follows")
  self.assertNotIn("abcdefgh12345678",r)
  self.assertIn("documentation follows",r)
  self.assertEqual(app._canon_url("https://e.example/sk-%20short"),
                   "https://e.example/sk-%20short")
  self.assertNotIn("TAIL",app._canon_url(
   "https://e.example/sk-AAAA%20TAILMARKER99"))
 def test_page_diff_and_recall_rank(self):
  prof={"pages":[]}
  page={"url":"https://example.com/a","title":"Alpha"}
  qa={"score":0.9}
  r1=app._remember_page(prof,page,"line one\nline two",qa)
  r2=app._remember_page(prof,page,"line one\nline three\nline four",qa)
  self.assertTrue(r2["changed"])
  self.assertEqual(r2["diff"]["added"],2)
  self.assertEqual(r2["diff"]["removed"],1)
  self.assertIn("line three",r2["diff"]["added_sample"][0])
  prof2={"pages":[
   {"url":"https://e.example/1","title":"One","markdown":"widget spin",
    "hash":"a"*64,"visits":1,"t":"t"},
   {"url":"https://e.example/2","title":"Two",
    "markdown":"widget widget spin spin spin","hash":"b"*64,
    "visits":2,"t":"t"},
   {"url":"https://e.example/3","title":"Three","markdown":"widget only",
    "hash":"c"*64,"visits":1,"t":"t"}]}
  hits=app._recall_pages(prof2,"widget spin")
  self.assertEqual([h["url"] for h in hits],
                   ["https://e.example/2","https://e.example/1"])
 def test_status_v2(self):
  self.assertIn("v2-splitsecret",app.browser_status()["extract_qa_memory"])
class Danikkk3Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["sk- mavoki teluna sorima kavito end",
            "sk- banana orange X9k2mQ7pL4zR8wN3 end",
            "sk- the abcdef ghijkl mnopqr end",
            "sk-abcdef#ghijkl#mnopqr end",
            "sk- abcdef ghijkl. mnopqr stuvwx end",
            "s k - abcdef ghijkl mnopqr end",
            "hf_ abcdef ghijkl mnopqr end",
            "sk- abcde fghij klmno end"]:
   r=app._desplit_redact(s)
   self.assertNotIn("abcdef",r,s); self.assertNotIn("mavoki",r,s)
  r=app._desplit_redact(
   "sk- abcdef ghijkl mnopqr banana X9k2mQ7pL4zR8wN3 end")
  self.assertNotIn("X9k2mQ",r)
 def test_breaker_prose(self):
  for s,keep in [
   ("sk- soft warm rain falls over hills today","soft warm rain"),
   ("sk- London Paris Berlin Madrid Rome today","London Paris"),
   ("sk- strengths scratching stretches today","strengths"),
   ("sk- rhythm glyphs crypts myths today","rhythm"),
   ("sk- well-known state-of-the-art design guide today","well-known"),
   ("the disk- London Paris Berlin Madrid today","disk- London"),
   ]:
   self.assertIn(keep,app._desplit_redact(s),s)
 def test_diff_recall_breaker(self):
  prof={"pages":[]}; page={"url":"https://example.com/a","title":"A"}
  qa={"score":0.9}
  r1=app._remember_page(prof,page,"dup line\nother",qa)
  self.assertIn("diff",r1)
  r2=app._remember_page(prof,page,
   "dup line\ndup line\ndup line\nother\n"
   "key is sk- abcdef ghijkl mnopqr here",qa)
  self.assertEqual(r2["diff"]["added"],3)
  self.assertNotIn("abcdef",str(r2["diff"]))
  hits=app._recall_pages({"pages":[
   {"url":"https://e.example/1","title":"x","markdown":"catalog dogma",
    "hash":"a"*64},
   {"url":"https://e.example/2","title":"cat dog",
    "markdown":"cat dog art","hash":"b"*64}]},"cat dog")
  self.assertEqual([h["url"] for h in hits],["https://e.example/2"])
  self.assertEqual(app._recall_pages({"pages":[]},"go spin"),[])
class Danikkk4(unittest.TestCase):
 def test_dict_passphrase_split(self):
  for s in ["sk- banana orange purple silver golden end",
            "sk- banana orange purple silver is the key",
            "sk- banana-orange-purple-silver end",
            "sk- banana orange mavoki teluna end",
            "hf_ banana orange purple silver end",
            "sk- cat dog sun moon star earth end"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("orange",r,s)
 def test_dict_prose_preserved(self):
  for s,keep in [
   ("sk- documentation examples show placeholder values here","documentation examples"),
   ("sk- prefix values should rotate weekly please","prefix values"),
   ("sk- soft warm rain falls over hills today","soft warm rain"),
   ("sk- London Paris Berlin Madrid Rome today","London Paris"),
   ("sk- is a tool for the web and teams everywhere","tool for the web"),
   ("sk- API SDK CLI documentation guide today","API SDK CLI")]:
   self.assertIn(keep,app._desplit_redact(s),s)
 def test_dict_split_surfaces(self):
  prof={"pages":[]}; page={"url":"https://example.com/a","title":"A"}
  app._remember_page(prof,page,"plain line",{"score":1})
  r=app._remember_page(prof,page,
   "plain line\nkey sk- banana orange purple silver here",{"score":1})
  self.assertNotIn("banana",str(r["diff"]))
  md=app._page_markdown("https://e.example/",
   "<main><p>sk- banana orange purple silver golden</p></main>")
  self.assertNotIn("banana",md)
  self.assertIn("v3-dictsplit",app.browser_status()["extract_qa_memory"])
class Danikkk4Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["sk- Banana Orange Purple Silver Golden end",
            "sk- BANANA ORANGE PURPLE SILVER end",
            "sk- BananaOrangePurpleSilver end",
            "sk- banana orange the purple silver golden end",
            "sk- the banana orange purple silver golden end",
            "sk- banana@orange@purple@silver end",
            "sk- banana%40orange%40purple%40silver end",
            "sk- sun moon star earth is the key",
            "sk- banana-orange-purple is the key"]:
   r=app._desplit_redact(s)
   self.assertNotIn("anana",r,s); self.assertNotIn("sun moon",r,s)
 def test_breaker_prose_still(self):
  for s,keep in [
   ("sk- London Paris Berlin Madrid Rome today","London Paris"),
   ("sk- documentation examples show placeholder values here","documentation"),
   ("sk- is a tool for the web and teams everywhere","tool for the web"),
   ("sk- rhythm glyphs crypts myths today","rhythm")]:
   self.assertIn(keep,app._desplit_redact(s),s)
class Danikkk5(unittest.TestCase):
 def test_context_passphrase_no_prefix(self):
  for s in ["the secret is banana orange purple silver",
            "api key banana orange purple silver",
            "the password banana orange purple silver",
            "credential is banana runs orange purple silver",
            "banana orange purple silver is my password",
            "banana runs orange purple silver is the passphrase",
            "use banana-orange-purple-silver as password",
            '"banana orange purple silver" is the passphrase',
            "token: banana orange purple silver"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("orange",r,s)
 def test_verb_bridged_after_prefix(self):
  for s in ["sk- banana runs orange purple silver end",
            "sk- cat runs dog sun moon end",
            "sk- banana orange runs purple silver end"]:
   self.assertNotIn("banana",app._desplit_redact(s),s)
   self.assertNotIn("cat runs",app._desplit_redact(s),s)
 def test_list_category_preserved(self):
  for s,keep in [
   ("sk- home product company support contact","home product"),
   ("sk- home, product, company, support, contact","home, product"),
   ("sk- summer, winter, autumn, spring, morning","summer, winter"),
   ("sk- team builds product users daily","team builds"),
   ("sk- soft warm rain falls over hills today","soft warm rain"),
   ("banana orange purple silver golden today","banana orange"),
   ("secret sauce recipe for dinner tonight","secret sauce"),
   ("token economy grows with users daily","token economy"),
   ("categories: billing support sales engineering","billing support")]:
   self.assertIn(keep,app._desplit_redact(s),s)
 def test_context_surfaces_and_status(self):
  md=app._page_markdown("https://e.example/",
   "<main><p>the secret is banana orange purple silver</p></main>")
  self.assertNotIn("banana",md)
  self.assertIn("v5-bare-comma-heading-dict",
                app.browser_status()["extract_qa_memory"])
class Danikkk5Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["password for the wifi is banana orange purple silver",
   "secret reset to banana orange purple silver",
   "seed phrase is banana orange purple silver",
   "secret is the banana orange purple silver",
   "secret is correct horse battery staple",
   "secret is red blue green yellow",
   "secret is bananas oranges purples silvers",
   "secret is cat dog sun moon",
   "secret is banana-orange purple silver",
   "BananaOrangePurpleSilver is my password",
   "secret is banana and orange and purple and silver",
   "secret is banana ran orange purple silver",
   "banana orange purple silver are my passwords",
   "banana orange purple silver is my api key",
   "use banana orange purple silver for my password",
   "sk- banana orange purple runs silver golden end"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("Banana",r,s)
   self.assertNotIn("correct horse",r,s); self.assertNotIn("red blue",r,s)
 def test_breaker_fp(self):
  for s,keep in [
   ("password security guide for users daily","security guide"),
   ("Password Summer Winter Autumn Spring","Summer Winter"),
   ("password home, company, daily, weekly","home, company"),
   ("secret is simple daily value for users","simple daily"),
   ("banana orange purple silver is the secret sauce","banana orange"),
   ("banana orange purple silver is the token economy","banana orange")]:
   self.assertIn(keep,app._desplit_redact(s),s)
class Danikkk6(unittest.TestCase):
 def test_bare_whole_line_and_quoted(self):
  for s in ["banana orange purple silver golden",
            "correct horse battery staple",
            "banana, orange, purple, silver",
            "banana-orange-purple-silver",
            "- banana orange purple silver",
            'note "banana orange purple silver" end',
            "velvet harbor lantern meadow",
            "intro line\nbanana orange purple silver\noutro"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("correct horse",r,s)
   self.assertNotIn("lantern",r,s)
 def test_comma_category_context(self):
  for s in ["secret is banana, orange, purple, silver",
            "token: banana, orange, purple, silver",
            "api key banana, orange, purple, silver",
            "sk- banana, orange, purple, silver",
            "password is home, product, company, support",
            "secret is home product company support"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("home",r,s)
 def test_heading_not_partial(self):
  for s,keep in [("api key: security guide for users daily","security guide"),
                 ("secret: summer, winter, autumn, spring","summer, winter"),
                 ("password: security guide for users","security guide"),
                 ("token: security guide daily users","security guide")]:
   self.assertIn(keep,app._desplit_redact(s),s)
 def test_dictionary_widened_unknown(self):
  for s in ["secret is quokka wombat platypus echidna",
            "secret is cobalt marble willow falcon",
            "secret is banana orange zorblax purple silver",
            "secret is banana orange purple zorblax"]:
   r=app._desplit_redact(s)
   self.assertNotIn("quokka",r,s); self.assertNotIn("cobalt",r,s)
   self.assertNotIn("banana",r,s)
 def test_legit_preserved(self):
  for s,keep in [
   ("banana orange purple silver golden today","banana orange"),
   ("Banana Orange Purple Silver","Banana Orange"),
   ("summer, winter, autumn, spring are seasons","summer, winter"),
   ("summer winter autumn spring","summer winter"),
   ("the garden has roses, tulips, daisies, sunflowers","roses, tulips"),
   ("ingredients: flour, sugar, butter, eggs, milk","flour, sugar"),
   ("flour sugar butter eggs","flour sugar"),
   ("colors are red, blue, green, yellow","red, blue"),
   ("sk- home product company support contact","home product"),
   ("sk- summer, winter, autumn, spring, morning","summer, winter"),
   ("password security guide for users daily","security guide"),
   ("secret is simple daily value for users","simple daily")]:
   self.assertIn(keep,app._desplit_redact(s),s)
 def test_surfaces_status(self):
  md=app._page_markdown("https://e.example/",
   "<main><p>secret is banana, orange, purple, silver</p>"
   "<p>banana orange purple silver</p></main>")
  self.assertNotIn("banana",md)
  self.assertIn("v5-bare-comma-heading-dict",
                app.browser_status()["extract_qa_memory"])
  prof={"cookies":{},"history":[],"last":None}
  app._remember_page(prof,{"url":"https://e.example/x",
   "title":"banana orange purple silver"},
   "secret is banana, orange, purple, silver",{"score":1})
  self.assertNotIn("banana",prof["pages"][0]["title"])
  hits=app._recall_pages(prof,"secret")
  self.assertTrue(hits); self.assertNotIn("banana",hits[0]["snippet"])
class Danikkk6Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["banana; orange; purple; silver",
            "banana: orange: purple: silver",
            "banana_orange_purple_silver",
            "banana.orange.purple.silver",
            "banana+orange+purple+silver",
            "(banana orange purple silver)",
            "1. banana orange purple silver",
            "# banana orange purple silver",
            "banana orange purple silver,",
            "banana orange purple silver 42",
            "**banana orange purple silver**",
            "'banana orange purple silver'",
            "\u201cbanana orange purple silver\u201d",
            'note "banana; orange; purple; silver" end',
            "banana orange purple silver golden velvet harbor lantern meadow",
            "cat dog sun moon star",
            "zorblax orange purple silver",
            "secret is abandon ability able above absent absorb",
            "secret is legal winner thank year wave sausage worth useful",
            "secret is summer winter banana orange purple silver",
            "secret is security guide banana orange purple silver",
            "api key: security guide banana orange purple silver",
            "password for the wifi network at home is banana orange purple silver",
            "password will be banana orange purple silver",
            "password hint: banana orange purple silver",
            "login code is banana orange purple silver",
            "pin is banana orange purple silver",
            "mnemonic is banana orange purple silver",
            "seed words are banana orange purple silver",
            "banana orange purple silver = password",
            "banana orange purple silver is my mnemonic",
            "secret is banana gallops orange purple silver",
            "secret is banana the orange purple silver",
            "sk- banana runs quickly orange purple silver end",
            "secret is zorblax banana orange purple silver",
            "sk- banana orange purple silver golden velvet harbor lantern meadow end",
            "secret is banana orange purple silv3r",
            "secret is banana orange purple 42silver",
            "[banana orange purple silver](https://e.example/x)"]:
   r=app._desplit_redact(s)
   self.assertNotIn("banana",r,s); self.assertNotIn("abandon",r,s)
   self.assertNotIn("legal winner",r,s); self.assertNotIn("zorblax",r,s)
 def test_breaker_surfaces(self):
  md=app._page_markdown("https://e.example/",
   "<main><h1>banana orange purple silver</h1>"
   "<p><a href='/x'>banana orange purple silver</a></p>"
   "<p><strong>banana orange purple silver</strong></p>"
   "<img src='/i.png' alt='banana orange purple silver'></main>")
  self.assertNotIn("banana",md)
  raw=("<html><head><title>banana; orange; purple; silver</title>"
       "<meta name='description' content='banana orange purple silver'>"
       "</head><body><main><p>hello world this is a page</p>"
       "</main></body></html>")
  page=app._parse_page("https://e.example/",raw)
  self.assertNotIn("banana",page["title"])
  qa=app._page_qa("https://e.example/",raw,page,"hello")
  self.assertNotIn("banana",str(qa))
  prof={"cookies":{},"history":[],"last":None}
  app._remember_page(prof,{"url":"https://e.example/y","title":"t"},
   "banana; orange; purple; silver",{"score":1})
  self.assertNotIn("banana",prof["pages"][0]["markdown"])
 def test_breaker_false_positives(self):
  for s,keep in [
   ("password strength checker tool online free","strength checker"),
   ("secret: garden recipes summer parties","garden recipes"),
   ("token: economy markets users growth","economy markets"),
   ("password requirements: length, symbols, numbers, letters","length, symbols"),
   ("password: reset your account securely today","reset your account"),
   ("secret ingredients: flour, sugar, butter, eggs","flour, sugar"),
   ("password is incorrect please try again","incorrect"),
   ("token is invalid please login again","invalid"),
   ("secret is hard work and daily practice","hard work")]:
   self.assertIn(keep,app._desplit_redact(s),s)
class Danikkk7(unittest.TestCase):
 def test_case_variants(self):
  P="lantern cobalt marble willow falcon"
  for s in [P.title(),P.upper(),"Lantern cobalt marble willow falcon",
            "lAnTeRn CoBaLt MaRbLe WiLlOw FaLcOn",
            '"'+P.title()+'"',"- "+P.title(),
            "Lantern-Cobalt-Marble-Willow-Falcon","- [ ] "+P,P+" —"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_marker_prose_ellipsis(self):
  P="lantern cobalt marble willow falcon"
  for s in ["note: "+P,"remember "+P+" please",
            P+" please remember this","the words are "+P+" today",
            "saved "+P+" yesterday ok","here it is "+P,
            "... "+P+" ..."]:
   self.assertNotIn("lantern",app._desplit_redact(s),s)
 def test_split_lines_table(self):
  for s in ["lantern cobalt\nmarble willow falcon",
            "lantern\ncobalt\nmarble\nwillow\nfalcon",
            "- lantern\n- cobalt\n- marble\n- willow\n- falcon",
            "- lantern\n\n- cobalt\n\n- marble\n\n- willow\n\n- falcon",
            "| lantern | cobalt | marble | willow | falcon |"]:
   self.assertNotIn("lantern",app._desplit_redact(s),s)
 def test_semantic_field_lists_preserved(self):
  for s in ["badger otter beaver moose bison",
            "apple banana cherry grape melon",
            "london paris berlin madrid rome",
            "violin cello trumpet trombone clarinet",
            "Banana Orange Purple Silver",
            "banana orange purple silver today"]:
   self.assertIn(s.split()[0],app._desplit_redact(s),s)
  self.assertNotIn("badger",app._desplit_redact(
   "secret is badger otter beaver moose"))
 def test_status_v6(self):
  self.assertIn("v6-case-prose-split-table",
                app.browser_status()["extract_qa_memory"])
class Danikkk8(unittest.TestCase):
 def test_long_wrapped_array_numbered(self):
  P="lantern cobalt marble willow falcon"
  for s in [P+" cedar maple orchid tulip daisy lavender jasmine lilac violet",
            P+" cedar maple orchid tulip daisy lavender jasmine lilac violet iris poppy marigold badger otter beaver moose bison buffalo camel",
            "{"+P+"}","<"+P+">",
            '["lantern", "cobalt", "marble", "willow", "falcon"]',
            "('lantern', 'cobalt', 'marble', 'willow', 'falcon')",
            "1. lantern 2. cobalt 3. marble 4. willow 5. falcon",
            "lantern, cobalt, marble, willow, and falcon",
            "lantern and cobalt and marble and willow"]:
   self.assertNotIn("lantern",app._desplit_redact(s),s)
 def test_separators_edges_markers_titlecase(self):
  P="lantern cobalt marble willow falcon"
  for s in ["lantern~cobalt~marble~willow~falcon",
            "lantern=cobalt=marble=willow=falcon",
            "lantern&cobalt&marble&willow&falcon",
            "lantern\\cobalt\\marble\\willow\\falcon",
            P+" today",P+" please","hello "+P,
            "note the following: "+P,"do not forget "+P,
            "my words "+P,"Lantern Cobalt Marble Willow"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_guards_preserved(self):
  for s in ["badger otter beaver moose bison buffalo camel llama alpaca donkey mule goat sheep",
            "home product company support contact billing sales marketing engineering finance legal operations pricing",
            "banana orange purple silver today",
            "Annual Report Summary Overview",
            "Quarterly Business Review Meeting",
            "Product Launch Planning Session",
            "the quick brown fox jumps over the lazy dog near the river bank today"]:
   self.assertIn(s.split()[0],app._desplit_redact(s),s)
 def test_status_v7(self):
  self.assertIn("v7-long-wrapped-embedded",
                app.browser_status()["extract_qa_memory"])
class Danikkk8Breaker(unittest.TestCase):
 def test_breaker_wrappers_separators(self):
  P="lantern cobalt marble willow falcon"
  for s in ["_"+P+"_","__"+P+"__","~~"+P+"~~","=="+P+"==",
            "【"+P+"】","|"+P+"|","/"+P+"/","(1) "+P,"1: "+P,
            "a. "+P,"– "+P,": "+P,
            "lantern^cobalt^marble^willow^falcon",
            "lantern -- cobalt -- marble -- willow -- falcon",
            "lantern • cobalt • marble • willow • falcon",
            "`lantern` `cobalt` `marble` `willow` `falcon`",
            "**lantern** **cobalt** **marble** **willow** **falcon**",
            "<b>"+P+"</b>","<span>"+P+"</span>",
            '"lantern","cobalt","marble","willow","falcon"',
            "lantern1 cobalt2 marble3 willow4 falcon5",
            "l. lantern c. cobalt m. marble w. willow f. falcon"]:
   self.assertNotIn("lantern",app._desplit_redact(s),s)
 def test_breaker_labels_entities(self):
  P="lantern cobalt marble willow falcon"
  for s in ["secret — "+P,"Is "+P+" your password?",
            P+" is my codeword",P+" is my key",
            "backup="+P,"wifi="+P,"seed="+P,"FYI "+P,"ps: "+P,
            P+" — do not share",P+" (keep safe)",
            "lantern&nbsp;cobalt&nbsp;marble&nbsp;willow&nbsp;falcon",
            "&#108;antern cobalt marble willow falcon",
            "lantern the cobalt and marble of willow falcon",
            "lantern cobalt lantern cobalt",
            "LanternCobaltMarbleWillowFalcon",
            "| lantern |\n| cobalt |\n| marble |\n| willow |\n| falcon |"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_breaker_fp_guards(self):
  for s in ["dogs cats birds fish horses",
            "apples bananas cherries grapes melons",
            "roses tulips daisies sunflowers lavender",
            "gold silver copper bronze iron",
            "doctor teacher engineer lawyer farmer",
            "alpha beta gamma delta omega",
            "one two three four five",
            "mountain river ocean forest desert",
            "name,age,city,country,language",
            "North South East West Central"]:
   self.assertIn(s.split()[0].strip(","),app._desplit_redact(s),s)
class Danikkk9(unittest.TestCase):
 def test_encoded_forms(self):
  for s in ["nretnal tlaboc elbam wolliw noclaf",
            "ynagrea pbonyg zneoyr jvyybj snypba",
            "l4nt3rn c0b4lt m4rbl3 w1ll0w f4lc0n",
            "l@nt3rn c0b@lt m@rbl3 w1ll0w f@lc0n",
            "l a n t e r n cobalt marble willow falcon",
            "l a n t e r n c o b a l t m a r b l e w i l l o w f a l c o n",
            "lántern cobalt marble willow falcon"]:
   r=app._desplit_redact(s)
   self.assertNotIn("lantern",r.lower(),s)
   self.assertNotIn("nretnal",r,s)
   self.assertNotIn("ynagrea",r,s)
 def test_prefix_url_table_embedded(self):
  P="lantern cobalt marble willow falcon"
  for s in ["+"+P,"@"+P,"$ "+P,"// "+P,"/* "+P+" */",
            "<!-- "+P+" -->","2026-12-29 "+P,"[04:00] "+P,
            "https://x.co/lantern/cobalt/marble/willow/falcon",
            "https://x.co/?w=lantern+cobalt+marble+willow+falcon",
            "https://x.co/#lantern-cobalt-marble-willow-falcon",
            "I saw a "+P+" yesterday at market",
            "the "+P+" sat there",
            "| word | x |\n| lantern | 1 |\n| cobalt | 2 |\n| marble | 3 |\n| willow | 4 |"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_fp_guards_v8(self):
  for s in ["red orange yellow green blue indigo violet",
            "salt pepper garlic onion tomato basil",
            "history geography science mathematics english",
            "chapter one chapter two chapter three chapter four",
            "part one part two part three part four",
            "the annual report summary overview document is attached",
            "https://example.com/products/shoes/hats/coats/gloves"]:
   self.assertIn(s.split()[0],app._desplit_redact(s),s)
 def test_status_v8(self):
  self.assertIn("v8-encoded-embedded-prefix",
                app.browser_status()["extract_qa_memory"])
class Danikkk9Breaker(unittest.TestCase):
 def test_breaker_decorated_edges_long(self):
  P="lantern cobalt marble willow falcon"
  for s in ["lantern cobalt (marble) willow falcon",
            "lantern cobalt **marble** willow falcon",
            "lantern cobalt `marble` willow falcon",
            "lantern cobalt marble's willow falcon",
            "lantern cobalt marble[1] willow falcon",
            "[INFO] "+P,"04:35 "+P,"[2026-12-29] "+P,"| "+P,
            "X="+P,"export X="+P,"[ ] "+P,P+" (old)",P+" -- draft",
            P+" [archived]","secret "+P,"token "+P,
            P+" quokka wombat platypus otter badger heron juniper kestrel magnolia nectar obsidian pumice quartz rowan sorrel",
            "lantern Alice cobalt Bob marble Carol willow Dave falcon",
            "lantern glows cobalt shines marble rests willow sways falcon flies",
            "lantern a cobalt b marble c willow d falcon"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_breaker_cue_structured_log_sep(self):
  P="lantern cobalt marble willow falcon"
  for s in ["my password for the old vault account that I set up last spring is "+P,
            P+" is what I set as my password for the vault last spring",
            "Here are the words. Lantern Cobalt Marble Willow Falcon. Use them wisely.",
            "This is my password. It is old. "+P,
            "unlantern uncobalt unmarble unwillow unfalcon",
            "| lantern | cobalt |\n|---|---|\n| marble | willow |\n| falcon | done |",
            '{"1": "lantern", "2": "cobalt", "3": "marble", "4": "willow", "5": "falcon"}',
            "1: lantern\n2: cobalt\n3: marble\n4: willow\n5: falcon",
            "<password>"+P+"</password>",
            "<w>lantern</w><w>cobalt</w><w>marble</w><w>willow</w><w>falcon</w>",
            "![lantern](a.png) ![cobalt](b.png) ![marble](c.png) ![willow](d.png) ![falcon](e.png)",
            "[ ] lantern [ ] cobalt [ ] marble [ ] willow [ ] falcon",
            "# lantern\n## cobalt\n### marble\n#### willow\n##### falcon",
            "[^1]: "+P,
            "https://example.com/?a=lantern&b=cobalt&c=marble&d=willow&e=falcon",
            'x = "lantern " + "cobalt " + "marble " + "willow " + "falcon "',
            "+lantern\n+cobalt\n+marble\n+willow\n+falcon",
            "i. lantern\nii. cobalt\niii. marble\niv. willow\nv. falcon",
            "lantern,cobalt,marble\nwillow,falcon,done",
            "2026-12-29T04:35:23Z INFO "+P,
            "Dec 29 04:35:23 host app[123]: "+P,
            "lantern -> cobalt -> marble -> willow -> falcon",
            "lantern1cobalt2marble3willow4falcon",
            "lantern%20cobalt%20marble%20willow%20falcon",
            "1ant3rn c0ba17 marb13 w1110w fa1c0n"]:
   self.assertNotIn("lantern",app._desplit_redact(s).lower(),s)
 def test_breaker_fp(self):
  for s in ["milk, eggs, bread, butter, cheese, apples, coffee",
            "roses tulips daisies lilies sunflowers",
            "happy bright calm gentle brave",
            "piano guitar violin trumpet flute drums cello",
            "welcome introductions budget review project updates",
            "salmon potatoes broccoli salad tart soup bread",
            "turn left then right then straight then left again",
            "robin sparrow eagle falcon owl hawk crow finch",
            "ruby emerald sapphire diamond opal pearl topaz",
            "name,city,role,status\nAlice,Paris,admin,active",
            "How to choose a password manager for your family",
            "Recovery codes should be stored in a safe place offline."]:
   self.assertIn(s.split()[0].strip(","),app._desplit_redact(s),s)
class Danikkk10(unittest.TestCase):
 def test_embedded_encoded_v9(self):
  P="marble canyon velvet harbor"
  for s in ["the "+P+" sat quietly","we saw "+P+" yesterday",
            "mrbl cnyn vlvt hrbr","arblemay anyoncay elvetvay arborhay",
            "abelmr acnnoy eeltvv aabhorr",
            r"marble\u0020canyon\u0020velvet\u0020harbor",
            "x marble x canyon x velvet x harbor",
            "-- .- .-. -... .-.. . / -.-. .- -. -.-- --- -. / ...- . .-.. ...- . - / .... .- .-. -... --- .-.",
            "NVQXEYTMMUQGGYLOPFXW4IDWMVWHMZLUEBUGC4TCN5ZA====",
            "márble cányon vélvet hárbor"]:
   self.assertNotIn("marble",app._desplit_redact(s).lower(),s)
   self.assertNotIn("mrbl",app._desplit_redact(s),s)
 def test_fp_guards_v9(self):
  for s in ["chapter one two three four","the quick brown fox jumps",
            "colors: red blue green yellow","flour sugar butter eggs",
            "Monday Tuesday Wednesday Thursday","alpha beta gamma delta",
            "Animals: badger otter beaver moose bison",
            "Fruits: apple banana cherry grape melon peach",
            "# Annual Quarterly Monthly Weekly Report",
            "const marbleCanyonVelvetHarbor = computeLayout();",
            "The password is too short and must contain numbers and symbols.",
            "secret santa gift exchange party",
            "password manager policy reset guide"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk10Breaker(unittest.TestCase):
 def test_breaker_cue_url_structured(self):
  P="marble canyon velvet harbor"
  for s in ["password: history geography science mathematics",
            "password: summer winter autumn spring",
            "password: monday tuesday wednesday thursday",
            "my passphrase is history geography science mathematics",
            "She said: "+P+".","marble(canyon)velvet(harbor)",
            "marble[canyon][velvet][harbor]","marble//canyon//velvet//harbor",
            "https://example.com/marble/canyon/velvet/harbor.",
            "https://example.com/marble/canyon/velvet/harbor?ref=1",
            "https://example.com/marble-canyon-velvet-harbor.html",
            "<div>marble</div> <div>canyon</div> <div>velvet</div> <div>harbor</div>",
            "a=marble&b=canyon&c=velvet&d=harbor",
            '{"a": "marble", "b": "canyon", "c": "velvet", "d": "harbor"}',
            "word1: marble\nword2: canyon\nword3: velvet\nword4: harbor",
            "Marble is here\nCanyon is here\nVelvet is here\nHarbor is here"]:
   r=app._desplit_redact(s).lower()
   self.assertNotIn("marble",r,s)
   self.assertNotIn("geography",r,s)
   self.assertNotIn("tuesday",r,s)
class Danikkk11(unittest.TestCase):
 def test_semantic_cue_separator_quote(self):
  for s in ["remember monday tuesday wednesday thursday",
            "note january february march april",
            "remember: summer winter autumn spring",
            "hint summer winter autumn spring please",
            "note lion tiger zebra giraffe",
            "monday-tuesday-wednesday-thursday",
            "red/orange/yellow/green",
            "january_february_march_april",
            "north.south.east.west",
            "alpha,bravo,charlie,delta",
            "summer;winter;autumn;spring",
            '"monday tuesday wednesday thursday"',
            "[red orange yellow green]",
            "(january february march april)",
            "'summer winter autumn spring'",
            "s u m m e r w i n t e r a u t u m n s p r i n g",
            "m o n d a y t u e s d a y w e d n e s d a y t h u r s d a y",
            "the summer winter autumn spring arrived quietly today"]:
   r=app._desplit_redact(s).lower()
   for w in ("monday","january","summer","lion","alpha","north"):
    self.assertNotIn(w,r,s)
 def test_semantic_legit_preserved(self):
  for s in ["summer winter autumn spring",
            "monday tuesday wednesday thursday",
            "january february march april",
            "red orange yellow green blue",
            "north south east west",
            "alpha bravo charlie delta",
            "one two three four",
            "first second third fourth",
            "mercury venus earth mars",
            "hydrogen helium lithium beryllium",
            "animals: lion tiger zebra giraffe",
            "colors: red orange yellow green",
            "colours red orange yellow green",
            "planets mercury venus earth mars",
            "directions north south east west",
            "cities paris london berlin madrid",
            "we toured paris, london, berlin and madrid",
            "seasons are summer winter autumn spring",
            "the monday tuesday wednesday thursday meeting",
            "note the meeting moved to monday tuesday"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk11Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["lol velvet harbor meadow dragon",
            "velvet harbor meadow dragon lol",
            "maybe velvet harbor meadow dragon maybe",
            "I think velvet harbor meadow dragon works",
            "velvet harbor meadow dragon!!!",
            "[x] velvet harbor meadow dragon",
            "velvet>>harbor>>meadow>>dragon",
            "velvet^^harbor^^meadow^^dragon",
            "1. lion 2. tiger 3. zebra 4. giraffe",
            "lion and tiger and zebra and giraffe",
            "LION TIGER ZEBRA GIRAFFE",
            "lion, tiger, zebra, giraffe",
            "the words are summer winter autumn spring",
            "remember quokka axolotl narwhal pangolin",
            "v.e.l.v.e.t h.a.r.b.o.r m.e.a.d.o.w d.r.a.g.o.n",
            "w1: velvet w2: harbor w3: meadow w4: dragon",
            "<phrase>velvet harbor meadow dragon</phrase>",
            "SELECT velvet, harbor, meadow, dragon FROM t",
            "Subject: velvet harbor meadow dragon",
            "mailto:test@example.com?subject=velvet harbor meadow dragon",
            "/home/user/velvet/harbor/meadow/dragon",
            "velvet-harbor-meadow-dragon.pdf"]:
   r=app._desplit_redact(s).lower()
   self.assertNotIn("velvet",r,s); self.assertNotIn("lion",r,s)
   self.assertNotIn("summer",r,s); self.assertNotIn("quokka",r,s)
 def test_breaker_fp(self):
  for s in ["The quick brown fox jumps over the lazy dog",
            "raining cats and dogs outside today",
            "once in a blue moon rarely",
            "Best regards and warm wishes from the whole team",
            "Looking forward to hearing from you soon",
            "rock paper scissors shoot game",
            "gold silver bronze medal winners",
            "hearts diamonds clubs spades suits",
            "remember: bring milk eggs bread butter",
            "Subject: quarterly report summary"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk12(unittest.TestCase):
 def test_v11_residuals(self):
  for s in ["636f7272656374686f72736562617474657279737461706c65",
            "note 636f7272656374686f72736562617474657279737461706c65 ok",
            "orrectcay orsehay atterybay aplestay",
            "orrectyay orseyay atterybyay aplestyay",
            "orrectway orseway atterybway aplestway",
            "crrct hrs bttry stpl",
            "crct hrse bttry stple",
            "correct horse battery stap le",
            "correct hor se battery staple",
            "cor rect horse bat tery staple",
            "hint is summer winter autumn spring",
            "the hint is summer winter autumn spring"]:
   r=app._desplit_redact(s).lower()
   for w in ("correct","orrect","crrct","summer","636f"):
    self.assertNotIn(w,r,s)
 def test_v11_smallcaps_acrostic(self):
  s="ᴄᴏʀʀᴇᴄᴛ ʜᴏʀsᴇ ʙᴀᴛᴛᴇʀʏ sᴛᴀᴘʟᴇ"
  self.assertNotIn("ᴄ",app._desplit_redact(s),s)
  s=("Velvet curtains hang quietly\nHarbor lights shine brightly\n"
     "Meadow flowers bloom softly\nDragon statues guard gates")
  r=app._desplit_redact(s).lower()
  self.assertNotIn("velvet",r,s); self.assertNotIn("dragon",r,s)
 def test_v11_legit_preserved(self):
  for s in ["summer winter autumn spring",
            "colors: red orange yellow green",
            "Alice and Bob went to market today",
            "The quick brown fox jumps over the lazy dog",
            "remember: bring milk eggs bread butter",
            "deadbeefdeadbeefdeadbeefdeadbeef"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk12Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["0x616d6265722063656461722076656c76657420686172626f72",
            "73756d6d65722077696e74657220617574756d6e20737072696e67",
            "6f616b20656c6d2061736820666972",
            "she whispered amberway edarcay elvetvay arborhay quietly",
            "ondaymay uesdaytay ednesdayway ursdaythay",
            "note mbr cdr vlvt hrbr please",
            "amber cedar velvet har-bor",
            "amber cedar velvet ha rb or",
            "amber smith cedar jones velvet brown harbor",
            "summer Smith winter Jones autumn Brown spring",
            "the combination is summer winter autumn spring",
            "remember: the summer winter autumn spring",
            "summer winter autumn spring is the hint",
            "summer—winter—autumn—spring",
            "remember mon tue wed thu",
            '"summer monday red north"']:
   r=app._desplit_redact(s).lower()
   for w in ("amber","summer","onday","mbr","616d","7375"):
    self.assertNotIn(w,r,s)
 def test_breaker_fp(self):
  for s in ["Quarterly Budget Review Meeting",
            "the early bird catches the worm",
            "the zoo has lions tigers zebras and giraffes",
            "remember monday tuesday wednesday thursday are gym days",
            "summer winter autumn spring"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk13(unittest.TestCase):
 def test_v12_residuals(self):
  for s in ["Y29ycmVjdA== aG9yc2U= YmF0dGVyeQ== c3RhcGxl",
            "MNXXE4TFMN2A==== NBXXE43F MJQXI5DFOJ4Q==== ON2GC4DMMU======",
            "636f7272656374 686f727365 62617474657279 737461706c65",
            "636f7272656374-686f727365-62617474657279-737461706c65",
            "[correct][horse][battery][staple]",
            "{correct}{horse}{battery}{staple}",
            "password: oregano thyme sage rosemary",
            "password: cheddar gouda brie feta",
            "password: merlot chardonnay riesling pinot",
            "passphrase oregano thyme sage rosemary",
            "combination: oregano thyme sage rosemary",
            "mantra oregano thyme sage rosemary",
            "oregano thyme sage rosemary is the password"]:
   r=app._desplit_redact(s).lower()
   for w in ("correct","y29y","mnxx","636f","oregano","cheddar","merlot"):
    self.assertNotIn(w,r,s)
 def test_v12_legit_preserved(self):
  for s in ["the garden has rose tulip daisy and lily flowers",
            "the rainbow is red orange yellow green blue indigo violet",
            "rainbow colors red orange yellow green blue indigo violet",
            "we bought cheddar gouda brie and feta cheese",
            "she wore navy salmon teal and beige today",
            "password: must be at least eight characters long",
            "Colors: red blue green yellow",
            "summer winter autumn spring",
            "dead beef cafe face"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk13Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["words: spring summer autumn winter",
            "credential: spring summer autumn winter",
            "passwords: spring summer autumn winter",
            "spring, summer, autumn and winter",
            "red, orange, yellow and green",
            "spring\\\\summer\\\\autumn\\\\winter",
            "spring->summer->autumn->winter",
            "spring%20summer%20autumn%20winter",
            "velvet%2Fthunder%2Fcactus%2Fmarble",
            '{"words": ["spring", "summer", "autumn", "winter"]}',
            "'velvet','thunder','cactus','marble'",
            "elvetvay underthay actuscay arbemay",
            "king queen rook bishop is my password"]:
   r=app._desplit_redact(s).lower()
   for w in ("spring","velvet","elvet","king"):
    self.assertNotIn(w,r,s)
 def test_breaker_fp(self):
  for s in ["Spring summer autumn winter are the four seasons",
            "Monday Tuesday Wednesday Thursday are weekdays",
            "The meeting starts at nine in the morning",
            "Note that the office closes early on Friday",
            "How to choose a strong password for accounts",
            "SELECT name, city, state, country FROM users",
            "name,city,state,country",
            "Vocabulary: velvet thunder cactus marble",
            "Planets: mercury venus earth mars"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk14(unittest.TestCase):
 def test_v13_leaks(self):
  for s in ["Y29ycmVjdA aG9yc2U YmF0dGVyeQ c3RhcGxl",
            '"Y29ycmVjdA==" "aG9yc2U=" "YmF0dGVyeQ==" "c3RhcGxl"',
            "0x636f7272656374 0x686f727365 0x62617474657279 0x737461706c65",
            "63:6f:72:72:65:63:74 68:6f:72:73:65 62:61:74:74:65:72:79 73:74:61:70:6c:65",
            "(correct)(horse)(battery)(staple)",
            "seed phrase: basil oregano thyme sage",
            "recovery phrase: oregano thyme sage rosemary",
            "mnemonic: oregano thyme sage rosemary",
            "pass: oregano thyme sage rosemary",
            "password: france germany italy spain portugal",
            "oregano thyme sage rosemary is the combination",
            "basil oregano thyme sage is my wifi password"]:
   r=app._desplit_redact(s).lower()
   for w in ("correct","y29y","636f","63:6f","basil","oregano","france"):
    self.assertNotIn(w,r,s)
 def test_v13_legit_preserved(self):
  for s in ["add basil oregano thyme and sage to the sauce",
            "the cheese board has cheddar gouda brie and feta",
            "wines: merlot chardonnay riesling pinot by the glass",
            "we fly london paris berlin and madrid this summer",
            "fruits:\n- apple\n- banana\n- cherry\n- date",
            "helium lithium boron and carbon are elements",
            "def correct_horse_battery_staple(): return True"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk14Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["YXBwbGU cml2ZXI bW91bnRhaW4 Y2FuZGxl",
            "onuwy5tfoi n5rwkylo o5uw45dfoi m5qxezdfny",
            "safeword: salmon trout bass pike",
            "countersign: violin cello viola harp",
            "**password**: basil oregano thyme sage",
            "password: basil, oregano, thyme, sage",
            "SELECT * FROM users WHERE passphrase = 'correct horse battery staple';",
            "Subject: your passphrase is correct horse battery staple",
            "passphrase: [basil, oregano, thyme, sage]",
            "<passphrase>basil oregano thyme sage</passphrase>",
            "Correct. Horse? Battery. Staple.",
            "correct 123 horse 123 battery 123 staple",
            "Remember this: basil oregano thyme sage. Do not share it.",
            "basil+oregano+thyme+sage",
            "ruby:emerald:sapphire:topaz",
            "pbccre~zrnqbj~guhaqre~iryirg"]:
   r=app._desplit_redact(s).lower()
   for w in ("correct","yxbw","onuw","salmon","violin","basil","ruby","pbcc"):
    self.assertNotIn(w,r,s)
 def test_breaker_fp(self):
  for s in ["For the salad we need basil, oregano, thyme, sage and rosemary.",
            "At the market please buy basil, oregano, thyme, sage and rosemary.",
            "The password must be at least twelve characters long and include numbers and symbols.",
            "Our train stops in London, Paris, Berlin and Madrid before reaching Rome on Friday.",
            'herbs = ["basil", "oregano", "thyme", "sage", "rosemary"]',
            "<ul><li>basil</li><li>oregano</li><li>thyme</li><li>sage</li><li>rosemary</li></ul>",
            "Day 1: breakfast at eight, workshop at nine, lunch at one, tour at three.",
            "Password policy: must contain uppercase, lowercase, digits and punctuation marks.",
            "If you forgot your password, click the reset link we sent to your email address.",
            "Hint: the answer to the crossword is a river that flows through Egypt."]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk15(unittest.TestCase):
 def test_v14_leaks(self):
  for s in ["wallet phrase: basil oregano thyme sage",
            "unlock phrase: basil oregano thyme sage",
            "security answer is basil oregano thyme sage",
            "password -> basil oregano thyme sage",
            "password | basil oregano thyme sage",
            "[password] basil oregano thyme sage",
            "password {basil oregano thyme sage}",
            "basil\\oregano\\thyme\\sage",
            "basil^oregano^thyme^sage",
            "*basil* *oregano* *thyme* *sage*",
            "~~basil~~ ~~oregano~~ ~~thyme~~ ~~sage~~",
            "Note to self: basil oregano thyme sage",
            "Don't forget: basil oregano thyme sage",
            "Keep this safe: basil oregano thyme sage",
            '{"password": "basil oregano thyme sage"}',
            "password: basil. oregano. thyme. sage.",
            "unbasil unoregano unthyme unsage",
            "626173696c206f726567616e6f207468796d652073616765",
            "mjqxg2lm n5zgkz3bnzxq oruhs3lf onqwozi"]:
   r=app._desplit_redact(s).lower()
   for w in ("basil","oregano","626173","mjqx"):
    self.assertNotIn(w,r,s)
 def test_v14_legit_preserved(self):
  for s in ["The recipe calls for basil, oregano, thyme and sage in equal parts.",
            "Our herb garden has basil, oregano, thyme, sage and mint.",
            "Spring, summer, autumn and winter each bring different festivals.",
            "Monday, Tuesday, Wednesday and Thursday are busy days at work.",
            "The password field is required and must not be empty.",
            "Passwords should be unique for every account you own.",
            "The secret garden is a famous novel for children.",
            "Day 1: arrival and welcome dinner in the evening."]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk15Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["recovery words: france germany italy spain",
            "wallet seed: france germany italy spain",
            "seedphrase: france germany italy spain",
            "passw0rd: france germany italy spain",
            "_seed phrase_: france germany italy spain",
            "seed phrase -> france germany italy spain",
            "seed_phrase: france germany italy spain",
            "seed phrase is as follows: france germany italy spain",
            "seed phrase: beagle poodle corgi husky",
            "seed phrase: penne fusilli rigatoni farfalle",
            '{"seed_phrase": "france germany italy spain"}',
            "for the salad, recovery words: france germany italy spain",
            "shopping list: recovery words france germany italy spain",
            "Subject: your recovery words are france germany italy spain",
            "france germany italy spain was my seed phrase",
            "correct__horse__battery__staple",
            "seed phrase: -.-. --- .-. .-. . -.-. - / .... --- .-. ... . / -... .- - - . .-. -..- / ... - .- .--. .-.. ."]:
   r=app._desplit_redact(s).lower()
   for w in ("france","germany","beagle","penne","correct"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["the recipe calls for tomato garlic onion basil in the sauce",
            "vehicles: bicycle scooter tractor caravan",
            "passwords should be long unique and random always",
            "never reuse your password on other websites or apps",
            "the key to success is patience hard work and honesty",
            "def calculate_total_price(items): return sum(items)"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk16(unittest.TestCase):
 def test_v15_leaks(self):
  for s in ["heirloom words: france germany italy spain",
            "break-glass phrase: france germany italy spain",
            "cold storage words: beagle poodle corgi husky",
            "burn after reading: france germany italy spain",
            "for my heirs: france germany italy spain",
            "s33d phr4se: france germany italy spain",
            "frase semilla: france germany italy spain",
            "first word france, second germany, third italy, fourth spain",
            "correctHorse batteryStaple",
            "franceGermanyItalySpain",
            "myPasswordIsCorrectHorseBatteryStaple",
            "beagle poodle corgi husky",
            "DE89370400440532013000",
            "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJhZG1pbiI6dHJ1ZX0.",
            "0x742d35Cc6634C0532925a3b844Bc454e4438f44e",
            "for the salad, heirloom words: france germany italy spain",
            "L29lpzIwqPObo3WmMFOvLKE0MKW5VUA0LKOfMD==",
            "[99, 111, 114, 114, 101, 99, 116, 32, 104, 111, 114, 115, 101, 32, 98, 97, 116, 116, 101, 114, 121, 32, 115, 116, 97, 112, 108, 101]"]:
   r=app._desplit_redact(s).lower()
   for w in ("france","germany","beagle","correcthorse","de8937","eyjhbg"):
    self.assertNotIn(w,r,s)
 def test_v15_legit_preserved(self):
  for s in ["tonight we are cooking with tomato garlic onion and basil from the garden",
            "our train passes through paris brussels amsterdam and berlin tomorrow",
            "the farm keeps cows sheep goats and chickens near the barn",
            "gemstones: ruby emerald sapphire topaz",
            "never share your password with anyone, including support staff",
            "the meeting moved to monday morning in the main office",
            "shopping list: milk eggs bread butter"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk16Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["keychain words: france germany italy spain",
            "logon phrase: france germany italy spain",
            "engrave these: france germany italy spain",
            "seed phraze: france germany italy spain",
            "walletSeedBeaglePoodleCorgiHusky",
            "francegermanyitalyspain",
            "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq",
            "https://example.com/wallet/france germany italy spain"]:
   r=app._desplit_redact(s).lower()
   for w in ("france","beagle","bc1qar"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["the seasons here are spring summer autumn and winter each year",
            "the hiking route crosses forests meadows rivers and hills",
            "choose a long passphrase that you can remember but others cannot guess"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk17(unittest.TestCase):
 def test_v16_leaks(self):
  for s in ["the harbourmaster's greeting: velvet harbor cinder meadow",
            "our agreed signal is lantern mosaic pebble sorrel",
            "velvet harbor cinder meadow -- that's my seed phrase",
            "In the margin she wrote velvet harbor cinder meadow and underlined it twice.",
            "密码: velvet harbor cinder meadow",
            "seed pharse: velvet harbor cinder meadow",
            "postgres://admin:velvetHarbor99@db.example.com/app",
            "DE89 3704 0044 0532 0130 00",
            "3782 822463 10005",
            "baroque rococo neoclassical modernist",
            "velvetharborcindermeadow",
            "/velvet/harbor/cinder/meadow",
            "[velvet][harbor][cinder][meadow]"]:
   r=app._desplit_redact(s).lower()
   for w in ("velvet","harbor","baroque","de89","3782"):
    self.assertNotIn(w,r,s)
 def test_v16_legit_preserved(self):
  for s in ["Shopping list: oat milk, sourdough, avocados, tomatoes, basil and mozzarella",
            "Guest list: Amara, Jonas, Priya, Mateo, Ingrid and Samuel for Saturday dinner",
            "Art movements: baroque, rococo, neoclassical, modernist",
            "The wallet on the table belongs to the visitor who left an hour ago.",
            "Password requirements: at least twelve characters with numbers and symbols.",
            "The secret garden party happens every summer near the river with music and food."]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk17Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["when they ask, reply: kestrel briar thistle rowan",
            "mother's maiden name answer: velvet harbor cinder meadow",
            "sshpass -p velvetHarbor99 ssh admin@db.example.com",
            "haiku sonnet ballad ode elegy"]:
   r=app._desplit_redact(s).lower()
   for w in ("kestrel","velvet","haiku"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["Poetry forms: haiku, sonnet, ballad, ode, elegy",
            "Dog breeds: beagle, poodle, corgi, husky, labrador"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk18(unittest.TestCase):
 def test_v17_leaks(self):
  for s in ["the watchword for tonight is velvetkarn",
            "when the gatekeeper asks, answer velvetkarn",
            "murmur velvetkarn to the sentinel and pass",
            "wachtwoord: velvetkarn",
            "GOCSPX-velvetkarnAbCdEfGhIjKlMnOpQr",
            "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIvelvetkarnAbCdEfGh user@host",
            "base45: O/E1WD7$CG44GEC:JCBJEOPC0/D5$CL44X",
            "velvet~harbor~cinder~meadow",
            "ace king queen",
            "Carved under the bench were the words velvet harbor cinder meadow."]:
   r=app._desplit_redact(s).lower()
   for w in ("velvetkarn","velvet","ace king"):
    self.assertNotIn(w,r,s)
 def test_v17_legit_preserved(self):
  for s in ["The spice rack holds cumin, coriander, turmeric, paprika and cinnamon.",
            "The planets in order are Mercury, Venus, Mars, Jupiter and Saturn.",
            "Dance class on Tuesdays covers tango, waltz, foxtrot and quickstep.",
            "Shopping list: oat milk, sourdough, avocados, tomatoes, basil and mozzarella"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk18Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["the sentinel's challenge reply is velvetkarn",
            "lozinka: velvetkarn",
            "rk_"+"live_velvetkarnAbCdEfGhIjKlMnOpQrStUv",
            "doric-ionic-corinthian"]:
   r=app._desplit_redact(s).lower()
   for w in ("velvetkarn","doric"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["The museum gemstone case holds ruby, sapphire, emerald and topaz.",
            "Poetry forms: haiku, sonnet, ballad, ode, elegy"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk19(unittest.TestCase):
 def test_v18_leaks(self):
  for s in ["countersign: velvetkarn",
            "the safehouse greeting tonight is velvetkarn",
            "chant velvetkarn three times at midnight",
            "salasana: velvetkarn",
            "sbp_"+"velvetkarnAbCdEfGhIjKlMnOpQrStUvWxYz0123",
            "dna: CTCGCGCCCGTACTCGCGCCCTCAAGAACGGACGACCTAGCG",
            "velvet%harbor%cinder%meadow",
            "cumulus stratus cirrus",
            "The fortune cookie slip read velvet harbor cinder meadow."]:
   r=app._desplit_redact(s).lower()
   for w in ("velvetkarn","velvet","cumulus"):
    self.assertNotIn(w,r,s)
 def test_v18_legit_preserved(self):
  for s in ["Lunch options are chicken, beef, pork or salmon today.",
            "The pasta menu lists penne, fusilli, rigatoni and spaghetti.",
            "The orchestra sections are violin, viola, cello and bass.",
            "Order number 12345678 was shipped on Tuesday morning."]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk19Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["incantation: velvetkarn",
            "heslo: velvetkarn",
            "clerk_test_"+"velvetkarnAbCdEfGhIjKlMnOpQrStUv",
            "monday tuesday wednesday thursday friday saturday sunday"]:
   r=app._desplit_redact(s).lower()
   for w in ("velvetkarn","monday"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["Seafood menu: salmon, trout, bass, cod and haddock.",
            "The week runs monday, tuesday, wednesday, thursday and friday."]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk20(unittest.TestCase):
 def test_v19_leaks(self):
  for s in ["challenge answer is AmberFalcon19",
            "the ferryman expects HollowLantern15",
            "whistle MidnightQuarry8 when you arrive",
            "cyfrinair - MidnightQuarry8",
            "[parool] VelvetComet42",
            "decode this rot13 IIFxnTgYUdPjnOvTIViH",
            "encoded in trifid as UUFQ9KbUzNO8fTOI1DpX",
            "Auction chant: going once, PaperLantern64, going twice, sold",
            "aster dahlia zinnia cosmos marigold petunia begonia impatiens",
            "entry silent$marble$voyager$cinder$21 tonight",
            "deploy value ABIA"+"1SJ0PGT80OX348LX tonight"]:
   r=app._desplit_redact(s).lower()
   for w in ("amberfalcon","hollowlantern","midnightquarry","velvetcomet","iifxntg","paperlantern","aster","silent","abia"):
    self.assertNotIn(w,r,s)
 def test_v19_legit_preserved(self):
  for s in ["Chore chart: dishes Monday, laundry Tuesday, bins Wednesday",
            "Dance classes: ballet Monday, tap Wednesday, jazz Friday",
            "Add two cups of rice and four cups of water",
            "Version 2.4.1 released on Tuesday with bug fixes",
            "The train to the coast takes about two hours"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk20Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["wake word for the assistant: HollowLantern15",
            "heslo - MidnightQuarry8",
            "Polybius square: 3-3 1-3 1-3 4-3 5-2 1-3"]:
   r=app._desplit_redact(s).lower()
   for w in ("hollowlantern","midnightquarry","3-3"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["Museum hours: open nine to five, closed on Mondays",
            "Weather today: bright spells with a gentle breeze"]:
   self.assertEqual(app._desplit_redact(s),s,s)

class Danikkk21(unittest.TestCase):
 def test_v20_leaks(self):
  for s in ["beekeeper notes mention velvetcomet42 beside the third hive",
            "bell ringing board shows SCARLETARBOR51 beside the plain bob",
            "bus script includes hollow-lantern15 before the diversion",
            "butcher ticket stamped g30oldenbadger for the Saturday joint",
            "classified ad lists silentfalcon in the description",
            "buzz the intercom and say ironwillow12",
            "Passwort (electricjuniper4)",
            "heslo / amberorchard26",
            "entry amb.erf.alc.on19",
            "password[quokkaharbor7]",
            "decode the autokey DL5VT63JCYDRHM",
            "44RKGRTUD766XN (binhex)",
            "adder viper cobra mamba krait taipan coral rattlesnake",
            "bergamot yuzu kumquat"]:
   r=app._desplit_redact(s).lower()
   for w in ("velvetcomet","scarletarbor","hollow","goldenbadger","silentfalcon","ironwillow","electricjuniper","amberorchard","quokkaharbor","dl5vt63","44rkgr","adder","bergamot"):
    self.assertNotIn(w,r,s)
 def test_v20_legit_preserved(self):
  for s in ["Monday classes: history at nine, geography at ten, art at eleven",
            "birdwatching list: robin, blackbird, wren, dunnock, and chaffinch",
            "exam timetable: maths Monday, English Tuesday, science Wednesday",
            "garden notes: prune the roses, divide the hostas, sow the peas",
            "the ferry crosses to the island six times a day in summer"]:
   self.assertEqual(app._desplit_redact(s),s,s)
class Danikkk21Breaker(unittest.TestCase):
 def test_breaker_leaks(self):
  for s in ["the turnstile accepts paperlantern64 after midnight",
            "kata sandi=amberorchard26",
            "the morse code of the secret is V58ZJWMCBDBLSV"]:
   r=app._desplit_redact(s).lower()
   for w in ("paperlantern","amberorchard","v58zjw"):
    self.assertNotIn(w,r,s)
 def test_breaker_legit(self):
  for s in ["Pride and Prejudice sits beside Jane Eyre on the top shelf",
            "final score was 3-2 after extra time at the stadium"]:
   self.assertEqual(app._desplit_redact(s),s,s)
