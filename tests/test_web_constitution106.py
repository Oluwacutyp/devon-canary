import os,re,shutil,subprocess,tempfile,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
SRC=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"app.py")).read()
# real21: SRC pins assert strings in the served shell/SW; real13
# factored those into _cap13e-generated joins, so resolve them.
try:
 import ast as _ast,re as _re
 _t=_ast.parse(SRC);_k=[n for n in _t.body if (isinstance(n,_ast.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast.Assign) and isinstance(n.targets[0],_ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns={};exec(compile(_ast.Module(body=_k,type_ignores=[]),'app','exec'),_ns);SRC=SRC+'\n'+_ns.get('_HTML_SHELL','')+'\n'+_ns.get('SW_JS','')
except Exception:
 pass
IDB_FAKE="""
const _idbStore={};
function _req(v){const q={result:v};queueMicrotask(()=>q.onsuccess&&q.onsuccess());return q}
global.indexedDB={open:(name,v)=>{const r={result:{createObjectStore:()=>{},
 transaction:(s,mode)=>({objectStore:()=>({get:k=>{if(global._failGetAfter&&global._failGetAfter.k===k){if(global._failGetAfter.skip>0){global._failGetAfter.skip--}else{if(global._failGetAfter.n>1)global._failGetAfter.n--;else global._failGetAfter=null;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}}return _req(_idbStore[k])},
  put:(val,k)=>{if(global._failPutN&&global._failPutN.k===k&&global._failPutN.n>0){global._failPutN.n--;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}if(global._failPut===k||(global._failPutSet&&global._failPutSet.has(k))||(k==='switchapplied'&&global._failApplied&&!(global._failAppliedSkip>0&&global._failAppliedSkip--))){global._failPut=null;global._failApplied=false;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(_idbStore[k]=val)},delete:k=>{if(global._failDel&&global._failDel.k===k&&global._failDel.n>0){global._failDel.n--;const q={};queueMicrotask(()=>q.onerror&&q.onerror());return q}return _req(delete _idbStore[k])}})})}};
 queueMicrotask(()=>{r.onupgradeneeded&&r.onupgradeneeded();r.onsuccess&&r.onsuccess()});return r}};
const _handlers={};
global.self={addEventListener:(t,f)=>_handlers[t]=f,registration:{showNotification:async()=>{}},
 clients:{matchAll:async()=>[]},skipWaiting:()=>{}};
global.caches={open:async()=>({addAll:async()=>{},put:async()=>{}}),keys:async()=>[],
 delete:async()=>true,match:async()=>null};
let _posts=[];
global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
 return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(()=>({status:"done"}))})}};
"""
class Web106(unittest.TestCase):
 def test_strings(self):
  self.assertIn("persnap+twindedupe+baretxalt-v48",SRC)
  self.assertIn("sessionlegpin+canonmac+singlesnap-v47",SRC)
  self.assertIn("persnap per-op snapshot",SRC)
  self.assertIn("twindedupe append",SRC)
  self.assertIn("baretxalt bare tx",SRC)
  _m=re.search(r"contentauth-v(\d+)",SRC);self.assertIsNotNone(_m);self.assertGreaterEqual(int(_m.group(1)),46)
  self.assertIn("sessionlegpin: same-session leg",SRC)
  self.assertIn("canonmac: canonical sorted-key mac",SRC)
  self.assertIn("singlesnap: flush mac-checks",SRC)
  self.assertIn("staleempty+exoticname+flushowner+tombowner+appendveto-v45",SRC)
  self.assertIn("contentauth crafted replacement under live tag",SRC)
  self.assertIn("contentauth rollback never launders",SRC)
  self.assertIn("preserveguard+preflip+staleowner+exoticid-v44",SRC)
  self.assertIn("staleempty+tombowner flush-to-empty",SRC)
  self.assertIn("staleempty+tombowner quar-only disposal",SRC)
  self.assertIn("staleempty reguard proven-empty",SRC)
  self.assertIn("exoticname identity-only",SRC)
  self.assertIn("flushowner+tombowner: unguarded tag!=session",SRC)
  self.assertIn("const C='devon-v99';",SRC)
  self.assertIn("snapdedupe+retryok+ownerguard-v49",SRC)
  self.assertIn("pendown+retryrearm+floorverify-v50",SRC)
  self.assertIn("sweepverify+pendscan+retrybind+spendverify-v51",SRC)
  self.assertIn("sweepverify guard sweep cur-proven opposite fallback",SRC)
  self.assertIn("pendscan pending guard scan getfail retried",SRC)
  self.assertIn("retrybind armed retry entry session-bound reservation",SRC)
  self.assertIn("spendverify sentinel spend del retried",SRC)
  self.assertIn("pendtag+pendkeep+flushget+guardscan-v52",SRC)
  self.assertIn("pendleg+sessget+switchget+gateget-v53",SRC)
  self.assertIn("pendleg uniform pend:target session-leg flip preserves",SRC)
  self.assertIn("sessget session-leg session/guard/outbox getfail retried",SRC)
  self.assertIn("switchget switch prev/guard/verify getfail retried",SRC)
  self.assertIn("gateget gate switchseq/switchsession/applied/fam getfail retried",SRC)
  self.assertIn("pendtag cross-owner pending guard encodes target",SRC)
  self.assertIn("pendkeep blocked flush preserves pending box",SRC)
  self.assertIn("pendkeep mem-blocked flush preserves",SRC)
  self.assertIn("flushget flush guard/session/outbox getfail retried",SRC)
  self.assertIn("guardscan guard cur-scan getfail retried",SRC)
  self.assertIn("pendown switch pending same-owner preserves own guard",SRC)
  self.assertIn("retryrearm dispatch-fail applied unreadable",SRC)
  self.assertIn("floorverify switchseq re-read verify",SRC)
  self.assertIn("guardclean opposite sentinel overwritten first",SRC)
  self.assertIn("pendbranch pending-branch landing consumes retry entry",SRC)
  self.assertIn("snapdedupe snapshot-ingress exact id twin",SRC)
  self.assertIn("retryok unrecord-fail same-seq retry",SRC)
  self.assertIn("totalclear guard total-fail",SRC)
  self.assertIn("ownerkeep owner-tagged box never flip-cleared",SRC)
  self.assertIn("altevict oldest non-committed",SRC)
  self.assertIn("flushprune all-done flush prunes",SRC)
  self.assertIn("ownguard same-owner leg guard encodes owner",SRC)
  self.assertIn("floorget+guardget+legget+sessputget-v54",SRC)
  self.assertIn("floorget floor/claim/record/gate verify getfail retried",SRC)
  self.assertIn("guardget guard landed/cleanup + totalclear verify getfail retried",SRC)
  self.assertIn("legget unrecord/applied/outboxok verify getfail retried",SRC)
  self.assertIn("sessputget session-put verify getfail retried",SRC)
  self.assertIn("pushget+showndel+sentgone-v55",SRC)
  self.assertIn("pushget showPending session/shown getfail retried",SRC)
  self.assertIn("showndel switch shown-clear session getfail retried",SRC)
  self.assertIn("sentgone sentinel-gone verify getfail retried",SRC)
  self.assertNotIn("kvGet('session')",SRC)
  self.assertNotIn("kvGet('shown')",SRC)
  self.assertIn("pendspend+shownput+leftput-v56",SRC)
  self.assertIn("pendspend same-session pend guard spends only on committed mac proof",SRC)
  self.assertIn("shownput ledger persist session-unknown still writes",SRC)
  self.assertIn("leftput flush left-box put retried",SRC)
  self.assertIn("pendempty+sentdel+leftdel-v57",SRC)
  self.assertIn("pendempty restart pend:session/generic guard proven-empty",SRC)
  self.assertIn("sentdel sentinel spend del persistent-fail overwrite-empty",SRC)
  self.assertIn("leftdel all-done left put persistent-fail del fallback",SRC)
  self.assertIn("partialdone+shownalt+spentmark-v58",SRC)
  self.assertIn("partialdone mac+sess-bound done ledger filters",SRC)
  self.assertIn("shownalt shown put persistent-fail shown2/shown3 fallback",SRC)
  self.assertIn("spentmark del+put guard stack authorized spend marker",SRC)
  self.assertIn("donealt+spentalt+shownalt4-v59",SRC)
  self.assertIn("donealt done/done2/done3 mac+sess-bound ledgers union-read",SRC)
  self.assertIn("spentalt marker put persistent-fail outboxspent2 verified fallback",SRC)
  self.assertIn("shownalt4 shown+shown2+shown3 put persistent-fail shown4 fallback",SRC)
  self.assertIn("donealt2+spentalt2+shownalt5-v60",SRC)
  self.assertIn("donealt2 done-ledger triple-put persistent-fail outboxdone4",SRC)
  self.assertIn("spentalt2 marker double-put persistent-fail outboxspent3",SRC)
  self.assertIn("shownalt5 shown+shown2+shown3+shown4 put persistent-fail shown5",SRC)
  self.assertIn("donealt3+spentalt3+shownalt6-v61",SRC)
  self.assertIn("donealt3 done-ledger quad-put persistent-fail outboxdone5",SRC)
  self.assertIn("spentalt3 marker triple-put persistent-fail outboxspent4",SRC)
  self.assertIn("shownalt6 shown+shown2+shown3+shown4+shown5 put persistent-fail shown6",SRC)
  self.assertIn("donealt4+spentalt4+shownalt7-v62",SRC)
  self.assertIn("donealt4 done-ledger quint-put persistent-fail outboxdone6",SRC)
  self.assertIn("spentalt4 marker quad-put persistent-fail outboxspent5",SRC)
  self.assertIn("shownalt7 shown+shown2+shown3+shown4+shown5+shown6 put persistent-fail shown7",SRC)
  self.assertIn("donealt5+spentalt5+shownalt8-v63",SRC)
  self.assertIn("donealt5 done-ledger sext-put persistent-fail outboxdone7",SRC)
  self.assertIn("spentalt5 marker quint-put persistent-fail outboxspent6",SRC)
  self.assertIn("shownalt8 shown+shown2+shown3+shown4+shown5+shown6+shown7 put persistent-fail shown8",SRC)
  self.assertIn("donealt6+spentalt6+shownalt9-v64",SRC)
  self.assertIn("donealt6 done-ledger sept-put persistent-fail outboxdone8",SRC)
  self.assertIn("spentalt6 marker sext-put persistent-fail outboxspent7",SRC)
  self.assertIn("shownalt9 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8 put persistent-fail shown9",SRC)
  self.assertIn("donealt7+spentalt7+shownalt10-v65",SRC)
  self.assertIn("donealt7 done-ledger oct-put persistent-fail outboxdone9",SRC)
  self.assertIn("spentalt7 marker sept-put persistent-fail outboxspent8",SRC)
  self.assertIn("shownalt10 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9 put persistent-fail shown10",SRC)
  self.assertIn("donealt8+spentalt8+shownalt11-v66",SRC)
  self.assertIn("donealt8 done-ledger non-put persistent-fail outboxdone10",SRC)
  self.assertIn("spentalt8 marker oct-put persistent-fail outboxspent9",SRC)
  self.assertIn("shownalt11 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10 put persistent-fail shown11",SRC)
  self.assertIn("donealt9+spentalt9+shownalt12-v67",SRC)
  self.assertIn("donealt9 done-ledger dec-put persistent-fail outboxdone11",SRC)
  self.assertIn("spentalt9 marker non-put persistent-fail outboxspent10",SRC)
  self.assertIn("shownalt12 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11 put persistent-fail shown12",SRC)
  self.assertIn("donealt10+spentalt10+shownalt13-v68",SRC)
  self.assertIn("donealt10 done-ledger undec-put persistent-fail outboxdone12",SRC)
  self.assertIn("spentalt10 marker dec-put persistent-fail outboxspent11",SRC)
  self.assertIn("shownalt13 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12 put persistent-fail shown13",SRC)
  self.assertIn("donealt11+spentalt11+shownalt14-v69",SRC)
  self.assertIn("donealt11 done-ledger tredec-put persistent-fail outboxdone13",SRC)
  self.assertIn("spentalt11 marker undec-put persistent-fail outboxspent12",SRC)
  self.assertIn("shownalt14 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13 put persistent-fail shown14",SRC)
  self.assertIn("donealt12+spentalt12+shownalt15-v70",SRC)
  self.assertIn("donealt12 done-ledger quattuordec-put persistent-fail outboxdone14",SRC)
  self.assertIn("spentalt12 marker duodec-put persistent-fail outboxspent13",SRC)
  self.assertIn("shownalt15 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14 put persistent-fail shown15",SRC)
  self.assertIn("donealt13+spentalt13+shownalt16-v71",SRC)
  self.assertIn("donealt13 done-ledger quindec-put persistent-fail outboxdone15",SRC)
  self.assertIn("spentalt13 marker tredec-put persistent-fail outboxspent14",SRC)
  self.assertIn("shownalt16 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15 put persistent-fail shown16",SRC)
  self.assertIn("donealt14+spentalt14+shownalt17-v72",SRC)
  self.assertIn("donealt14 done-ledger sexdec-put persistent-fail outboxdone16",SRC)
  self.assertIn("spentalt14 marker quattuordec-put persistent-fail outboxspent15",SRC)
  self.assertIn("shownalt17 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16 put persistent-fail shown17",SRC)
  self.assertIn("donealt15+spentalt15+shownalt18-v73",SRC)
  self.assertIn("donealt15 done-ledger septdec-put persistent-fail outboxdone17",SRC)
  self.assertIn("spentalt15 marker quindec-put persistent-fail outboxspent16",SRC)
  self.assertIn("shownalt18 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17 put persistent-fail shown18",SRC)
  self.assertIn("donealt16+spentalt16+shownalt19-v74",SRC)
  self.assertIn("donealt16 done-ledger octodec-put persistent-fail outboxdone18",SRC)
  self.assertIn("spentalt16 marker sexdec-put persistent-fail outboxspent17",SRC)
  self.assertIn("shownalt19 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18 put persistent-fail shown19",SRC)
  self.assertIn("donealt17+spentalt17+shownalt20-v75",SRC)
  self.assertIn("donealt17 done-ledger novemdec-put persistent-fail outboxdone19",SRC)
  self.assertIn("spentalt17 marker septdec-put persistent-fail outboxspent18",SRC)
  self.assertIn("shownalt20 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19 put persistent-fail shown20",SRC)
  self.assertIn("donealt18+spentalt18+shownalt21-v76",SRC)
  self.assertIn("donealt18 done-ledger vigint-put persistent-fail outboxdone20",SRC)
  self.assertIn("spentalt18 marker octodec-put persistent-fail outboxspent19",SRC)
  self.assertIn("shownalt21 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20 put persistent-fail shown21",SRC)
  self.assertIn("donealt19+spentalt19+shownalt22-v77",SRC)
  self.assertIn("donealt19 done-ledger unvigint-put persistent-fail outboxdone21",SRC)
  self.assertIn("spentalt19 marker novemdec-put persistent-fail outboxspent20",SRC)
  self.assertIn("shownalt22 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21 put persistent-fail shown22",SRC)
  self.assertIn("donealt20+spentalt20+shownalt23-v78",SRC)
  self.assertIn("donealt20 done-ledger duovigint-put persistent-fail outboxdone22",SRC)
  self.assertIn("spentalt20 marker vigint-put persistent-fail outboxspent21",SRC)
  self.assertIn("shownalt23 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22 put persistent-fail shown23",SRC)
  self.assertIn("donealt21+spentalt21+shownalt24-v79",SRC)
  self.assertIn("donealt21 done-ledger trevigint-put persistent-fail outboxdone23",SRC)
  self.assertIn("spentalt21 marker unvigint-put persistent-fail outboxspent22",SRC)
  self.assertIn("shownalt24 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23 put persistent-fail shown24",SRC)
  self.assertIn("donealt22+spentalt22+shownalt25-v80",SRC)
  self.assertIn("donealt22 done-ledger quattuorvigint-put persistent-fail outboxdone24",SRC)
  self.assertIn("spentalt22 marker duovigint-put persistent-fail outboxspent23",SRC)
  self.assertIn("shownalt25 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24 put persistent-fail shown25",SRC)
  self.assertIn("donealt23+spentalt23+shownalt26-v81",SRC)
  self.assertIn("donealt23 done-ledger quinvigint-put persistent-fail outboxdone25",SRC)
  self.assertIn("spentalt23 marker trevigint-put persistent-fail outboxspent24",SRC)
  self.assertIn("shownalt26 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25 put persistent-fail shown26",SRC)
  self.assertIn("donealt24+spentalt24+shownalt27-v82",SRC)
  self.assertIn("donealt24 done-ledger sexvigint-put persistent-fail outboxdone26",SRC)
  self.assertIn("spentalt24 marker quattuorvigint-put persistent-fail outboxspent25",SRC)
  self.assertIn("shownalt27 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26 put persistent-fail shown27",SRC)
  self.assertIn("donealt25+spentalt25+shownalt28-v83",SRC)
  self.assertIn("donealt25 done-ledger septvigint-put persistent-fail outboxdone27",SRC)
  self.assertIn("spentalt25 marker quinvigint-put persistent-fail outboxspent26",SRC)
  self.assertIn("shownalt28 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27 put persistent-fail shown28",SRC)
  self.assertIn("donealt26+spentalt26+shownalt29-v84",SRC)
  self.assertIn("donealt26 done-ledger octovigint-put persistent-fail outboxdone28",SRC)
  self.assertIn("spentalt26 marker sexvigint-put persistent-fail outboxspent27",SRC)
  self.assertIn("shownalt29 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28 put persistent-fail shown29",SRC)
  self.assertIn("donealt27+spentalt27+shownalt30-v85",SRC)
  self.assertIn("donealt27 done-ledger novemvigint-put persistent-fail outboxdone29",SRC)
  self.assertIn("spentalt27 marker septvigint-put persistent-fail outboxspent28",SRC)
  self.assertIn("shownalt30 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29 put persistent-fail shown30",SRC)
  self.assertIn("donealt28+spentalt28+shownalt31-v86",SRC)
  self.assertIn("donealt28 done-ledger trigint-put persistent-fail outboxdone30",SRC)
  self.assertIn("spentalt28 marker octovigint-put persistent-fail outboxspent29",SRC)
  self.assertIn("shownalt31 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30 put persistent-fail shown31",SRC)
  self.assertIn("donealt29+spentalt29+shownalt32-v87",SRC)
  self.assertIn("donealt29 done-ledger untrigint-put persistent-fail outboxdone31",SRC)
  self.assertIn("spentalt29 marker novemvigint-put persistent-fail outboxspent30",SRC)
  self.assertIn("shownalt32 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31 put persistent-fail shown32",SRC)
  self.assertIn("donealt30+spentalt30+shownalt33-v88",SRC)
  self.assertIn("donealt30 done-ledger duotrigint-put persistent-fail outboxdone32",SRC)
  self.assertIn("spentalt30 marker trigint-put persistent-fail outboxspent31",SRC)
  self.assertIn("shownalt33 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32 put persistent-fail shown33",SRC)
  self.assertIn("donealt31+spentalt31+shownalt34-v89",SRC)
  self.assertIn("donealt31 done-ledger tritrigint-put persistent-fail outboxdone33",SRC)
  self.assertIn("spentalt31 marker untrigint-put persistent-fail outboxspent32",SRC)
  self.assertIn("shownalt34 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33 put persistent-fail shown34",SRC)
  self.assertIn("donealt32+spentalt32+shownalt35-v90",SRC)
  self.assertIn("donealt32 done-ledger quadtrigint-put persistent-fail outboxdone34",SRC)
  self.assertIn("spentalt32 marker duotrigint-put persistent-fail outboxspent33",SRC)
  self.assertIn("shownalt35 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34 put persistent-fail shown35",SRC)
  self.assertIn("donealt33+spentalt33+shownalt36-v91",SRC)
  self.assertIn("donealt33 done-ledger quintrigint-put persistent-fail outboxdone35",SRC)
  self.assertIn("spentalt33 marker tritrigint-put persistent-fail outboxspent34",SRC)
  self.assertIn("shownalt36 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35 put persistent-fail shown36",SRC)
  self.assertIn("donealt34+spentalt34+shownalt37-v92",SRC)
  self.assertIn("donealt34 done-ledger sextrigint-put persistent-fail outboxdone36",SRC)
  self.assertIn("spentalt34 marker quadtrigint-put persistent-fail outboxspent35",SRC)
  self.assertIn("shownalt37 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36 put persistent-fail shown37",SRC)
  self.assertIn("donealt35+spentalt35+shownalt38-v93",SRC)
  self.assertIn("donealt35 done-ledger septtrigint-put persistent-fail outboxdone37",SRC)
  self.assertIn("spentalt35 marker quintrigint-put persistent-fail outboxspent36",SRC)
  self.assertIn("shownalt38 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37 put persistent-fail shown38",SRC)
  self.assertIn("donealt36+spentalt36+shownalt39-v94",SRC)
  self.assertIn("donealt36 done-ledger octotrigint-put persistent-fail outboxdone38",SRC)
  self.assertIn("spentalt36 marker sextrigint-put persistent-fail outboxspent37",SRC)
  self.assertIn("shownalt39 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38 put persistent-fail shown39",SRC)
  self.assertIn("donealt37+spentalt37+shownalt40-v95",SRC)
  self.assertIn("donealt37 done-ledger novotrigint-put persistent-fail outboxdone39",SRC)
  self.assertIn("spentalt37 marker septtrigint-put persistent-fail outboxspent38",SRC)
  self.assertIn("shownalt40 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39 put persistent-fail shown40",SRC)
  self.assertIn("donealt38+spentalt38+shownalt41-v96",SRC)
  self.assertIn("donealt38 done-ledger quadragint-put persistent-fail outboxdone40",SRC)
  self.assertIn("spentalt38 marker octotrigint-put persistent-fail outboxspent39",SRC)
  self.assertIn("shownalt41 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40 put persistent-fail shown41",SRC)
  self.assertIn("donealt39+spentalt39+shownalt42-v97",SRC)
  self.assertIn("donealt39 done-ledger unoquadragint-put persistent-fail outboxdone41",SRC)
  self.assertIn("spentalt39 marker novotrigint-put persistent-fail outboxspent40",SRC)
  self.assertIn("shownalt42 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41 put persistent-fail shown42",SRC)
  self.assertIn("donealt40+spentalt40+shownalt43-v98",SRC)
  self.assertIn("donealt40 done-ledger duoquadragint-put persistent-fail outboxdone42",SRC)
  self.assertIn("spentalt40 marker quadragint-put persistent-fail outboxspent41",SRC)
  self.assertIn("shownalt43 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42 put persistent-fail shown43",SRC)
  self.assertIn("donealt41+spentalt41+shownalt44-v99",SRC)
  self.assertIn("donealt41 done-ledger trioquadragint-put persistent-fail outboxdone43",SRC)
  self.assertIn("spentalt41 marker unoquadragint-put persistent-fail outboxspent42",SRC)
  self.assertIn("shownalt44 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43 put persistent-fail shown44",SRC)
  self.assertIn("donealt42+spentalt42+shownalt45-v100",SRC)
  self.assertIn("donealt42 done-ledger quadriquadragint-put persistent-fail outboxdone44",SRC)
  self.assertIn("spentalt42 marker duoquadragint-put persistent-fail outboxspent43",SRC)
  self.assertIn("shownalt45 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44 put persistent-fail shown45",SRC)
  self.assertIn("donealt43+spentalt43+shownalt46-v101",SRC)
  self.assertIn("donealt43 done-ledger quinquadragint-put persistent-fail outboxdone45",SRC)
  self.assertIn("spentalt43 marker trioquadragint-put persistent-fail outboxspent44",SRC)
  self.assertIn("shownalt46 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45 put persistent-fail shown46",SRC)
  self.assertIn("donealt44+spentalt44+shownalt47-v102",SRC)
  self.assertIn("donealt44 done-ledger sexquadragint-put persistent-fail outboxdone46",SRC)
  self.assertIn("spentalt44 marker quadriquadragint-put persistent-fail outboxspent45",SRC)
  self.assertIn("shownalt47 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45+shown46 put persistent-fail shown47",SRC)
  self.assertIn("donealt45+spentalt45+shownalt48-v103",SRC)
  self.assertIn("donealt45 done-ledger septquadragint-put persistent-fail outboxdone47",SRC)
  self.assertIn("spentalt45 marker quinquadragint-put persistent-fail outboxspent46",SRC)
  self.assertIn("shownalt48 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45+shown46+shown47 put persistent-fail shown48",SRC)
  self.assertIn("donealt46+spentalt46+shownalt49-v104",SRC)
  self.assertIn("donealt46 done-ledger octoquadragint-put persistent-fail outboxdone48",SRC)
  self.assertIn("spentalt46 marker sexquadragint-put persistent-fail outboxspent47",SRC)
  self.assertIn("shownalt49 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45+shown46+shown47+shown48 put persistent-fail shown49",SRC)
  self.assertIn("donealt47+spentalt47+shownalt50-v105",SRC)
  self.assertIn("donealt47 done-ledger novemquadragint-put persistent-fail outboxdone49",SRC)
  self.assertIn("spentalt47 marker septquadragint-put persistent-fail outboxspent48",SRC)
  self.assertIn("shownalt50 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45+shown46+shown47+shown48+shown49 put persistent-fail shown50",SRC)
  self.assertIn("donealt48+spentalt48+shownalt51-v106",SRC)
  self.assertIn("donealt48 done-ledger quinquagint-put persistent-fail outboxdone50",SRC)
  self.assertIn("spentalt48 marker octoquadragint-put persistent-fail outboxspent49",SRC)
  self.assertIn("shownalt51 shown+shown2+shown3+shown4+shown5+shown6+shown7+shown8+shown9+shown10+shown11+shown12+shown13+shown14+shown15+shown16+shown17+shown18+shown19+shown20+shown21+shown22+shown23+shown24+shown25+shown26+shown27+shown28+shown29+shown30+shown31+shown32+shown33+shown34+shown35+shown36+shown37+shown38+shown39+shown40+shown41+shown42+shown43+shown44+shown45+shown46+shown47+shown48+shown49+shown50 put persistent-fail shown51",SRC)
  self.assertIn("spentalt2 pre-existing marker exact cover tolerates spend-write fault stack",SRC)
 def test_parse(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  scripts=re.findall(r"<script>(.*?)</script>",SRC,re.S)
  sw=SRC[SRC.index("const C='devon-v99';"):SRC.index('# --- Per-user Telegram')]
  sw=sw[:sw.rindex('"""')]
  for name,js in [("page",max(scripts,key=len)),("sw",sw)]:
   with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
    f.write(js);path=f.name
   r=subprocess.run([node,"--check",path],capture_output=True,text=True,timeout=30)
   self.assertEqual(r.returncode,0,name+": "+r.stderr[:500])
 def test_execution(self):
  node=shutil.which("node")
  if not node:self.skipTest("node unavailable")
  sw=SRC[SRC.index("const C='devon-v99';"):SRC.index('# --- Per-user Telegram')]
  sw=sw[:sw.rindex('"""')]
  js=IDB_FAKE+sw+"""
(async()=>{
 const assert=(c,m)=>{if(!c)throw new Error(m)};
 const msg=async d=>{let w;_handlers.message({data:d,source:{postMessage:()=>{}},waitUntil:p=>w=p});await w};
 let seq=Date.now()*1000;const nx=()=>seq+=10000;
 const reset=()=>{delete _idbStore.switchseq;delete _idbStore.switchsession;
  delete _idbStore.switchapplied;delete _idbStore.outboxblocked;
  delete _idbStore.outboxblocked2;delete _idbStore.outboxblocked3;_posts=[]};
 const ids=()=>_idbStore.outbox.map(m=>m.op_id);
 // sessionlegpin: restart same-session leg pins mac+owner, crafted session divergence clears
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 await msg({type:"session",session:"B",seq:nx()});
 _idbStore.session="C";let ts=false;
 try{await flushOutbox()}catch(e){ts=true}
 assert(ts&&_posts.length===0&&_idbStore.outbox.length===0,"sessionlegpin owner divergence");
 // canonmac: key-reorder legit-equivalent flush POSTs, never clears
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi",kind:"chat"}],seq:nx()});
 _idbStore.outbox=[{kind:"chat",text:"hi",op_id:"b1"}];
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="b1","canonmac key reorder");
 // singlesnap exotic legit: Date append POSTs ISO twin, never flush-clears
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"d1",when:new Date(0)}],seq:nx()});
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].when==="1970-01-01T00:00:00.000Z","singlesnap date twin "+JSON.stringify(_posts));
 // singlesnap append getter base: evil base dropped, new only, never launders
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi"}],seq:nx()});
 let _an=0;_idbStore.outbox=[{op_id:"b1",get text(){return ++_an<=0?"hi":"EVIL"}}];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"singlesnap append getter "+ids());
 // singlesnap: getter legit during snapshot, evil after, POST is snapshot
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi"}],seq:nx()});
 let _gn=0;_idbStore.outbox=[{op_id:"b1",get text(){return ++_gn<=2?"hi":"EVIL"}}];
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].text==="hi","singlesnap getter "+JSON.stringify(_posts));
 // contentauth TOFU: restart preserve pins mac, later crafted flush clears
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 await msg({type:"switch",session:"B",seq:nx()});
 _idbStore.outbox=[{op_id:"x"}];let tt=false;
 try{await flushOutbox()}catch(e){tt=true}
 assert(tt&&_posts.length===0&&_idbStore.outbox.length===0,"contentauth tofu preserve pin");
 // staleempty+tombowner flush-to-empty: tag nulled, crafted guarded box dropped
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await flushOutbox();
 assert(_posts.length===1&&_idbStore.outbox.length===0,"flush empty");
 _idbStore.outbox=[{op_id:"x"}];_idbStore.outboxblocked="1";
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"flush-empty stale tag "+ids());
 // staleempty quar-only write-fail: tag nulled unconditional
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.outbox=[{op_id:1n}];global._failPut="outbox";
 await flushOutbox();
 _idbStore.outbox=[{op_id:"x"}];_idbStore.outboxblocked="1";
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"quar stale tag "+ids());
 // exoticname: throwing-name + revoked-proxy distinct, dup deduped
 reset();_idbStore.session="B";_idbStore.outbox=[];
 const mk=()=>{const f=()=>1;Object.defineProperty(f,"name",
  {get(){throw new Error("name")}});return f};
 const f1=mk(),f2=mk();
 const r1=Proxy.revocable(()=>1,{});r1.revoke();
 const r2=Proxy.revocable(()=>2,{});r2.revoke();
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:f1},{op_id:f1},
  {op_id:f2},{op_id:r1.proxy},{op_id:r2.proxy}],seq:nx()});
 assert(_idbStore.outbox.length===2,"exoticname ids "+_idbStore.outbox.length); // revoked ser-quarantined, throwing-name distinct
 // flushowner: crafted session divergence clears, never POSTs
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.session="C";
 let threw=false;try{await flushOutbox()}catch(e){threw=true}
 assert(threw&&_posts.length===0&&_idbStore.outbox.length===0,
  "flushowner clear no POST");
 // legit same-owner flush still POSTs
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="B","legit flush");
 // appendveto: known-cross append drops base, no relabel cross POST
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"A",outbox:[{op_id:"a1"}],seq:nx()});
 _idbStore.session="B";
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b2"}],seq:nx()});
 assert(JSON.stringify(ids())==='["b2"]',"appendveto "+ids());
 // tombowner flush-to-empty write-fail: crafted session never re-POSTs
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 global._failPutN={k:"outbox",n:3};global._failDel={k:"outbox",n:99};await flushOutbox();global._failDel=null;
 assert(_posts.length===1&&_idbStore.outbox.length===1,"tomb setup");
 _idbStore.session="C";let t2=false;
 try{await flushOutbox()}catch(e){t2=true}
 assert(t2&&_posts.length===1&&_idbStore.outbox.length===0,"tomb flush clear");
 // non-array crafted box: flush quar disposal, no wedge
 reset();_idbStore.session="B";_idbStore.outbox="crafted";
 await flushOutbox();
 assert(Array.isArray(_idbStore.outbox)&&_idbStore.outbox.length===0,"non-array quar");

 // contentauth: crafted replacement under live tag, flush clears no POST
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.outbox=[{op_id:"x"}];let tc=false;
 try{await flushOutbox()}catch(e){tc=true}
 assert(tc&&_posts.length===0&&_idbStore.outbox.length===0,"contentauth flush "+_posts.length);
 // contentauth append: crafted base dropped, new only
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.outbox=[{op_id:"x"}];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"contentauth append "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="y","contentauth append flush");
 // contentauth preserve: crafted wiped
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.outbox=[{op_id:"x"}];
 await msg({type:"switch",session:"B",seq:nx()});
 assert(_idbStore.outbox.length===0,"contentauth preserve wipe "+ids());
 // contentauth legit append+preserve+flush still work
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b2"}],seq:nx()});
 await msg({type:"switch",session:"B",seq:nx()});
 assert(JSON.stringify(ids())==='["b1","b2"]',"contentauth legit keep "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops.length===2,"contentauth legit flush");
 // contentauth proven-empty: crafted after empty flush dropped on append
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await flushOutbox();_posts=[];
 _idbStore.outbox=[{op_id:"x"}];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"y"}],seq:nx()});
 assert(JSON.stringify(ids())==='["y"]',"contentauth empty append "+ids());

 // persnap: throwing/BigInt op drops only itself, siblings survive+POST
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"bad",get text(){throw new Error("x")}},{op_id:"big",v:1n},{op_id:"b2"}],seq:nx()});
 assert(JSON.stringify(ids())==='["b1","b2"]',"persnap siblings "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops.length===2,"persnap flush");
 // twindedupe: same op_id distinct content kept, exact twin collapses
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi"}],seq:nx()});
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b1",text:"yo"},{op_id:"b1",text:"hi"}],seq:nx()});
 assert(_idbStore.outbox.length===2&&_idbStore.outbox[1].text==="yo","twindedupe distinct "+JSON.stringify(_idbStore.outbox));
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops.length===2,"twindedupe flush both");
 // twindedupe post-snap Date/ISO exact twin collapses
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"d1",when:new Date(0)},{op_id:"d1",when:"1970-01-01T00:00:00.000Z"}],seq:nx()});
 assert(_idbStore.outbox.length===1,"twindedupe date twin "+JSON.stringify(_idbStore.outbox));
 // twindedupe retention: partial results keep both distinct twins
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi"},{op_id:"b1",text:"yo"}],seq:nx()});
 const _of=global.fetch;global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:[{status:"retry"},{status:"retry"}]})}};
 let _rt=false;try{await flushOutbox()}catch(e){_rt=true}global.fetch=_of;
 assert(_rt&&_idbStore.outbox.length===2,"twindedupe retention "+JSON.stringify(_idbStore.outbox));
 // baretxalt: bare-tx append abort restores prev legit box, flush POSTs it
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b2"}],seq:nx()});
 _idbStore.outbox=[{op_id:"b1"}]; // simulated abort of append write
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops.length===1&&_posts[0].ops[0].op_id==="b1","baretxalt abort prev "+JSON.stringify(_posts));
 // baretxalt crafted matching neither mac clears
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.outbox=[{op_id:"x"}];let _bt=false;
 try{await flushOutbox()}catch(e){_bt=true}
 assert(_bt&&_posts.length===0,"baretxalt crafted clears");

 // snapdedupe: snapshot exact twin collapses, distinct twin kept
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1",text:"hi"},{op_id:"b1",text:"hi"},{op_id:"b1",text:"yo"}],seq:nx()});
 assert(_idbStore.outbox.length===2,"snapdedupe "+JSON.stringify(_idbStore.outbox));
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops.length===2,"snapdedupe flush");
 // ownerkeep: outbox-leg B then fresh session leg B keeps owner-tagged box
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await msg({type:"session",session:"B",seq:nx()});
 assert(JSON.stringify(ids())==='["b1"]'&&_idbStore.session==="B","ownerkeep "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="B","ownerkeep flush");
 // ownguard: same-session leg guard spent by flush, legit POSTs not blocked-clear
 reset();_idbStore.session="B";_idbStore.outbox=[];
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="b1","ownguard flush "+JSON.stringify(_posts));
 // flushprune: all-done flush, crafted stale restore clears, no duplicate POST
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 await flushOutbox();assert(_posts.length===1,"flushprune setup");
 _idbStore.outbox=[{op_id:"b1"}];let _fp=false;
 try{await flushOutbox()}catch(e){_fp=true}
 assert(_fp&&_posts.length===1&&_idbStore.outbox.length===0,"flushprune stale");
 // retryok: getfail switch + unrecord put-fail, same-seq retry lands
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 const _rs=nx();global._failGetAfter={k:"outbox",skip:0,n:3};global._failApplied=true;global._failAppliedSkip=1;
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_rs});
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_rs});
 assert(_idbStore.session==="C"&&JSON.stringify(ids())==='["c1"]',"retryok "+_idbStore.session+" "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","retryok flush");
 // totalclear: re-read getfail + all guard puts fail, divergent box cleared, retry recovers
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 const _ts=nx();global._failGetAfter={k:"outbox",skip:1,n:3};
 global._failPutSet=new Set(["outboxblocked","outboxblocked2","outboxblocked3"]);
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_ts});
 global._failPutSet=null;
 assert(_idbStore.session==="B"&&_idbStore.outbox.length===0,"totalclear "+_idbStore.session+" "+ids());
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_ts});
 assert(_idbStore.session==="C"&&JSON.stringify(ids())==='["c1"]',"totalclear retry");
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","totalclear flush");
 // altevict: first-ever box evicted after cap adds, crafted restore clears
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b0"}],seq:nx()});
 for(let i=1;i<=70;i++)await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b"+i}],seq:nx()});
 _idbStore.outbox=[{op_id:"b0"}];let _ae=false;
 try{await flushOutbox()}catch(e){_ae=true}
 assert(_ae&&_posts.length===0,"altevict stale first");

 // sweepverify: double-opposite pre-mixed + sweep del fail once, retried clean
 reset();_idbStore.outboxblocked="1";_idbStore.outboxblocked2="1";
 global._failDel={k:"outboxblocked2",n:1};
 assert(await _guardPut("own:B")===true,"sweepverify del retry");
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].filter(v=>v).join()==="own:B","sweepverify single "+JSON.stringify(_idbStore));
 // sweepverify: sweep getfail falls back to cur-proven opposite, deletes verified
 reset();_idbStore.outboxblocked="1";_idbStore.outboxblocked2="1";
 global._failGetAfter={k:"outboxblocked2",skip:1};
 assert(await _guardPut("own:B")===true,"sweepverify getfail fallback");
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].filter(v=>v).join()==="own:B","sweepverify getfail single");
 // sweepverify: persistent del fail never returns true over mixed guard
 reset();_idbStore.outboxblocked="1";_idbStore.outboxblocked2="1";
 global._failDel={k:"outboxblocked2",n:99};
 assert(await _guardPut("own:B")===false,"sweepverify unproven false");
 global._failDel=null;
 // pendscan cross-owner: scan getfail retried, proven own:B never own:C guard
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="own:B";
 global._failGetAfter={k:"outboxblocked",skip:0};
 await _setPending("switch","C");_clearPending();
 assert(![_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].includes("own:C"),"pendscan cross no own:C "+JSON.stringify(_idbStore));
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].includes("pend:C"),"pendtag cross guard pend:C");
 // pendscan same-owner: scan getfail retried, own:B preserved
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="own:B";
 global._failGetAfter={k:"outboxblocked",skip:0};
 await _setPending("switch","B");_clearPending();
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].filter(v=>v).join()==="own:B","pendscan same own preserved");
 // retrybind: claim-fail armed for C, diff-session D first-apply dropped, C retry lands once
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 const _bs=nx();global._failPut="switchsession";
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_bs});
 await msg({type:"switch",session:"D",outbox:[{op_id:"d1"}],seq:_bs});
 assert(_idbStore.session==="B"&&JSON.stringify(ids())==='["b1"]',"retrybind diff dropped "+_idbStore.session+" "+ids());
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:_bs});
 assert(_idbStore.session==="C"&&JSON.stringify(ids())==='["c1"]',"retrybind owner lands "+_idbStore.session+" "+ids());
 await msg({type:"switch",session:"C",outbox:[{op_id:"c2"}],seq:_bs});
 assert(JSON.stringify(ids())==='["c1"]',"retrybind replay dropped "+ids());
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C"&&_posts[0].ops[0].op_id==="c1","retrybind flush");
 // spendverify: own-guard flush spend del fail once retried, legit POSTs
 reset();_idbStore.session="C";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b9"}],seq:nx()});
 _idbStore.outboxblocked2="own:B";global._failDel={k:"outboxblocked2",n:1};
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="b9","spendverify flush "+JSON.stringify(_posts));

 // pendtag+pendkeep: cross pending C guard pend:C, restart flush preserves, switch recovers
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="own:B";
 global._failGetAfter={k:"outbox",skip:1,n:3};
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].includes("pend:C"),"pendtag guard "+JSON.stringify(_idbStore));
 assert(JSON.stringify(ids())==='["c1"]'&&_idbStore.session==="B","pendtag box/session "+ids());
 _clearPending();let _pk=false;try{await flushOutbox()}catch(e){_pk=true}
 assert(_pk&&_posts.length===0&&JSON.stringify(ids())==='["c1"]',"pendkeep restart preserve "+ids());
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C"&&_posts[0].ops[0].op_id==="c1","pendkeep switch recover "+JSON.stringify(_posts));
 // pendkeep own:cross leg guard restart flush preserves, switch recovers
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="own:B";
 let _pk2=false;try{await flushOutbox()}catch(e){_pk2=true}
 assert(_pk2&&_posts.length===0&&JSON.stringify(ids())==='["b1"]',"pendkeep own cross preserve "+ids());
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="B","pendkeep own recover");
 // pendkeep mem-blocked flush preserves pending box
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"c1"}];_memBlocked=true;
 let _pk3=false;try{await flushOutbox()}catch(e){_pk3=true}
 assert(_pk3&&_posts.length===0&&JSON.stringify(ids())==='["c1"]',"pendkeep mem preserve "+ids());
 _memBlocked=false;_boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 // flushget: guard/session/outbox transient getfail retried, legit POSTs
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="own:B";
 global._failGetAfter={k:"outboxblocked",skip:0};await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="b1","flushget guard retry");
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"outbox",skip:0};await flushOutbox();
 assert(_posts.length===1,"flushget outbox retry");
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];_boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"session",skip:0};await flushOutbox();
 assert(_posts.length===1,"flushget session retry");
 // guardscan: cur-scan getfail retried, opposite ordering proof kept, single guard
 reset();_idbStore.outboxblocked="1";_idbStore.outboxblocked2="1";
 global._failGetAfter={k:"outboxblocked2",skip:0};
 assert(await _guardPut("own:B")===true,"guardscan retry true");
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].filter(v=>v).join()==="own:B","guardscan single");

 // pendtag leg contrary own:C snapshot verify getfail guard pend:B preserve
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"c1"}];_idbStore.outboxblocked="own:C";
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"outbox",skip:0,n:3};
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 assert([_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].includes("pend:B"),"pendtag leg contrary "+JSON.stringify(_idbStore));
 _clearPending();let _pc=false;try{await flushOutbox()}catch(e){_pc=true}
 assert(_pc&&_posts.length===0&&JSON.stringify(ids())==='["b1"]',"pendtag leg contrary preserve "+ids());

 // pendleg: uniform pend:C session-leg-only flip preserves box+guard, legs recover
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"c1"}];_idbStore.outboxblocked="pend:C";
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_clearPending();
 await msg({type:"session",session:"C",seq:nx()});
 assert(_idbStore.session==="C"&&JSON.stringify(ids())==='["c1"]',"pendleg preserve "+_idbStore.session+" "+ids());
 let _pl=false;try{await flushOutbox()}catch(e){_pl=true}
 assert(_pl&&_posts.length===0&&JSON.stringify(ids())==='["c1"]',"pendleg flush preserve");
 const _pls=nx();await msg({type:"outbox",session:"C",outbox:[{op_id:"c1"}],seq:_pls});
 await msg({type:"session",session:"C",seq:_pls});await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","pendleg recover "+JSON.stringify(_posts));
 // pendleg contrary: pend:B box c1 session leg B preserves never POSTs cross
 reset();_idbStore.session="A";_idbStore.outbox=[{op_id:"c1"}];_idbStore.outboxblocked="pend:B";
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 await msg({type:"session",session:"B",seq:nx()});
 let _pl2=false;try{await flushOutbox()}catch(e){_pl2=true}
 assert(_pl2&&_posts.length===0&&JSON.stringify(ids())==='["c1"]',"pendleg contrary preserve");
 // sessget: guard getfail transient flip leg lands; persistent abort preserve+retry
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"outboxblocked",skip:0,n:2};
 await msg({type:"session",session:"C",seq:nx()});
 assert(_idbStore.session==="C"&&_idbStore.outbox.length===0,"sessget transient flip");
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 const _sgs=nx();global._failGetAfter={k:"outboxblocked",skip:0,n:99};
 await msg({type:"session",session:"C",seq:_sgs});
 assert(_idbStore.session==="B"&&JSON.stringify(ids())==='["b1"]',"sessget persistent preserve "+_idbStore.session+" "+ids());
 global._failGetAfter=null;
 await msg({type:"session",session:"C",seq:_sgs});
 assert(_idbStore.session==="C"&&_idbStore.outbox.length===0,"sessget retry flip");
 // switchget: chk getfail x2 snapshot lands POSTs; guard getfail x2 append base kept
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b0"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"outbox",skip:1,n:2};
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","switchget chk lands");
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 global._failGetAfter={k:"outboxblocked",skip:0,n:2};
 await msg({type:"switch",session:"B",outboxAppend:[{op_id:"b2"}],seq:nx()});
 assert(JSON.stringify(ids())==='["b1","b2"]',"switchget append base "+ids());
 // gateget: switchseq getfail x2 switch lands
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b0"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();
 global._failGetAfter={k:"switchseq",skip:0,n:2};
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","gateget switch lands");

 // floorget: switchseq/claim/record verify getfail x2 switch lands POSTs
 for(const [k,skip] of [["switchseq",1],["switchsession",1],["switchapplied",0]]){
  reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b0"}];
  _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
  global._failGetAfter={k,skip,n:2};
  await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});await flushOutbox();
  assert(_posts.length===1&&_posts[0].session==="C","floorget "+k+" lands "+JSON.stringify(_posts));}
 // floorget gateOk verify getfail x2 equal-seq session leg spends guard
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b0"}],seq:nx()});
 const _fgs=nx();await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:_fgs});
 global._failGetAfter={k:"switchapplied",skip:1,n:2};
 await msg({type:"session",session:"B",seq:_fgs});
 assert(![_idbStore.outboxblocked,_idbStore.outboxblocked2,_idbStore.outboxblocked3].includes("own:B"),"floorget gateOk guard spent");
 await flushOutbox();assert(_posts.length===1,"floorget gateOk POST");
 // legget: ea10 applied getfail x2 leg lands, session leg POSTs no wedge
 reset();_idbStore.session="A";_idbStore.outbox=[];
 await msg({type:"switch",session:"B",outbox:[{op_id:"b0"}],seq:nx()});_posts=[];
 const _lgs=nx();global._failGetAfter={k:"switchapplied",skip:2,n:2};
 await msg({type:"outbox",session:"B",outbox:[{op_id:"b1"}],seq:_lgs});
 await msg({type:"session",session:"B",seq:_lgs});await flushOutbox();
 assert(_posts.length===1&&_posts[0].ops[0].op_id==="b1","legget ea10 legs POST "+JSON.stringify(_posts));
 // guardget: landed verify getfail x2 guard lands first store single
 reset();global._failGetAfter={k:"outboxblocked",skip:1,n:2};
 assert(await _guardPut("own:B")===true,"guardget landed true");
 assert(_idbStore.outboxblocked==="own:B"&&!_idbStore.outboxblocked2&&!_idbStore.outboxblocked3,"guardget single first store");
 // sessputget: switch session-put verify getfail x2 lands no rollback
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b0"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 global._failGetAfter={k:"session",skip:2,n:2};
 await msg({type:"switch",session:"C",outbox:[{op_id:"c1"}],seq:nx()});await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="C","sessputget switch lands");
 // sessputget: session-leg flip verify getfail x2 clean, flush not mem-wedged
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 global._failGetAfter={k:"session",skip:1,n:2};
 await msg({type:"session",session:"C",seq:nx()});await flushOutbox();
 assert(_idbStore.session==="C"&&_posts.length===0,"sessputget leg flip clean");

 // pushget: initial session + shown ledger getfail x2, duplicate suppressed ack sent
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _idbStore.shown={sess:"B",ids:{n1:Date.now()}};
 const _notes=[];const _push=[];
 self.registration.showNotification=async t=>{_notes.push(t)};
 const _oldFetch=global.fetch;
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);_push.push(b);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n1",title:"T1",body:"b"},{id:"n2",title:"T2",body:"b"}]}:{ok:true}}};
 global._failGetAfter={k:"session",skip:0,n:2};
 await showPending();
 assert(_notes.join()==="T2"&&_push.filter(p=>p.action==="ack").length===1,"pushget initial shown "+JSON.stringify(_notes));
 global._failGetAfter={k:"shown",skip:0,n:2};
 _notes.length=0;await showPending();
 assert(_notes.length===0,"pushget shown x2 no duplicate "+JSON.stringify(_notes));
 // pushget shown persistent: no show/ack, ledger intact, recovery acks
 global._failGetAfter={k:"shown",skip:0,n:99};
 const _ack0=_push.filter(p=>p.action==="ack").length;
 await showPending();
 assert(_notes.length===0&&_push.filter(p=>p.action==="ack").length===_ack0&&!!_idbStore.shown.ids.n2,"pushget shown persistent preserve");
 global._failGetAfter=null;await showPending();
 assert(_push.filter(p=>p.action==="ack").length===_ack0+1,"pushget shown recovery ack");
 global.fetch=_oldFetch;
 // showndel: same-session switch session getfail x2 at shown-clear keeps ledger
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b0"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _idbStore.shown={sess:"B",ids:{n1:Date.now()}};
 global._failGetAfter={k:"session",skip:1,n:2};
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 assert(!!(_idbStore.shown&&_idbStore.shown.ids.n1),"showndel ledger kept");
 // sentgone: sentinel getfail x2 empty still true
 reset();global._failGetAfter={k:"outboxblocked",skip:0,n:2};
 assert(await _sentGone()===true,"sentgone x2 true");

 // pendspend: stale pend:B mac-proven flush POSTs; crafted A box preserve
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="pend:B";
 await flushOutbox();
 assert(_posts.length===1&&_posts[0].session==="B"&&!_idbStore.outboxblocked,"pendspend mac-proven POST "+JSON.stringify(_posts));
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outbox=[{op_id:"a1"}];_idbStore.outboxblocked="pend:B";
 let _err56=null;try{await flushOutbox()}catch(e){_err56=e}
 assert(!!_err56&&_posts.length===0,"pendspend crafted preserve");
 delete _idbStore.outboxblocked;
 // shownput: shown put fail x2 ledger persisted; persist session-unknown writes
 reset();delete _idbStore.shown;_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 const _notes56=[];const _push56=[];
 self.registration.showNotification=async t=>{_notes56.push(t)};
 const _oldFetch56=global.fetch;
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);_push56.push(b);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n1",title:"T1",body:"b"}]}:{ok:true}}};
 global._failPutN={k:"shown",n:2};
 await showPending();
 assert(_notes56.join()==="T1"&&!!(_idbStore.shown&&_idbStore.shown.ids.n1),"shownput put x2 ledger");
 delete _idbStore.shown;_notes56.length=0;
 global._failGetAfter={k:"session",skip:3,n:99};
 await showPending();
 assert(_notes56.join()==="T1"&&!!(_idbStore.shown&&_idbStore.shown.ids.n1),"shownput persist unknown ledger");
 global._failGetAfter=null;_notes56.length=0;await showPending();
 assert(_notes56.length===0,"shownput recovery no duplicate "+JSON.stringify(_notes56));
 global.fetch=_oldFetch56;
 // leftput: partial flush outbox put fail x2 left only, done not re-POSTed
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of256=global.fetch;
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);_posts.push(b);
  return{ok:true,json:async()=>({results:b.ops.map((o,i)=>({status:i===0?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:2};
 let _e256=null;try{await flushOutbox()}catch(e){_e256=e}
 assert(_idbStore.outbox.map(m=>m.op_id).join()==="b2","leftput left only "+JSON.stringify(_idbStore.outbox));
 global.fetch=_of256;

 // pendempty: restart pend:B/generic empty box spends; nonempty preserve
 reset();_idbStore.session="B";_idbStore.outbox=[];_idbStore.outboxblocked="pend:B";
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await flushOutbox();
 assert(!_idbStore.outboxblocked,"pendempty pend empty spends");
 _idbStore.outboxblocked="1";await flushOutbox();
 assert(!_idbStore.outboxblocked,"pendempty generic empty spends");
 _idbStore.outbox=[{op_id:"b1"}];_idbStore.outboxblocked="pend:B";
 let _e57=null;try{await flushOutbox()}catch(e){_e57=e}
 assert(!!_e57&&_posts.length===0,"pendempty nonempty preserve");
 delete _idbStore.outboxblocked;
 // sentdel: own:B del persistent fail overwrite-empty POSTs
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";global._failDel={k:"outboxblocked",n:99};
 await flushOutbox();
 assert(_posts.length===1&&!_idbStore.outboxblocked,"sentdel del-fail POSTs "+JSON.stringify(_posts));
 global._failDel=null;
 // leftdel: all-done outbox put persistent fail del fallback, no repost
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];global._failPutN={k:"outbox",n:99};
 await flushOutbox();
 assert(_posts.length===1&&!_idbStore.outbox,"leftdel del empty "+JSON.stringify(_idbStore.outbox));
 global._failPutN=null;await flushOutbox();
 assert(_posts.length===1,"leftdel no repost");

 // partialdone: partial left put persistent, done never re-POSTs
 reset();_idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of58=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","partialdone done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global.fetch=_of58;
 // spentmark: own guard del+put persistent spend marker POSTs
 reset();delete _idbStore.outboxdone;delete _idbStore.outboxdone2;delete _idbStore.outboxspent;
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked"]);
 await flushOutbox();
 assert(_posts.length===1,"spentmark del+put POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent;
 // shownalt: shown put persistent shown2 fallback, no dup
 reset();_idbStore.session="B";delete _idbStore.shown;delete _idbStore.shown2;delete _idbStore.shown3;
 let _notes58=0;const _on58=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T58")_notes58++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n58",title:"T58",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown"]);
 await showPending();await showPending();
 assert(_notes58===1,"shownalt no dup "+_notes58);
 global._failPutSet=null;global.fetch=_of58;self.registration.showNotification=_on58;

 // donealt: done+done2 put persistent done3 ledger, done never re-POSTs
 reset();delete _idbStore.outboxdone;delete _idbStore.outboxdone2;delete _idbStore.outboxdone3;
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of59=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of59;
 // spentalt: marker put persistent spent2 fallback POSTs
 reset();delete _idbStore.outboxspent;delete _idbStore.outboxspent2;
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt spent2 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent2;
 // shownalt4: shown+2+3 put persistent shown4 fallback, no dup
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4"])delete _idbStore[k];
 let _notes59=0;const _on59=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T59")_notes59++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n59",title:"T59",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3"]);
 await showPending();await showPending();
 assert(_notes59===1,"shownalt4 no dup "+_notes59);
 global._failPutSet=null;global.fetch=_of59;self.registration.showNotification=_on59;

 // donealt2: done+done2+done3 put persistent done4 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of60=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt2 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of60;
 // spentalt2: marker+spent2 put persistent spent3 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt2 spent3 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent3;
 // shownalt5: shown+2+3+4 put persistent shown5 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5"])delete _idbStore[k];
 let _notes60=0;const _on60=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T60")_notes60++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n60",title:"T60",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4"]);
 await showPending();await showPending();
 assert(_notes60===1,"shownalt5 no dup "+_notes60);
 _idbStore.session="C";await showPending();
 assert(_notes60===2,"shownalt5 cross-session shows "+_notes60);
 global._failPutSet=null;global.fetch=_of60;self.registration.showNotification=_on60;

 // spentalt2 pre-existing spent3 exact cover, spend-write fault stack POSTs
 reset();for(const k of["outboxspent","outboxspent2"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";_idbStore.outboxspent3={vals:["own:B"]};
 global._failDel={k:"outboxblocked",n:99};
 global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt2 pre-existing marker POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent3;

 // donealt3: done..done4 put persistent done5 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of61=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt3 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of61;
 // spentalt3: marker+spent2+spent3 put persistent spent4 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt3 spent4 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent4;
 // shownalt6: shown..shown5 put persistent shown6 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6"])delete _idbStore[k];
 let _notes61=0;const _on61=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T61")_notes61++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n61",title:"T61",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5"]);
 await showPending();await showPending();
 assert(_notes61===1,"shownalt6 no dup "+_notes61);
 _idbStore.session="C";await showPending();
 assert(_notes61===2,"shownalt6 cross-session shows "+_notes61);
 global._failPutSet=null;global.fetch=_of61;self.registration.showNotification=_on61;

 // donealt4: done..done5 put persistent done6 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of62=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt4 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of62;
 // spentalt4: marker+spent2+spent3+spent4 put persistent spent5 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt4 spent5 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent5;
 // shownalt7: shown..shown6 put persistent shown7 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7"])delete _idbStore[k];
 let _notes62=0;const _on62=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T62")_notes62++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n62",title:"T62",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6"]);
 await showPending();await showPending();
 assert(_notes62===1,"shownalt7 no dup "+_notes62);
 _idbStore.session="C";await showPending();
 assert(_notes62===2,"shownalt7 cross-session shows "+_notes62);
 global._failPutSet=null;global.fetch=_of62;self.registration.showNotification=_on62;

 // donealt5: done..done6 put persistent done7 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of63=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt5 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of63;
 // spentalt5: marker+spent2+spent3+spent4+spent5 put persistent spent6 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt5 spent6 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent6;
 // shownalt8: shown..shown7 put persistent shown8 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8"])delete _idbStore[k];
 let _notes63=0;const _on63=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T63")_notes63++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n63",title:"T63",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7"]);
 await showPending();await showPending();
 assert(_notes63===1,"shownalt8 no dup "+_notes63);
 _idbStore.session="C";await showPending();
 assert(_notes63===2,"shownalt8 cross-session shows "+_notes63);
 global._failPutSet=null;global.fetch=_of63;self.registration.showNotification=_on63;

 // donealt6: done..done7 put persistent done8 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of64=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt6 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of64;
 // spentalt6: marker+spent2..spent6 put persistent spent7 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt6 spent7 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent7;
 // shownalt9: shown..shown8 put persistent shown9 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9"])delete _idbStore[k];
 let _notes64=0;const _on64=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T64")_notes64++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n64",title:"T64",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8"]);
 await showPending();await showPending();
 assert(_notes64===1,"shownalt9 no dup "+_notes64);
 _idbStore.session="C";await showPending();
 assert(_notes64===2,"shownalt9 cross-session shows "+_notes64);
 global._failPutSet=null;global.fetch=_of64;self.registration.showNotification=_on64;

 // donealt7: done..done8 put persistent done9 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of65=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt7 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of65;
 // spentalt7: marker+spent2..spent7 put persistent spent8 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt7 spent8 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent8;
 // shownalt10: shown..shown9 put persistent shown10 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10"])delete _idbStore[k];
 let _notes65=0;const _on65=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T65")_notes65++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n65",title:"T65",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9"]);
 await showPending();await showPending();
 assert(_notes65===1,"shownalt10 no dup "+_notes65);
 _idbStore.session="C";await showPending();
 assert(_notes65===2,"shownalt10 cross-session shows "+_notes65);
 global._failPutSet=null;global.fetch=_of65;self.registration.showNotification=_on65;

 // donealt8: done..done9 put persistent done10 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of66=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt8 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of66;
 // spentalt8: marker+spent2..spent8 put persistent spent9 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt8 spent9 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent9;
 // shownalt11: shown..shown10 put persistent shown11 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11"])delete _idbStore[k];
 let _notes66=0;const _on66=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T66")_notes66++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n66",title:"T66",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10"]);
 await showPending();await showPending();
 assert(_notes66===1,"shownalt11 no dup "+_notes66);
 _idbStore.session="C";await showPending();
 assert(_notes66===2,"shownalt11 cross-session shows "+_notes66);
 global._failPutSet=null;global.fetch=_of66;self.registration.showNotification=_on66;

 // donealt9: done..done10 put persistent done11 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of67=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt9 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of67;
 // spentalt9: marker+spent2..spent9 put persistent spent10 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt9 spent10 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent10;
 // shownalt12: shown..shown11 put persistent shown12 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12"])delete _idbStore[k];
 let _notes67=0;const _on67=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T67")_notes67++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n67",title:"T67",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11"]);
 await showPending();await showPending();
 assert(_notes67===1,"shownalt12 no dup "+_notes67);
 _idbStore.session="C";await showPending();
 assert(_notes67===2,"shownalt12 cross-session shows "+_notes67);
 global._failPutSet=null;global.fetch=_of67;self.registration.showNotification=_on67;

 // donealt10: done..done11 put persistent done12 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of68=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt10 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of68;
 // spentalt10: marker+spent2..spent10 put persistent spent11 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt10 spent11 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent11;
 // shownalt13: shown..shown12 put persistent shown13 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13"])delete _idbStore[k];
 let _notes68=0;const _on68=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T68")_notes68++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n68",title:"T68",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12"]);
 await showPending();await showPending();
 assert(_notes68===1,"shownalt13 no dup "+_notes68);
 _idbStore.session="C";await showPending();
 assert(_notes68===2,"shownalt13 cross-session shows "+_notes68);
 global._failPutSet=null;global.fetch=_of68;self.registration.showNotification=_on68;

 // donealt11: done..done12 put persistent done13 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of69=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt11 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of69;
 // spentalt11: marker+spent2..spent11 put persistent spent12 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt11 spent12 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent12;
 // shownalt14: shown..shown13 put persistent shown14 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14"])delete _idbStore[k];
 let _notes69=0;const _on69=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T69")_notes69++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n69",title:"T69",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13"]);
 await showPending();await showPending();
 assert(_notes69===1,"shownalt14 no dup "+_notes69);
 _idbStore.session="C";await showPending();
 assert(_notes69===2,"shownalt14 cross-session shows "+_notes69);
 global._failPutSet=null;global.fetch=_of69;self.registration.showNotification=_on69;

 // donealt12: done..done13 put persistent done14 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of70=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt12 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of70;
 // spentalt12: marker+spent2..spent12 put persistent spent13 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt12 spent13 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent13;
 // shownalt15: shown..shown14 put persistent shown15 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15"])delete _idbStore[k];
 let _notes70=0;const _on70=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T70")_notes70++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n70",title:"T70",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14"]);
 await showPending();await showPending();
 assert(_notes70===1,"shownalt15 no dup "+_notes70);
 _idbStore.session="C";await showPending();
 assert(_notes70===2,"shownalt15 cross-session shows "+_notes70);
 global._failPutSet=null;global.fetch=_of70;self.registration.showNotification=_on70;

 // donealt13: done..done14 put persistent done15 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of71=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt13 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of71;
 // spentalt13: marker+spent2..spent13 put persistent spent14 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt13 spent14 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent14;
 // shownalt16: shown..shown15 put persistent shown16 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16"])delete _idbStore[k];
 let _notes71=0;const _on71=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T71")_notes71++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n71",title:"T71",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15"]);
 await showPending();await showPending();
 assert(_notes71===1,"shownalt16 no dup "+_notes71);
 _idbStore.session="C";await showPending();
 assert(_notes71===2,"shownalt16 cross-session shows "+_notes71);
 global._failPutSet=null;global.fetch=_of71;self.registration.showNotification=_on71;

 // donealt14: done..done15 put persistent done16 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of72=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt14 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of72;
 // spentalt14: marker+spent2..spent14 put persistent spent15 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt14 spent15 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent15;
 // shownalt17: shown..shown16 put persistent shown17 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17"])delete _idbStore[k];
 let _notes72=0;const _on72=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T72")_notes72++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n72",title:"T72",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16"]);
 await showPending();await showPending();
 assert(_notes72===1,"shownalt17 no dup "+_notes72);
 _idbStore.session="C";await showPending();
 assert(_notes72===2,"shownalt17 cross-session shows "+_notes72);
 global._failPutSet=null;global.fetch=_of72;self.registration.showNotification=_on72;

 // donealt15: done..done16 put persistent done17 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of73=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt15 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of73;
 // spentalt15: marker+spent2..spent15 put persistent spent16 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt15 spent16 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent16;
 // shownalt18: shown..shown17 put persistent shown18 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18"])delete _idbStore[k];
 let _notes73=0;const _on73=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T73")_notes73++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n73",title:"T73",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17"]);
 await showPending();await showPending();
 assert(_notes73===1,"shownalt18 no dup "+_notes73);
 _idbStore.session="C";await showPending();
 assert(_notes73===2,"shownalt18 cross-session shows "+_notes73);
 global._failPutSet=null;global.fetch=_of73;self.registration.showNotification=_on73;

 // donealt16: done..done17 put persistent done18 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of74=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt16 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of74;
 // spentalt16: marker+spent2..spent16 put persistent spent17 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt16 spent17 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent17;
 // shownalt19: shown..shown17 put persistent shown19 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19"])delete _idbStore[k];
 let _notes74=0;const _on74=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T74")_notes74++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n74",title:"T74",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18"]);
 await showPending();await showPending();
 assert(_notes74===1,"shownalt19 no dup "+_notes74);
 _idbStore.session="C";await showPending();
 assert(_notes74===2,"shownalt19 cross-session shows "+_notes74);
 global._failPutSet=null;global.fetch=_of74;self.registration.showNotification=_on74;

 // donealt17: done..done18 put persistent done19 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of75=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt17 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of75;
 // spentalt17: marker+spent2..spent17 put persistent spent18 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt17 spent18 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent18;
 // shownalt20: shown..shown19 put persistent shown20 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20"])delete _idbStore[k];
 let _notes75=0;const _on75=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T75")_notes75++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n75",title:"T75",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19"]);
 await showPending();await showPending();
 assert(_notes75===1,"shownalt20 no dup "+_notes75);
 _idbStore.session="C";await showPending();
 assert(_notes75===2,"shownalt20 cross-session shows "+_notes75);
 global._failPutSet=null;global.fetch=_of75;self.registration.showNotification=_on75;

 // donealt18: done..done19 put persistent done20 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of76=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt18 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of76;
 // spentalt18: marker+spent2..spent18 put persistent spent19 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt18 spent19 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent19;
 // shownalt21: shown..shown20 put persistent shown21 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21"])delete _idbStore[k];
 let _notes76=0;const _on76=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T76")_notes76++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n76",title:"T76",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20"]);
 await showPending();await showPending();
 assert(_notes76===1,"shownalt21 no dup "+_notes76);
 _idbStore.session="C";await showPending();
 assert(_notes76===2,"shownalt21 cross-session shows "+_notes76);
 global._failPutSet=null;global.fetch=_of76;self.registration.showNotification=_on76;

 // donealt19: done..done20 put persistent done21 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of77=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt19 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of77;
 // spentalt19: marker+spent2..spent19 put persistent spent20 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt19 spent20 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent20;
 // shownalt22: shown..shown21 put persistent shown22 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22"])delete _idbStore[k];
 let _notes77=0;const _on77=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T77")_notes77++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n77",title:"T77",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21"]);
 await showPending();await showPending();
 assert(_notes77===1,"shownalt22 no dup "+_notes77);
 _idbStore.session="C";await showPending();
 assert(_notes77===2,"shownalt22 cross-session shows "+_notes77);
 global._failPutSet=null;global.fetch=_of77;self.registration.showNotification=_on77;

 // donealt20: done..done21 put persistent done22 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of78=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt20 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of78;
 // spentalt20: marker+spent2..spent20 put persistent spent21 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt20 spent21 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent21;
 // shownalt23: shown..shown22 put persistent shown23 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23"])delete _idbStore[k];
 let _notes78=0;const _on78=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T78")_notes78++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n78",title:"T78",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22"]);
 await showPending();await showPending();
 assert(_notes78===1,"shownalt23 no dup "+_notes78);
 _idbStore.session="C";await showPending();
 assert(_notes78===2,"shownalt23 cross-session shows "+_notes78);
 global._failPutSet=null;global.fetch=_of78;self.registration.showNotification=_on78;

 // donealt21: done..done22 put persistent done23 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of79=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt21 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of79;
 // spentalt21: marker+spent2..spent21 put persistent spent22 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt21 spent22 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent22;
 // shownalt24: shown..shown23 put persistent shown24 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24"])delete _idbStore[k];
 let _notes79=0;const _on79=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T79")_notes79++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n79",title:"T79",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23"]);
 await showPending();await showPending();
 assert(_notes79===1,"shownalt24 no dup "+_notes79);
 _idbStore.session="C";await showPending();
 assert(_notes79===2,"shownalt24 cross-session shows "+_notes79);
 global._failPutSet=null;global.fetch=_of79;self.registration.showNotification=_on79;

 // donealt22: done..done23 put persistent done24 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of80=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt22 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of80;
 // spentalt22: marker+spent2..spent22 put persistent spent23 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt22 spent23 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent23;
 // shownalt25: shown..shown24 put persistent shown25 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25"])delete _idbStore[k];
 let _notes80=0;const _on80=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T80")_notes80++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n80",title:"T80",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24"]);
 await showPending();await showPending();
 assert(_notes80===1,"shownalt25 no dup "+_notes80);
 _idbStore.session="C";await showPending();
 assert(_notes80===2,"shownalt25 cross-session shows "+_notes80);
 global._failPutSet=null;global.fetch=_of80;self.registration.showNotification=_on80;

 // donealt23: done..done24 put persistent done25 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of81=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt23 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of81;
 // spentalt23: marker+spent2..spent23 put persistent spent24 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt23 spent24 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent24;
 // shownalt26: shown..shown25 put persistent shown26 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26"])delete _idbStore[k];
 let _notes81=0;const _on81=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T81")_notes81++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n81",title:"T81",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25"]);
 await showPending();await showPending();
 assert(_notes81===1,"shownalt26 no dup "+_notes81);
 _idbStore.session="C";await showPending();
 assert(_notes81===2,"shownalt26 cross-session shows "+_notes81);
 global._failPutSet=null;global.fetch=_of81;self.registration.showNotification=_on81;

 // donealt24: done..done25 put persistent done26 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of82=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt24 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of82;
 // spentalt24: marker+spent2..spent24 put persistent spent25 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt24 spent25 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent25;
 // shownalt27: shown..shown26 put persistent shown27 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27"])delete _idbStore[k];
 let _notes82=0;const _on82=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T82")_notes82++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n82",title:"T82",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26"]);
 await showPending();await showPending();
 assert(_notes82===1,"shownalt27 no dup "+_notes82);
 _idbStore.session="C";await showPending();
 assert(_notes82===2,"shownalt27 cross-session shows "+_notes82);
 global._failPutSet=null;global.fetch=_of82;self.registration.showNotification=_on82;

 // donealt25: done..done26 put persistent done27 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of83=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt25 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of83;
 // spentalt25: marker+spent2..spent25 put persistent spent26 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt25 spent26 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent26;
 // shownalt28: shown..shown27 put persistent shown28 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28"])delete _idbStore[k];
 let _notes83=0;const _on83=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T83")_notes83++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n83",title:"T83",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27"]);
 await showPending();await showPending();
 assert(_notes83===1,"shownalt28 no dup "+_notes83);
 _idbStore.session="C";await showPending();
 assert(_notes83===2,"shownalt28 cross-session shows "+_notes83);
 global._failPutSet=null;global.fetch=_of83;self.registration.showNotification=_on83;

 // donealt26: done..done27 put persistent done28 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of84=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt26 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of84;
 // spentalt26: marker+spent2..spent26 put persistent spent27 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt26 spent27 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent27;
 // shownalt29: shown..shown28 put persistent shown29 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29"])delete _idbStore[k];
 let _notes84=0;const _on84=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T84")_notes84++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n84",title:"T84",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28"]);
 await showPending();await showPending();
 assert(_notes84===1,"shownalt29 no dup "+_notes84);
 _idbStore.session="C";await showPending();
 assert(_notes84===2,"shownalt29 cross-session shows "+_notes84);
 global._failPutSet=null;global.fetch=_of84;self.registration.showNotification=_on84;

 // donealt27: done..done28 put persistent done29 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of85=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt27 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of85;
 // spentalt27: marker+spent2..spent27 put persistent spent28 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt27 spent28 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent28;
 // shownalt30: shown..shown29 put persistent shown30 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30"])delete _idbStore[k];
 let _notes85=0;const _on85=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T85")_notes85++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n85",title:"T85",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29"]);
 await showPending();await showPending();
 assert(_notes85===1,"shownalt30 no dup "+_notes85);
 _idbStore.session="C";await showPending();
 assert(_notes85===2,"shownalt30 cross-session shows "+_notes85);
 global._failPutSet=null;global.fetch=_of85;self.registration.showNotification=_on85;

 // donealt28: done..done29 put persistent done30 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of86=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt28 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of86;
 // spentalt28: marker+spent2..spent28 put persistent spent29 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt28 spent29 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent29;
 // shownalt31: shown..shown30 put persistent shown31 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31"])delete _idbStore[k];
 let _notes86=0;const _on86=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T86")_notes86++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n86",title:"T86",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30"]);
 await showPending();await showPending();
 assert(_notes86===1,"shownalt31 no dup "+_notes86);
 _idbStore.session="C";await showPending();
 assert(_notes86===2,"shownalt31 cross-session shows "+_notes86);
 global._failPutSet=null;global.fetch=_of86;self.registration.showNotification=_on86;

 // donealt29: done..done30 put persistent done31 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of87=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt29 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of87;
 // spentalt29: marker+spent2..spent29 put persistent spent30 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt29 spent30 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent30;
 // shownalt32: shown..shown31 put persistent shown32 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32"])delete _idbStore[k];
 let _notes87=0;const _on87=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T87")_notes87++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n87",title:"T87",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31"]);
 await showPending();await showPending();
 assert(_notes87===1,"shownalt32 no dup "+_notes87);
 _idbStore.session="C";await showPending();
 assert(_notes87===2,"shownalt32 cross-session shows "+_notes87);
 global._failPutSet=null;global.fetch=_of87;self.registration.showNotification=_on87;

 // donealt30: done..done30 put persistent done32 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of88=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt30 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of88;
 // spentalt30: marker+spent2..spent29 put persistent spent31 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt30 spent31 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent31;
 // shownalt33: shown..shown32 put persistent shown33 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33"])delete _idbStore[k];
 let _notes88=0;const _on88=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T88")_notes88++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n88",title:"T88",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32"]);
 await showPending();await showPending();
 assert(_notes88===1,"shownalt33 no dup "+_notes88);
 _idbStore.session="C";await showPending();
 assert(_notes88===2,"shownalt33 cross-session shows "+_notes88);
 global._failPutSet=null;global.fetch=_of88;self.registration.showNotification=_on88;

 // donealt31: done..done30 put persistent done33 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of89=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt31 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of89;
 // spentalt31: marker+spent2..spent29 put persistent spent32 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt31 spent32 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent32;
 // shownalt34: shown..shown33 put persistent shown34 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34"])delete _idbStore[k];
 let _notes89=0;const _on89=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T89")_notes89++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n89",title:"T89",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33"]);
 await showPending();await showPending();
 assert(_notes89===1,"shownalt34 no dup "+_notes89);
 _idbStore.session="C";await showPending();
 assert(_notes89===2,"shownalt34 cross-session shows "+_notes89);
 global._failPutSet=null;global.fetch=_of89;self.registration.showNotification=_on89;

 // donealt32: done..done30 put persistent done34 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of90=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt32 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of90;
 // spentalt32: marker+spent2..spent29 put persistent spent33 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt32 spent33 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent33;
 // shownalt35: shown..shown34 put persistent shown35 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35"])delete _idbStore[k];
 let _notes90=0;const _on90=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T90")_notes90++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n90",title:"T90",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34"]);
 await showPending();await showPending();
 assert(_notes90===1,"shownalt35 no dup "+_notes90);
 _idbStore.session="C";await showPending();
 assert(_notes90===2,"shownalt35 cross-session shows "+_notes90);
 global._failPutSet=null;global.fetch=_of90;self.registration.showNotification=_on90;

 // donealt33: done..done30 put persistent done35 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of91=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt33 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of91;
 // spentalt33: marker+spent2..spent29 put persistent spent34 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt33 spent34 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent34;
 // shownalt36: shown..shown35 put persistent shown36 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36"])delete _idbStore[k];
 let _notes91=0;const _on91=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T91")_notes91++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n91",title:"T91",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35"]);
 await showPending();await showPending();
 assert(_notes91===1,"shownalt36 no dup "+_notes91);
 _idbStore.session="C";await showPending();
 assert(_notes91===2,"shownalt36 cross-session shows "+_notes91);
 global._failPutSet=null;global.fetch=_of91;self.registration.showNotification=_on91;

 // donealt34: done..done30 put persistent done36 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of92=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt34 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of92;
 // spentalt34: marker+spent2..spent29 put persistent spent35 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt34 spent35 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent35;
 // shownalt37: shown..shown36 put persistent shown37 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37"])delete _idbStore[k];
 let _notes92=0;const _on92=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T92")_notes92++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n92",title:"T92",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36"]);
 await showPending();await showPending();
 assert(_notes92===1,"shownalt37 no dup "+_notes92);
 _idbStore.session="C";await showPending();
 assert(_notes92===2,"shownalt37 cross-session shows "+_notes92);
 global._failPutSet=null;global.fetch=_of92;self.registration.showNotification=_on92;

 // donealt35: done..done30 put persistent done37 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of93=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt35 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of93;
 // spentalt35: marker+spent2..spent29 put persistent spent36 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt35 spent36 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent36;
 // shownalt38: shown..shown37 put persistent shown38 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38"])delete _idbStore[k];
 let _notes93=0;const _on93=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T93")_notes93++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n93",title:"T93",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37"]);
 await showPending();await showPending();
 assert(_notes93===1,"shownalt38 no dup "+_notes93);
 _idbStore.session="C";await showPending();
 assert(_notes93===2,"shownalt38 cross-session shows "+_notes93);
 global._failPutSet=null;global.fetch=_of93;self.registration.showNotification=_on93;

 // donealt36: done..done37 put persistent done38 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of94=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt36 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of94;
 // spentalt36: marker+spent2..spent36 put persistent spent37 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt36 spent37 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent37;
 // shownalt39: shown..shown38 put persistent shown39 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39"])delete _idbStore[k];
 let _notes94=0;const _on94=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T94")_notes94++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n94",title:"T94",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38"]);
 await showPending();await showPending();
 assert(_notes94===1,"shownalt39 no dup "+_notes94);
 _idbStore.session="C";await showPending();
 assert(_notes94===2,"shownalt39 cross-session shows "+_notes94);
 global._failPutSet=null;global.fetch=_of94;self.registration.showNotification=_on94;

 // donealt37: done..done38 put persistent done39 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of95=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt37 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of95;
 // spentalt37: marker+spent2..spent37 put persistent spent38 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt37 spent37 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent38;
 // shownalt40: shown..shown39 put persistent shown40 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40"])delete _idbStore[k];
 let _notes95=0;const _on95=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T95")_notes95++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n95",title:"T95",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39"]);
 await showPending();await showPending();
 assert(_notes95===1,"shownalt40 no dup "+_notes95);
 _idbStore.session="C";await showPending();
 assert(_notes95===2,"shownalt40 cross-session shows "+_notes95);
 global._failPutSet=null;global.fetch=_of95;self.registration.showNotification=_on95;

 // donealt38: done..done39 put persistent done40 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of96=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt38 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of96;
 // spentalt38: marker+spent2..spent38 put persistent spent39 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt38 spent39 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent39;
 // shownalt41: shown..shown40 put persistent shown41 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41"])delete _idbStore[k];
 let _notes96=0;const _on96=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T96")_notes96++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n96",title:"T96",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40"]);
 await showPending();await showPending();
 assert(_notes96===1,"shownalt41 no dup "+_notes96);
 _idbStore.session="C";await showPending();
 assert(_notes96===2,"shownalt41 cross-session shows "+_notes96);
 global._failPutSet=null;global.fetch=_of96;self.registration.showNotification=_on96;

 // donealt39: done..done40 put persistent done41 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of97=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt39 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of97;
 // spentalt39: marker+spent2..spent39 put persistent spent40 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt39 spent40 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent40;
 // shownalt42: shown..shown41 put persistent shown42 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42"])delete _idbStore[k];
 let _notes97=0;const _on97=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T97")_notes97++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n97",title:"T97",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41"]);
 await showPending();await showPending();
 assert(_notes97===1,"shownalt42 no dup "+_notes97);
 _idbStore.session="C";await showPending();
 assert(_notes97===2,"shownalt42 cross-session shows "+_notes97);
 global._failPutSet=null;global.fetch=_of97;self.registration.showNotification=_on97;

 // donealt40: done..done41 put persistent done42 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"},{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"},{op_id:"b2"}],seq:nx()});
 _posts=[];const _of98=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b1"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:99};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b2","donealt40 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of98;
 // spentalt40: marker+spent2..spent40 put persistent spent41 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b1"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b1"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:99};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt40 spent41 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent41;
 // shownalt43: shown..shown42 put persistent shown43 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43"])delete _idbStore[k];
 let _notes98=0;const _on98=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T98")_notes98++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n98",title:"T98",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42"]);
 await showPending();await showPending();
 assert(_notes98===1,"shownalt43 no dup "+_notes98);
 _idbStore.session="C";await showPending();
 assert(_notes98===2,"shownalt43 cross-session shows "+_notes98);
 global._failPutSet=null;global.fetch=_of98;self.registration.showNotification=_on98;

 // donealt41: done..done42 put persistent done43 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of99=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt41 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of99;
 // spentalt41: marker+spent3..spent41 put persistent spent42 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt41 spent42 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent42;
 // shownalt44: shown..shown43 put persistent shown44 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44"])delete _idbStore[k];
 let _notes99=0;const _on99=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T99")_notes99++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n99",title:"T99",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43"]);
 await showPending();await showPending();
 assert(_notes99===1,"shownalt44 no dup "+_notes99);
 _idbStore.session="C";await showPending();
 assert(_notes99===2,"shownalt44 cross-session shows "+_notes99);
 global._failPutSet=null;global.fetch=_of99;self.registration.showNotification=_on99;

 // donealt42: done..done43 put persistent done44 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of100=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt42 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of100;
 // spentalt42: marker+spent3..spent42 put persistent spent43 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt42 spent43 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent43;
 // shownalt45: shown..shown44 put persistent shown45 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45"])delete _idbStore[k];
 let _notes100=0;const _on100=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T100")_notes100++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n100",title:"T100",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44"]);
 await showPending();await showPending();
 assert(_notes100===1,"shownalt45 no dup "+_notes100);
 _idbStore.session="C";await showPending();
 assert(_notes100===2,"shownalt45 cross-session shows "+_notes100);
 global._failPutSet=null;global.fetch=_of100;self.registration.showNotification=_on100;

 // donealt43: done..done44 put persistent done45 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of101=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt43 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of101;
 // spentalt43: marker+spent3..spent43 put persistent spent44 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt43 spent44 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent44;
 // shownalt46: shown..shown45 put persistent shown46 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46"])delete _idbStore[k];
 let _notes101=0;const _on101=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T101")_notes101++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n101",title:"T101",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45"]);
 await showPending();await showPending();
 assert(_notes101===1,"shownalt46 no dup "+_notes101);
 _idbStore.session="C";await showPending();
 assert(_notes101===2,"shownalt46 cross-session shows "+_notes101);
 global._failPutSet=null;global.fetch=_of101;self.registration.showNotification=_on101;

 // donealt44: done..done45 put persistent done46 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of102=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt44 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of102;
 // spentalt44: marker+spent3..spent44 put persistent spent45 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt44 spent45 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent45;
 // shownalt47: shown..shown46 put persistent shown47 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47"])delete _idbStore[k];
 let _notes102=0;const _on102=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T102")_notes102++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n102",title:"T102",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46"]);
 await showPending();await showPending();
 assert(_notes102===1,"shownalt47 no dup "+_notes102);
 _idbStore.session="C";await showPending();
 assert(_notes102===2,"shownalt47 cross-session shows "+_notes102);
 global._failPutSet=null;global.fetch=_of102;self.registration.showNotification=_on102;

 // donealt45: done..done46 put persistent done47 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of103=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt45 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of103;
 // spentalt45: marker+spent3..spent45 put persistent spent46 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt45 spent46 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent46;
 // shownalt48: shown..shown47 put persistent shown48 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48"])delete _idbStore[k];
 let _notes103=0;const _on103=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T103")_notes103++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n103",title:"T103",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47"]);
 await showPending();await showPending();
 assert(_notes103===1,"shownalt48 no dup "+_notes103);
 _idbStore.session="C";await showPending();
 assert(_notes103===2,"shownalt48 cross-session shows "+_notes103);
 global._failPutSet=null;global.fetch=_of103;self.registration.showNotification=_on103;

 // donealt46: done..done47 put persistent done48 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47","outboxdone48"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of104=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt46 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of104;
 // spentalt46: marker+spent3..spent46 put persistent spent47 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46","outboxspent47"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt46 spent47 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent47;
 // shownalt49: shown..shown48 put persistent shown49 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48","shown49"])delete _idbStore[k];
 let _notes104=0;const _on104=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T104")_notes104++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n104",title:"T104",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48"]);
 await showPending();await showPending();
 assert(_notes104===1,"shownalt49 no dup "+_notes104);
 _idbStore.session="C";await showPending();
 assert(_notes104===2,"shownalt49 cross-session shows "+_notes104);
 global._failPutSet=null;global.fetch=_of104;self.registration.showNotification=_on104;

 // donealt47: done..done48 put persistent done49 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47","outboxdone48","outboxdone49"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of105=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47","outboxdone48"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt47 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of105;
 // spentalt47: marker+spent3..spent47 put persistent spent48 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46","outboxspent47","outboxspent48"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46","outboxspent47"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt47 spent48 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent48;
 // shownalt50: shown..shown49 put persistent shown50 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48","shown49","shown50"])delete _idbStore[k];
 let _notes105=0;const _on105=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T105")_notes105++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n105",title:"T105",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48","shown49"]);
 await showPending();await showPending();
 assert(_notes105===1,"shownalt50 no dup "+_notes105);
 _idbStore.session="C";await showPending();
 assert(_notes105===2,"shownalt50 cross-session shows "+_notes105);
 global._failPutSet=null;global.fetch=_of105;self.registration.showNotification=_on105;

 // donealt48: done..done49 put persistent done50 ledger, done never re-POSTs
 reset();for(const k of["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47","outboxdone48","outboxdone49","outboxdone50"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"},{op_id:"b3"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"},{op_id:"b3"}],seq:nx()});
 _posts=[];const _of106=global.fetch;
 global.fetch=async(u,opt)=>{_posts.push(JSON.parse(opt.body));
  return{ok:true,json:async()=>({results:JSON.parse(opt.body).ops.map(o=>({status:o.op_id==="b2"?"done":"pending"}))})}};
 global._failPutN={k:"outbox",n:100};global._failPutSet=new Set(["outboxdone","outboxdone2","outboxdone3","outboxdone4","outboxdone5","outboxdone6","outboxdone7","outboxdone8","outboxdone9","outboxdone10","outboxdone11","outboxdone12","outboxdone13","outboxdone14","outboxdone15","outboxdone16","outboxdone17","outboxdone18","outboxdone19","outboxdone20","outboxdone21","outboxdone22","outboxdone23","outboxdone24","outboxdone25","outboxdone26","outboxdone27","outboxdone28","outboxdone29","outboxdone30","outboxdone31","outboxdone32","outboxdone33","outboxdone34","outboxdone35","outboxdone36","outboxdone37","outboxdone38","outboxdone39","outboxdone40","outboxdone41","outboxdone42","outboxdone43","outboxdone44","outboxdone45","outboxdone46","outboxdone47","outboxdone48","outboxdone49"]);
 try{await flushOutbox()}catch(e){}
 try{await flushOutbox()}catch(e){}
 assert(_posts.length===2&&_posts[1].ops.length===1&&_posts[1].ops[0].op_id==="b3","donealt48 done filtered "+JSON.stringify(_posts));
 global._failPutN=null;global._failPutSet=null;global.fetch=_of106;
 // spentalt48: marker+spent3..spent48 put persistent spent49 fallback POSTs
 reset();for(const k of["outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46","outboxspent47","outboxspent48","outboxspent49"])delete _idbStore[k];
 _idbStore.session="B";_idbStore.outbox=[{op_id:"b2"}];
 _boxMac=null;_boxMacOwner=null;_boxOwner=null;_boxMacAlt.clear();_memBlocked=false;_clearPending();
 await msg({type:"switch",session:"B",outbox:[{op_id:"b2"}],seq:nx()});
 _posts=[];_idbStore.outboxblocked="own:B";
 global._failDel={k:"outboxblocked",n:100};global._failPutSet=new Set(["outboxblocked","outboxspent","outboxspent2","outboxspent3","outboxspent4","outboxspent5","outboxspent6","outboxspent7","outboxspent8","outboxspent9","outboxspent10","outboxspent11","outboxspent12","outboxspent13","outboxspent14","outboxspent15","outboxspent16","outboxspent17","outboxspent18","outboxspent19","outboxspent20","outboxspent21","outboxspent22","outboxspent23","outboxspent24","outboxspent25","outboxspent26","outboxspent27","outboxspent28","outboxspent29","outboxspent30","outboxspent31","outboxspent32","outboxspent33","outboxspent34","outboxspent35","outboxspent36","outboxspent37","outboxspent38","outboxspent39","outboxspent40","outboxspent41","outboxspent42","outboxspent43","outboxspent44","outboxspent45","outboxspent46","outboxspent47","outboxspent48"]);
 await flushOutbox();
 assert(_posts.length===1,"spentalt48 spent49 POSTs "+JSON.stringify(_posts));
 global._failDel=null;global._failPutSet=null;delete _idbStore.outboxblocked;delete _idbStore.outboxspent49;
 // shownalt51: shown..shown50 put persistent shown51 fallback, no dup, cross-session shows
 reset();_idbStore.session="B";for(const k of["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48","shown49","shown50","shown51"])delete _idbStore[k];
 let _notes106=0;const _on106=self.registration.showNotification;
 self.registration.showNotification=async(t)=>{if(t==="T106")_notes106++};
 global.fetch=async(u,opt)=>{const b=JSON.parse(opt.body);
  return{ok:true,json:async()=>b.action==="pending"?{notifications:[{id:"n106",title:"T106",body:"b"}]}:{ok:true}}};
 global._failPutSet=new Set(["shown","shown2","shown3","shown4","shown5","shown6","shown7","shown8","shown9","shown10","shown11","shown12","shown13","shown14","shown15","shown16","shown17","shown18","shown19","shown20","shown21","shown22","shown23","shown24","shown25","shown26","shown27","shown28","shown29","shown30","shown31","shown32","shown33","shown34","shown35","shown36","shown37","shown38","shown39","shown40","shown41","shown42","shown43","shown44","shown45","shown46","shown47","shown48","shown49","shown50"]);
 await showPending();await showPending();
 assert(_notes106===1,"shownalt51 no dup "+_notes106);
 _idbStore.session="C";await showPending();
 assert(_notes106===2,"shownalt51 cross-session shows "+_notes106);
 global._failPutSet=null;global.fetch=_of106;self.registration.showNotification=_on106;
 console.log("web106 execution ok");



})().catch(e=>{console.error(e);process.exit(1)});
"""
  with tempfile.NamedTemporaryFile("w",suffix=".js",delete=False) as f:
   f.write(js);path=f.name
  r=subprocess.run([node,path],capture_output=True,text=True,timeout=30)
  self.assertEqual(r.returncode,0,r.stderr[:1000]+r.stdout[:500])
  self.assertIn("web106 execution ok",r.stdout)
if __name__=="__main__":unittest.main()
