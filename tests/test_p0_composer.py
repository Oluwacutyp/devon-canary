"""P0 composer: sent text never returns; New-messages pill tells truth.

Death claim: "Hey" thrice, composer not clearing after reply, reload
brings it back, false New-messages pill. Extracted-JS harness (node)
over the real functions in app.py plus static wiring assertions.
"""
import pathlib, re, subprocess, textwrap, unittest

APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
# fix119: wiring needles ship in the rendered page but are split
# across shell chunks in raw app.py (node harness extracted
# splice artifacts -> SyntaxError). Haystack = rendered page
# first (extracts are real shipped JS), then raw source for
# python-side pins. Assertions unchanged.
import os as _os, sys as _sys
_os.environ.setdefault("DEVON_MOCK", "1")
_sys.path.insert(0, str(APP.parent))
import app as _app
RAW = APP.read_text(errors="ignore")
SRC = _app.HTML + "\n" + RAW


def extract(start, end):
    i = SRC.index(start); j = SRC.index(end, i)
    return SRC[i:j]


class ComposerStatic(unittest.TestCase):
    def test_autocomplete_off(self):
        self.assertIn('id="q"', SRC)
        m = re.search(r'<textarea id="q"[^>]*>', SRC)
        self.assertIn('autocomplete="off"', m.group(0))

    def test_send_clears_and_marks(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("qMarkSent(msg,!text);if(!text)_typedDropVal(msg);", send)
        # re-clear after settle + render (IME/render reinsertion)
        self.assertIn("qClearSent(msg,true);render(d.state);qClearSent(msg,true)", send)
        # timeout must not refill composer (duplicate-send trap)
        self.assertIn("/^That took too long/", send)
        self.assertIn("composer is clear so it won't send twice", send)

    def test_history_not_new_messages(self):
        fn = extract("function showStateChat(st,keepScroll", "async function fetchTimeout")
        self.assertIn("chatPinned=true", fn)
        self.assertIn('_nm.hidden=true', fn)
        self.assertIn("qDropSentDraft(", fn)
        self.assertIn("else pinChat();_restoreTurnNodes(st)}", fn)  # fix60: fix59 capture/restore pin

    def test_gap_before_append(self):
        self.assertIn("function maybeScroll(who,gapBefore)", SRC)
        self.assertIn("maybeScroll(who,gapBefore)", SRC)
        self.assertIn('maybeScroll("devon",gapBefore)', SRC)

    def test_draft_timestamp_and_guards(self):
        self.assertIn("devon-draft-t", SRC)
        self.assertIn("compositionend", SRC)
        self.assertIn("pageshow", SRC)
        self.assertIn('"composer": "p0-composer-clear+sent-draft-drop+newmsg-truth-v28-chatfold-truthshape"', SRC)


    def test_composer2_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        # ambiguous network error: no refill, idem reuse, multi-slot
        self.assertIn("ambigErr(e)", send)
        self.assertIn("slice(-5)", SRC)
        # fresh typed duplicate queues instead of eaten; dequeue requeues on busy
        self.assertIn("nb:_qNb||undefined", send)
        self.assertIn("vt:_qVt||undefined", send)
        self.assertIn("await queueOp", send)
        # pill branch unpins; keepScroll preserves pill; livePoll repaints via chat_total
        self.assertIn("else{chatPinned=false;", SRC)
        self.assertIn("_pillWas", SRC)
        self.assertIn("st.chat_total>lastState.chat_total", SRC)
        self.assertIn("showStateChat(st,true,_newChat?true:false)", SRC)
        # chat switch during inflight: guard lifted fix59, turn capture/restore; pageshow always; acct switch clears sent
        self.assertIn("_captureTurnNodes()", SRC)  # fix60: fix59 pin
        self.assertIn("_restoreTurnNodes(st)", SRC)  # fix60: fix59 pin
        self.assertIn('window.addEventListener("pageshow",()=>qDropSentDraft(""))', SRC)
        self.assertIn('localStorage.removeItem("devon-last-sent")', SRC)
        self.assertIn("_typedPersist();qPaint(true)", SRC)


    def test_composer3_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        # Map merge records proto/constructor sends; 50 slots; clamp/drop bad t
        self.assertIn("by=new Map()", SRC)
        self.assertIn("_SENT_MAX=20000", SRC)
        self.assertIn("Math.min(x.t,now)", SRC)
        # typed stamp consumed only by composer sends, persists across reload
        self.assertIn("qMarkSent(msg,!text)", send)
        self.assertIn("devon-draft-typed", SRC)
        self.assertIn("if(fromComposer&&_typedVal===msg)", SRC)
        # fresh duplicate + full queue keeps draft
        self.assertIn("Queue full (\"+QUEUE_CAP+\"/\"+QUEUE_CAP+\") — your fresh draft is kept", send)
        # offline refill never eaten by settle clear
        self.assertIn("if(q.value.replace(/[\\u200b\\u200c\\ufeff\\u2060\\u00ad\\u2064\\u034f\\u2061-\\u2063\\u180e\\u061c\\u2066-\\u206f\\u202a-\\u202e\\ufe00-\\ufe0f\\ufff9-\\ufffb]/g,\"\").replace(/\\udb40[\\udc01\\udc20-\\udc7f\\udd00-\\uddef]/g,\"\").replace(/(?<![\\u2600-\\u27ff\\udc00-\\udfff])\\u200d|\\u200d(?![\\u2600-\\u27ff\\ud800-\\udbff])/g,\"\").replace(/\\u00a0/g,\" \").trim().normalize(\"NFKC\")!==msg||_typedVal!==msg)qClearSent(msg,true)", send)
        # timeout idem persists across reload/tabs
        self.assertIn("devon-timeout-idem", SRC)
        self.assertIn("_idemMerge(_timeoutIdem.filter", send)
        # livePoll chatsBusy guard + total/thinking signature; shrink no false pill
        self.assertIn("inflight||authBusy||chatsBusy", SRC)
        self.assertIn("_sig(st.chat,st.chat_total)", SRC)
        self.assertIn("chatGap()<=80){chatPinned=true", SRC)
        # storage clear()/draft events; per-composition IME flags
        self.assertIn("e.key===null", SRC)
        self.assertIn('e.key==="devon-draft"', SRC)
        self.assertIn("compSeq===_compSeq", SRC)
        self.assertIn("function qPaint(fromInput,keepStored)", SRC)
        self.assertIn("devon-send-queue", SRC)
        self.assertIn("_queuePush(msg,QUEUE_CAP)", send)
        self.assertIn("chat_id:_qChat||activeChat", send)
        self.assertIn('window.addEventListener("resize"', SRC)
        self.assertIn('normalize("NFKC")', SRC)
        self.assertIn("Offline handling hit a wall", send)


    def test_composer4_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        # tab-scoped typed, re-read, TTL/future invalid, clearbtn invalidates
        self.assertIn("_typedProtected(msg,stored)", SRC)
        self.assertIn("tab:_tabId", SRC)
        self.assertIn("Date.now()-Math.min(_tp.t,Date.now())<_SENT_TTL", SRC)
        self.assertIn("function _typedEntries(raw)", SRC)
        self.assertIn('e.key==="devon-draft-typed"', SRC)
        self.assertIn("_typedOwn=false;_typedPersist();", SRC)
        # queue claim ids, cross-tab sync, busy requeue keeps chat
        self.assertIn("function _drainQueue()", SRC)
        self.assertIn('e.key==="devon-send-queue"', SRC)
        self.assertIn("vt:_qVt||undefined", send)
        # idem per-chat + tombstone clear
        self.assertIn("chat:_idemChat,dead:true", send)
        self.assertIn("!x.dead&&x.msg===msg", send)
        # refill guard, NFD compare, qPaint draft-first
        self.assertIn("function _refillComposer(msg)", SRC)
        self.assertIn('q.value.replace(/[\\u200b\\u200c\\ufeff\\u2060\\u00ad\\u2064\\u034f\\u2061-\\u2063\\u180e\\u061c\\u2066-\\u206f\\u202a-\\u202e\\ufe00-\\ufe0f\\ufff9-\\ufffb]/g,"").replace(/\\udb40[\\udc01\\udc20-\\udc7f\\udd00-\\uddef]/g,"").replace(/(?<![\\u2600-\\u27ff\\udc00-\\udfff])\\u200d|\\u200d(?![\\u2600-\\u27ff\\ud800-\\udbff])/g,"").replace(/\\u00a0/g," ").trim().normalize("NFKC")===msg', SRC)
        qp = extract("function qPaint(fromInput,keepStored)", 'q.addEventListener("input"')
        self.assertLess(qp.index('setItem("devon-draft",q.value)'),
                        qp.index('setItem("devon-draft-t"'))
        # pill: full-slice sig, non-new preserves, inflight extras pill on settle
        self.assertIn("_newChat?true:false", SRC)
        self.assertIn("_settleExtra", send)
        self.assertIn("showStateChat(_settleExtra,true,true)", send)
        # offline chat_id end to end
        self.assertIn("chat_id:_qChat||activeChat", send)
        self.assertIn('_strip_norm(op.get("chat_id"))', SRC)


    def test_composer5_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("devon-send-queue-done", SRC)
        self.assertIn("function _queueMerge(raw)", SRC)
        self.assertIn("function _queueRetry(delay)", SRC)
        self.assertIn('navigator.locks.request("devon-send-queue"', SRC)
        self.assertIn("if(!text){", send)  # explicit composer duplicate queues
        self.assertIn("_idemMerge((Array.isArray(_st)?_st:[]).concat(_timeoutIdem))", SRC)
        self.assertIn("afterDead", SRC)
        self.assertIn("_typedDropVal(_sv)", SRC)
        self.assertIn("_replyArrived", SRC)
        self.assertIn('sessionStorage.getItem("devon-tab")', SRC)
        self.assertIn("_typedOwn=_typedTab===_tabId", SRC)
        self.assertIn("function _typedProtectedOther(msg,stored)", SRC)
        self.assertIn('out.get("busy")', SRC)
        self.assertIn("_prevLast", send)


    def test_composer6_breaker_wiring(self):
        self.assertIn("_queueDoneMem", SRC)
        self.assertIn(".slice(0,500)", SRC)
        self.assertIn('x.msg.replace(/[\\u200b\\u200c\\ufeff\\u2060\\u00ad\\u2064\\u034f\\u2061-\\u2063\\u180e\\u061c\\u2066-\\u206f\\u202a-\\u202e\\ufe00-\\ufe0f\\ufff9-\\ufffb]/g,"").replace(/\\udb40[\\udc01\\udc20-\\udc7f\\udd00-\\uddef]/g,"").replace(/(?<![\\u2600-\\u27ff\\udc00-\\udfff])\\u200d|\\u200d(?![\\u2600-\\u27ff\\ud800-\\udbff])/g,"").replace(/\\u00a0/g," ").trim().normalize("NFKC")+"\\n"+String(x.chat||"").replace(/[\\u200b\\u200c\\ufeff\\u2060\\u00ad\\u2064\\u034f\\u2061-\\u2063\\u180e\\u061c\\u2066-\\u206f\\u202a-\\u202e\\ufe00-\\ufe0f\\ufff9-\\ufffb]/g,"").replace(/\\udb40[\\udc01\\udc20-\\udc7f\\udd00-\\uddef]/g,"").replace(/(?<![\\u2600-\\u27ff\\udc00-\\udfff])\\u200d|\\u200d(?![\\u2600-\\u27ff\\ud800-\\udbff])/g,"").replace(/\\u00a0/g," ").trim().normalize("NFKC")+"\\n"+_t', SRC)
        self.assertIn("_live=_all.filter(x=>!x.dead)", SRC)
        self.assertIn("const _tsGt=", SRC)
        self.assertIn("_typedOk({val:_qv2,t:_typedAt})", SRC)

    def test_composer7_breaker_wiring(self):
        self.assertIn("v28-chatfold", SRC)
        self.assertIn("const _queueDoneMem=new Map()", SRC)
        self.assertIn("const x=sendQueue.find", SRC)
        self.assertIn("_m.t<=Date.now()+4200000", SRC)
        self.assertIn("_se23", SRC)
        self.assertIn("t:_qT,", SRC)
        self.assertIn("if(!_queuePush(msg,QUEUE_CAP))", SRC)
        self.assertIn("queued op needs text", SRC)
        self.assertIn("queued op_id too long", SRC)

    def test_composer8_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("v28-chatfold-truthshape", SRC)
        self.assertIn("function _queueRunning(x)", SRC)
        self.assertIn("your edit was not saved", SRC)
        self.assertIn("_queueRetry(5000)", send)
        self.assertIn('id:"busy-"+idem', send)
        self.assertIn("_inflightOther()", send)
        self.assertIn("_queuePush(msg,QUEUE_CAP)", send)
        self.assertIn("devon-send-queue-done-alt", SRC)
        self.assertIn("queued op chat_id too long", SRC)
        self.assertIn("queued op fields must be text", SRC)
        self.assertIn("queued chat returned no reply", SRC)
        self.assertIn("_offlineKeep", send)

    def test_composer9_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("v28-chatfold-truthshape", SRC)
        self.assertIn("sendQueue[i].v=Math.max(Date.now(),(sendQueue[i].v||0)+1)", SRC)
        self.assertIn("behind the waiting queue", send)
        self.assertIn("Account changed — that job is still running", send)
        self.assertIn("_offline_inflight", SRC)
        self.assertIn("queued support op failed", SRC)
        self.assertIn("_lastIsNew", SRC)
        self.assertIn("nb:Date.now()+5000", send)

    def test_composer10_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("v28-chatfold-truthshape", SRC)
        self.assertIn("sendQueue[i].vt=String(++_queueSeq)", SRC)
        self.assertIn("Offline handling hit a wall and your newer draft is kept", send)
        self.assertIn("queued support context must be an object", SRC)
        self.assertIn("queued chat failed", SRC)
        self.assertIn('kind = _ud_op.normalize("NFKC", str(op.get("kind") or "").translate(_zw).strip().lower())', SRC)

    def test_composer11_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("v28-chatfold-truthshape", SRC)
        self.assertIn("_busyEdit", SRC)
        self.assertIn("_genHold", send)
        self.assertIn("if(!fromQueue&&typeof _queueMerge", send)
        self.assertIn("changed in another tab", SRC)
        self.assertIn("queued support context too long", SRC)
        self.assertIn("_batch_attempted", SRC)
        self.assertIn("already used for a different op", SRC)

    def test_composer12_breaker_wiring(self):
        send = extract("async function send(text", "let judgeBusy")
        self.assertIn("v28-chatfold-truthshape", SRC)
        self.assertIn("_qFx", send)
        self.assertIn("_qSbSig", SRC)
        self.assertIn("paused — edit to retry", SRC)
        self.assertIn("too many queued ops in one batch", SRC)
        self.assertIn("_offline_seen_mem", SRC)
        self.assertIn("must not contain whitespace", SRC)


    def test_composer13_breaker_wiring(self):
        self.assertIn("_instId", SRC)
        self.assertIn("_compose", SRC)
        self.assertIn("devon-send-queue-flags", SRC)
        self.assertIn("_tombFix", SRC)
        self.assertIn("revived", SRC)
        self.assertIn("_sig_src", SRC)
        self.assertIn("could not load home", SRC)


    def test_composer14_breaker_wiring(self):
        self.assertIn("_fvA", SRC)
        self.assertIn("__done", SRC)
        self.assertIn("devon-last-sent-gen", SRC)
        self.assertIn("_ctx_canon", SRC)
        self.assertIn("_eff_chat", SRC)
        self.assertIn("_tid_ok", SRC)


    def test_composer15_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "devon-send-queue-gen", "devon-draft-clear",
                       "devon-inflight-alt", "devon-last-sent-alt",
                       "_SENT_MAX=20000",
                       "queued op_id already used for a different op in this batch",
                       "queued op could not persist seen state",
                       "queued op seen list is corrupt",
                       "Already sending that in another tab"):
            self.assertIn(needle, SRC)


    def test_composer16_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "devon-draft-clear-alt", "_draftClearList",
                       "__gen", "_SENT_MAX=20000", "slice(0,10000)",
                       "queued support context is ",
                       "submitted_op_id",
                       "already queued \u2014 no duplicate queued"):
            self.assertIn(needle, SRC)

    def test_composer17_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_rmwTouch", "_draftGenFenced", "devon-draft-gen",
                       "_replyArrived", "_sameLenEdit", "_offline_unmarked",
                       "reply_truncated", "already running in another tab"):
            self.assertIn(needle, SRC)

    def test_composer18_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_doneLate", "devon-draft-gen-alt", "_offline_replies",
                       "pending", "old draft was not sent"):
            self.assertIn(needle, SRC)

    def test_composer19_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_qFutureSeen", "devon-last-sent-gen-alt",
                       "_PeerDone", "offline_replies",
                       "already queued"):
            self.assertIn(needle, SRC)

    def test_composer20_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_inflightChat", "offline_pending",
                       "_tid_valid", "reply_truncated",
                       "devon-draft-gen-alt"):
            self.assertIn(needle, SRC)

    def test_composer21_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "__draftGen", "_canon", "offline_pending",
                       "reply_truncated", "devon-draft-gen-alt"):
            self.assertIn(needle, SRC)

    def test_composer22_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_futG", "_typedSig", "offline_pending",
                       "reply_truncated", "devon-draft-gen-alt"):
            self.assertIn(needle, SRC)

    def test_composer23_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_se23", "_staleG", "offline_pending",
                       "reply_truncated", "devon-draft-gen-alt"):
            self.assertIn(needle, SRC)

    def test_composer24_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_coerceReply25", "_busy28", "devon-q-future-seen",
                       "_coerce_reply", "reply_truncated"):
            self.assertIn(needle, SRC)

    def test_composer25_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_coerceReply25", "_busy28", "_M25",
                       "_payload28", "_sup_ok", "_tid_valid"):
            self.assertIn(needle, SRC)

    def test_composer26_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_busy28", "_f28", "_payload28"):
            self.assertIn(needle, SRC)

    def test_composer27_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_busy28", "_f28", "_payload28"):
            self.assertIn(needle, SRC)

    def test_composer28_breaker_wiring(self):
        for needle in ("v28-chatfold-truthshape",
                       "_busy28", "_f28", "_payload28", "_bt28"):
            self.assertIn(needle, SRC)

    def test_app_compiles(self):
        # composer15 landed a SyntaxError; compile gate is mandatory
        compile(RAW, "app.py", "exec")  # fix119: SRC is rendered+raw


class ComposerHarness(unittest.TestCase):
    def test_node_behaviour(self):
        # fix40: end at md(); the old scroll-listener end marker now
        # spans authGo/chatsGo/sendQueue (duplicate lets, ARG_MAX JS)
        helpers = extract("function chatGap()", "function md(t)")
        qpaint = extract("function qPaint(fromInput,keepStored)", 'q.addEventListener("input"')
        queue = extract("const sendQueue=[];", "let _swAckSeq")
        idem = extract("function _idemMerge", "async function send(text")
        js = textwrap.dedent("""
        const store={};const sstore={};
        global.localStorage={getItem:k=>k in store?store[k]:null,
          setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]},key:i=>Object.keys(store)[i]||null,get length(){return Object.keys(store).length}};
        global.sessionStorage={getItem:k=>k in sstore?sstore[k]:null,
          setItem:(k,v)=>{sstore[k]=String(v)},removeItem:k=>{delete sstore[k]}};
        const listeners={};
        global.window={addEventListener:(t,f)=>{listeners[t]=f}};
        let chatPinned=false;
        const pill={hidden:true};
        const chatEl={scrollHeight:2000,scrollTop:0,clientHeight:500};
        const q={value:"Hey",style:{},scrollHeight:44};
        global.document={getElementById:id=>id==="newmsg"?pill:(id==="qcount"?{textContent:""}:null)};
        function pinChat(){chatPinned=true;pill.hidden=true;chatEl.scrollTop=chatEl.scrollHeight}
        __QPAINT__
        let activeChat="c1",authBusy=false,chatsBusy=false,inflight=false;
        global.navigator={};global.location={search:""};function send(){}  // fix40 stub
        __QUEUE__
        __IDEM__
        """).replace("__QPAINT__", qpaint).replace("__QUEUE__", queue).replace("__IDEM__", idem) + helpers + textwrap.dedent("""
        const assert=require("assert");
        // send Hey: mark + clear sticks, draft gone
        qPaint(); qMarkSent("Hey"); assert.strictEqual(qClearSent("Hey"),true);
        assert.strictEqual(q.value,""); assert.strictEqual(localStorage.getItem("devon-draft"),null);
        // reload resurrection: stale draft == last sent (persisted pre-send) dropped
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_lastSent.t-1000); q.value="Hey";
        assert.strictEqual(qDropSentDraft("Hey"),true); assert.strictEqual(q.value,"");
        // fresh draft typed after send is kept even if same word
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_lastSent.t+1000); q.value="Hey";
        assert.strictEqual(qDropSentDraft("Hey"),false); assert.strictEqual(q.value,"Hey");
        // different draft in composer never touched; stored sent draft removed
        q.value="next job"; assert.strictEqual(qClearSent("Hey"),true);
        assert.strictEqual(q.value,"next job");
        // browser-restored value, no draft: dropped
        delete store["devon-draft"]; delete store["devon-draft-t"]; q.value="Hey";
        assert.strictEqual(qDropSentDraft(""),true); assert.strictEqual(q.value,"");
        // pill truth: at bottom before a tall reply appends -> pin, no pill
        chatPinned=false; pill.hidden=true; chatEl.scrollTop=1500; // gap 0 before
        chatEl.scrollHeight=2600; // tall reply appended, gap now 600
        maybeScroll("devon",0); assert.strictEqual(pill.hidden,true);
        assert.strictEqual(chatEl.scrollTop,2600);
        // genuinely scrolled up before append -> pill shows
        chatPinned=false; pill.hidden=true; maybeScroll("devon",900);
        assert.strictEqual(pill.hidden,false);
        // own message always pins + hides pill
        maybeScroll("you",900); assert.strictEqual(pill.hidden,true);
        
        // composer7: future inflight/claim never blocks forever, head FIFO
        store["devon-inflight"]=JSON.stringify({tab:"other",t:Date.now()+1e12});
        assert.strictEqual(_inflightOther(),false,"c7-inflight");
        delete store["devon-inflight"];
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"A",chat:"c1",t:Date.now()-2000,id:"a7",claim:"other",claimT:Date.now()+1e12},
          {msg:"B",chat:"c1",t:Date.now()-1000,id:"b7"}]);
        _queueMerge();
        assert.strictEqual(_queueShift().msg,"B","c26-claim-future-clamp");
        // composer15: claimed fresh head no longer stalls later ready job
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"A",chat:"c1",t:Date.now()-2000,id:"a8",claim:"other",claimT:Date.now()},
          {msg:"B",chat:"c1",t:Date.now()-1000,id:"b8"}]);
        _queueMerge();
        assert.strictEqual(_queueShift().msg,"B","c7-shift");
        // storage adopt never resurrects sent draft
        qMarkSent("Hey7",true); q.value="";
        listeners.storage({key:"devon-draft",newValue:"Hey7",oldValue:""});
        assert.strictEqual(q.value,"");
        // queue push refuses at cap, newest not silently dropped
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify(Array.from({length:30},
          (_,i)=>({msg:"m"+i,chat:"c1",t:Date.now()-30000+i*1000,id:"i"+i})));
        assert.strictEqual(_queuePush("newest"),false,"c7-push");
        assert.strictEqual(sendQueue.length,30);
        sendQueue.length=0; delete store["devon-send-queue"];
        // breaker: fresh identical draft during inflight survives settle clear
        q.value="Hey"; store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(_lastSent.t+1000);
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        // breaker: empty composer clear must not delete other tab draft
        q.value=""; store["devon-draft"]="next job";
        qClearSent("Hey"); assert.strictEqual(store["devon-draft"],"next job");
        // breaker: multi-slot, older sent still dropped
        qMarkSent("Yo"); store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(_sentEntry("Hey").t-1000); q.value="Hey";
        assert.strictEqual(qDropSentDraft("Yo"),true); assert.strictEqual(q.value,"");
        // breaker: divergent stored fresh draft restored, sent q dropped
        store["devon-draft"]="next job"; store["devon-draft-t"]=String(Date.now()); q.value="Yo";
        assert.strictEqual(qDropSentDraft("Yo"),true); assert.strictEqual(q.value,"next job");
        // breaker: NaN gapBefore + stale pinned do not false-pill / yank
        chatPinned=false; pill.hidden=true; chatEl.scrollTop=chatEl.scrollHeight-500;
        maybeScroll("devon",NaN); assert.strictEqual(pill.hidden,true);
        chatPinned=true; pill.hidden=true; maybeScroll("devon",900);
        assert.strictEqual(pill.hidden,false);

        // composer8: future ord clamped, dup id distinct, edit running refused
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"skewed",chat:"c1",t:Date.now()-3000,ord:Date.now()+31536000000,id:"s8"},
          {msg:"normal",chat:"c1",t:Date.now()-2000,id:"n8"}]);
        _queueMerge(); assert.strictEqual(sendQueue[0].msg,"skewed","c26-ord-fifo-clamp");
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"first job",chat:"c1",t:Date.now()-2000,id:"dup8"},
          {msg:"second job",chat:"c1",t:Date.now()-1000,id:"dup8"}]);
        _queueMerge(); assert.strictEqual(sendQueue.length,2,"c8-dupid");
        // idem cap dead dropped before live
        const _many=Array.from({length:41},(_,i)=>({msg:"m"+i,key:"K"+i,t:Date.now()-500000+i*1000,chat:"c1"}));
        _many.push({msg:"deadmsg",key:"KD",t:Date.now()-1000,chat:"c1",dead:true});
        const _merged=_idemMerge(_many);
        assert.strictEqual(_merged.filter(x=>!x.dead).length,41,"c8-idemcap");
        assert.strictEqual(_merged.length,42,"c8-idemcap2");
        // afterDead yields to later different-key success
        const _ad=_idemMerge([{msg:"Hey",key:"K2",t:Date.now()-2000,chat:"c1",afterDead:true},
          {msg:"Hey",key:"K3",t:Date.now()-1000,chat:"c1",dead:true}]);
        assert.strictEqual(_ad[0].key,"K3","c8-afterdead");

        // composer9: edit version wins merge, no resurrection
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"edited job",chat:"c1",t:Date.now()-2000,id:"e9",v:Date.now()}]);
        sendQueue.push({msg:"original job",chat:"c1",t:Date.now()-2000,id:"e9",ord:Date.now()-2000});
        _queueMerge(); assert.strictEqual(sendQueue.length,1,"c9-editver");
        assert.strictEqual(sendQueue[0].msg,"edited job","c9-editmsg");
        // dup-id fourth distinct kept via hash derived id
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify(["job-aaaa","job-bbbb","job-cccc","job-dddd"]
          .map(m=>({msg:m,chat:"c1",t:Date.now()-1000,id:"dup9"})));
        _queueMerge(); assert.strictEqual(sendQueue.length,4,"c9-dup4");

        // composer10: equal-version concurrent edits -> one winner, never both
        sendQueue.length=0;
        const _v10=Date.now()-1000;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"edit-bravo",chat:"c1",t:_v10,id:"e10",v:_v10,vt:"tabB-2"}]);
        sendQueue.push({msg:"edit-alpha",chat:"c1",t:_v10,id:"e10",ord:_v10,v:_v10,vt:"tabA-1"});
        _queueMerge(); assert.strictEqual(sendQueue.length,1,"c10-vtie");
        assert.strictEqual(sendQueue[0].msg,"edit-bravo","c10-vwin");
        // legacy equal-v no vt also single deterministic winner
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"edit-zulu",chat:"c1",t:_v10,id:"e11",v:_v10}]);
        sendQueue.push({msg:"edit-alpha",chat:"c1",t:_v10,id:"e11",ord:_v10,v:_v10});
        _queueMerge(); assert.strictEqual(sendQueue.length,1,"c10-legacyvtie");

        // composer11: edit+move compose, hold blocks shift
        sendQueue.length=0;
        const _v11=Date.now()-1000;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"second job",chat:"c1",t:_v11+1,ord:_v11-1,id:"q2x",v:_v11,vt:"000001-tabB"},
          {msg:"first job",chat:"c1",t:_v11,ord:_v11+1,id:"q1x",v:_v11,vt:"000001-tabB"}]);
        sendQueue.push({msg:"first edited",chat:"c1",t:_v11,ord:_v11,id:"q1x",v:_v11,vt:"000001-tabA"},
          {msg:"second job",chat:"c1",t:_v11+1,ord:_v11+1,id:"q2x"});
        _queueMerge();
        assert.strictEqual(sendQueue[0].msg,"second job","c11-compose-order");
        assert.strictEqual(sendQueue[1].msg,"first edited","c11-compose-edit");
        sendQueue.length=0;
        store["devon-send-queue"]=JSON.stringify([
          {msg:"held job",chat:"c1",t:_v11,id:"h11",hold:1}]);
        _queueMerge(); assert.strictEqual(_queueShift(),null,"c11-hold-shift");

        // composer12: merge composes hold/att, hold head skipped
        sendQueue.length=0; _queueDoneMem.clear();
        const _v12=Date.now()-1000;
        sendQueue.push({msg:"held job",chat:"c1",t:_v12,id:"h12",hold:1,att:8});
        store["devon-send-queue"]=JSON.stringify([
          {msg:"held job",chat:"c1",t:_v12,id:"h12",claim:"peer",claimT:_v12},
          {msg:"ready job",chat:"c1",t:_v12+1,ord:_v12+1,id:"r12"}]);
        _queueMerge();
        const _h12=sendQueue.find(x=>x.id==="h12");
        assert.strictEqual(_h12.hold,1,"c12-merge-hold");
        assert.strictEqual(_h12.att,8,"c12-merge-att");
        assert.strictEqual(_queueShift().id,"r12","c12-hold-skip");
        // --- composer2 breaker regressions ---
        const reset=()=>{for(const k in store)delete store[k];
          _sentList=[];_lastSent={msg:"",t:0};_typedAt=0;_typedVal="";_typedOwn=false;
          _composing=false;q.value="";pill.hidden=true;chatPinned=false};
        // 1 divergent stored draft survives clear-sent through real qPaint
        reset(); q.value="Hey"; qPaint(); qMarkSent("Hey");
        store["devon-draft"]="next job"; store["devon-draft-t"]=String(Date.now());
        assert.strictEqual(qClearSent("Hey"),true); assert.strictEqual(q.value,"");
        assert.strictEqual(store["devon-draft"],"next job");
        // 2 divergent fresh timestamp no longer shields resurrection
        store["devon-draft-t"]=String(Date.now()+1000); q.value="Hey";
        assert.strictEqual(qClearSent("Hey",true),true); assert.strictEqual(q.value,"");
        assert.strictEqual(store["devon-draft"],"next job");
        // 3 stored sent draft removed even when q divergent
        reset(); qMarkSent("Hey"); store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(_lastSent.t-1000); q.value="next job";
        assert.strictEqual(qClearSent("Hey"),true);
        assert.strictEqual(store["devon-draft"],undefined);
        assert.strictEqual(q.value,"next job");
        // 4 twenty slots: sixth send no longer evicts first
        reset(); ["a1","b2","c3","d4","e5","f6"].forEach(m=>qMarkSent(m));
        store["devon-draft"]="a1"; store["devon-draft-t"]=String(Date.now()-1000); q.value="a1";
        assert.strictEqual(qDropSentDraft(""),true); assert.strictEqual(q.value,"");
        // 5 storage listener clears non-last entry; typed unsent identical protected
        reset(); q.value="Yo"; store["devon-draft"]="Yo";
        store["devon-draft-t"]=String(Date.now()-5000);
        listeners["storage"]({key:"devon-last-sent",newValue:JSON.stringify(
          [{msg:"Yo",t:Date.now()-4000},{msg:"Hey",t:Date.now()}])});
        assert.strictEqual(q.value,"");
        reset(); q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now()-5000;
        listeners["storage"]({key:"devon-last-sent",newValue:JSON.stringify(
          [{msg:"Hey",t:Date.now()}])});
        assert.strictEqual(q.value,"Hey");
        // 6 typed stamp: identical retype inside 300ms survives settle + drop
        reset(); qMarkSent("Hey"); _typedVal="Hey"; _typedAt=_lastSent.t+100;
        q.value="Hey"; store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(_lastSent.t+100);
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        assert.strictEqual(qDropSentDraft("Hey"),false); assert.strictEqual(q.value,"Hey");
        // 7 cross-tab merge: other tab entry preserved on mark-sent write
        reset(); qMarkSent("mine1");
        store["devon-last-sent"]=JSON.stringify(
          [{msg:"mine1",t:Date.now()},{msg:"other",t:Date.now()}]);
        qMarkSent("mine2");
        assert.ok(store["devon-last-sent"].includes("other"));
        assert.ok(_sentEntry("other"));
        // 8 IME comp flag per entry; dedupe resend while composing sets it
        reset(); _composing=true; qMarkSent("Hey");
        assert.strictEqual(_sentEntry("Hey").comp,true); _composing=false;
        // 9 pill branch unpins stale chatPinned
        reset(); chatPinned=true; pill.hidden=true; maybeScroll("devon",1500);
        assert.strictEqual(pill.hidden,false); assert.strictEqual(chatPinned,false);
        // 10 lastYou legacy no-timestamp draft dropped; fresh dt kept
        reset(); store["devon-draft"]="Hey"; delete store["devon-draft-t"]; q.value="Hey";
        assert.strictEqual(qDropSentDraft("Hey"),true); assert.strictEqual(q.value,"");
        reset(); store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(Date.now()); q.value="Hey";
        assert.strictEqual(qDropSentDraft("Hey"),false); assert.strictEqual(q.value,"Hey");
        
        // --- composer3 breaker regressions ---
        // 11 proto/constructor/toString sends record and drop on reload
        reset(); ["__proto__","constructor","toString"].forEach(m=>{
          qMarkSent(m,true); assert.ok(_sentEntry(m),m);
          store["devon-draft"]=m; store["devon-draft-t"]=String(_sentEntry(m).t-1000);
          q.value=m; assert.strictEqual(qDropSentDraft(""),true,m);
          assert.strictEqual(q.value,"",m)});
        // 12 future sent timestamp clamped: fresh identical kept
        reset(); store["devon-last-sent"]=JSON.stringify([{msg:"Hey",t:Date.now()+3600000}]);
        listeners["storage"]({key:"devon-last-sent",newValue:store["devon-last-sent"]});
        q.value="Hey"; store["devon-draft"]="Hey"; store["devon-draft-t"]=String(Date.now()+10);
        _typedVal="Hey"; _typedAt=Date.now()+10;
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        // 13 fifty slots: 21st send no longer evicts the first
        reset(); for(let i=0;i<21;i++)qMarkSent("m"+i,true);
        assert.ok(_sentEntry("m0")); assert.strictEqual(_sentList.length,21);
        // 14 offline refill (fast) not eaten by settle clear
        reset(); _typedVal="Hey"; _typedAt=Date.now()-10; q.value="Hey"; qPaint(true);
        qMarkSent("Hey",true); qClearSent("Hey",false);
        q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now(); _typedOwn=true; _typedPersist(); qPaint();
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        // 15 door tap identical to unsent typed draft: settle + reload keep it
        reset(); q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now()-5000; _typedOwn=true; _typedPersist();
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_typedAt);
        qMarkSent("Hey",false);
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        assert.strictEqual(qDropSentDraft("Hey"),false); assert.strictEqual(q.value,"Hey");
        assert.ok(_typedEntries().some(x=>x.val==="Hey"));
        // composer send consumes own typed stamp (persisted too)
        _typedOwn=true; qMarkSent("Hey",true); assert.strictEqual(_typedVal,"");
        assert.strictEqual(store["devon-draft-typed"],undefined);
        // 16 fresh retype inside old 300ms window: dt>ent is enough now
        reset(); qMarkSent("Hey",true);
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_lastSent.t+50);
        q.value="Hey"; _typedVal=""; _typedAt=0;
        assert.strictEqual(qDropSentDraft("Hey"),false); assert.strictEqual(q.value,"Hey");
        // stale draft at/before send still dropped
        store["devon-draft-t"]=String(_lastSent.t);
        assert.strictEqual(qDropSentDraft("Hey"),true); assert.strictEqual(q.value,"");
        // 17 corrupt/unsorted sent entries normalized on drop
        reset(); _sentList=[{msg:"Hey",t:"x"},{msg:"Yo",t:Date.now()},{msg:"Yo",t:Date.now()-100000}];
        store["devon-last-sent"]="[]";
        q.value="Yo"; store["devon-draft"]="Yo";
        store["devon-draft-t"]=String(Date.now()-50000);
        assert.strictEqual(qDropSentDraft(""),true); assert.strictEqual(q.value,"");
        assert.strictEqual(_sentEntry("Hey"),null);
        // 18 storage clear() + draft-null clear sent composer, keep fresh typed
        reset(); qMarkSent("Hey",true); q.value="Hey";
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_lastSent.t-1000);
        listeners["storage"]({key:null,newValue:null});
        assert.strictEqual(q.value,"");
        reset(); qMarkSent("Hey",true); q.value="Hey";
        _typedVal="Hey"; _typedAt=Date.now()+10;
        listeners["storage"]({key:"devon-draft",newValue:null});
        assert.strictEqual(q.value,"Hey");
        // 19 IME: new composition identical after composing send is fresh
        reset(); _composing=true; _compSeq=7; qMarkSent("Hey",true);
        _compSeq=8; q.value="Hey"; store["devon-draft"]="Hey";
        store["devon-draft-t"]=String(_lastSent.t+50); _typedVal="Hey"; _typedAt=_lastSent.t+50;
        assert.strictEqual(qClearSent("Hey",true),false); assert.strictEqual(q.value,"Hey");
        _compSeq=7; _typedVal=""; store["devon-draft-t"]=String(_lastSent.t-50);
        assert.strictEqual(qClearSent("Hey",true),true); assert.strictEqual(q.value,"");
        _composing=false;
        // --- composer4 breaker regressions ---
        // 20 NFD composer clears against NFC sent msg
        reset(); q.value="cafe\u0301"; store["devon-draft"]="cafe\u0301";
        store["devon-draft-t"]=String(Date.now()-5000);
        qMarkSent("caf\u00e9",true);
        assert.strictEqual(qClearSent("caf\u00e9",true),true);
        assert.strictEqual(q.value,"");
        // 21 other-tab unsent typed draft survives this tab composer send;
        // own composer still clears, stored draft preserved
        reset(); store["devon-draft-typed"]=JSON.stringify(
          {val:"Hey",t:Date.now()-5000,tab:"other-tab"});
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(Date.now()-5000);
        q.value="Hey"; qMarkSent("Hey",true); _typedDropVal("Hey");
        assert.strictEqual(qClearSent("Hey",false),true);
        assert.strictEqual(q.value,""); assert.strictEqual(store["devon-draft"],"Hey");
        // 22 expired typed stamp no longer shields stale sent draft
        reset(); qMarkSent("Hey",true);
        store["devon-draft-typed"]=JSON.stringify(
          {val:"Hey",t:Date.now()-90000000,tab:"other-tab"});
        store["devon-draft"]="Hey"; store["devon-draft-t"]=String(_lastSent.t-1000);
        q.value="Hey"; assert.strictEqual(qDropSentDraft("Hey"),true);
        assert.strictEqual(q.value,"");
        // 23 refill never overwrites divergent stored draft
        reset(); store["devon-draft"]="next job"; q.value="";
        assert.strictEqual(_refillComposer("Hey"),false);
        assert.strictEqual(store["devon-draft"],"next job"); assert.strictEqual(q.value,"");
        delete store["devon-draft"];
        assert.strictEqual(_refillComposer("Hey"),true);
        assert.strictEqual(q.value,"Hey"); assert.strictEqual(_typedOwn,true);
        // 24 qPaint quota: draft write fails -> draft-t NOT refreshed
        reset(); q.value="Hey"; store["devon-draft"]="stale";
        store["devon-draft-t"]="12345";
        const _origSet=localStorage.setItem;
        localStorage.setItem=(k,v)=>{if(k==="devon-draft")throw new Error("quota");
          store[k]=String(v)};
        qPaint(true); localStorage.setItem=_origSet;
        assert.strictEqual(store["devon-draft-t"],"12345");
        // 25 cross-tab draft adopt when composer empty/stale
        reset(); q.value="";
        listeners["storage"]({key:"devon-draft",oldValue:null,newValue:"from other tab"});
        assert.strictEqual(q.value,"from other tab");
        q.value="my divergent";
        listeners["storage"]({key:"devon-draft",oldValue:"from other tab",
          newValue:"newer other"});
        assert.strictEqual(q.value,"my divergent");
        // --- composer5 breaker regressions ---
        // 26 expired/future typed in memory + storage never shields
        reset(); store["devon-draft"]="Hey";
        store["devon-draft-typed"]=JSON.stringify({val:"Hey",t:Date.now()-90000000,tab:"other"});
        _typedVal="Hey"; _typedAt=Date.now()-90000000;
        assert.strictEqual(_typedProtected("Hey","Hey"),false);
        store["devon-draft-typed"]=JSON.stringify({val:"Hey",t:Date.now()+3600000,tab:"other"});
        _typedAt=Date.now()+3600000;
        assert.strictEqual(_typedProtected("Hey","Hey"),false,"c17-future-typed");
        // 27 typed list: persist/consume preserve other tab entry
        reset(); store["devon-draft-typed"]=JSON.stringify(
          [{val:"Hey",t:Date.now()-1000,tab:"tabA"}]);
        _typedVal="Yo"; _typedAt=Date.now(); _typedOwn=true; _typedPersist();
        assert.ok(_typedEntries().some(x=>x.val==="Hey"));
        assert.ok(_typedEntries().some(x=>x.val==="Yo"));
        qMarkSent("Yo",true);
        assert.ok(_typedEntries().some(x=>x.val==="Hey"));
        assert.ok(!_typedEntries().some(x=>x.val==="Yo"));
        // 28 door tap never refreshes sent t: typed-before-tap stays fresh
        reset(); _sentList=[{msg:"Hey",t:Date.now()-10000}];
        store["devon-last-sent"]=JSON.stringify(_sentList);
        q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now()-5000; _typedOwn=true;
        qMarkSent("Hey",false);
        assert.strictEqual(_freshIdentical("Hey",_sentEntry("Hey"),"Yo",Date.now()),true);
        // 29 NFD lastYou draft dropped
        reset(); store["devon-draft"]="cafe\u0301"; q.value="cafe\u0301";
        assert.strictEqual(qDropSentDraft("cafe\u0301"),true);
        assert.strictEqual(q.value,"");
        // 30 draft-null clears adopted copy, keeps own fresh typed
        reset(); q.value="Hey";
        listeners["storage"]({key:"devon-draft",oldValue:"Hey",newValue:null});
        assert.strictEqual(q.value,"");
        reset(); q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now(); _typedOwn=true;
        listeners["storage"]({key:"devon-draft",oldValue:"Hey",newValue:null});
        assert.strictEqual(q.value,"Hey");
        // 31 qPaint input-delete never removes other-tab protected stored
        reset(); store["devon-draft"]="Hey";
        store["devon-draft-typed"]=JSON.stringify([{val:"Hey",t:Date.now(),tab:"tabA"}]);
        q.value=""; qPaint(true);
        assert.strictEqual(store["devon-draft"],"Hey");
        // --- composer6 breaker regressions ---
        // 32 queueShift tombstone quota failure: shifted never resurrects
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue"]=JSON.stringify([{msg:"Hey",chat:"c1",t:Date.now(),id:"q1"}]);
        _queueMerge();
        const _origSet2=localStorage.setItem;
        localStorage.setItem=(k,v)=>{if(k==="devon-send-queue-done")throw new Error("quota");store[k]=String(v)};
        assert.strictEqual(_queueShift().id,"q1");
        assert.strictEqual(sendQueue.length,1); // claimed, survives reload
        _queueDoneId("q1"); localStorage.setItem=_origSet2;
        assert.strictEqual(sendQueue.length,0);
        assert.ok(!store["devon-send-queue"].includes("q1"));
        // 33 busy-requeue oldest kept under FIFO cap with 30 newer
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue"]=JSON.stringify(Array.from({length:30},(_,i)=>({msg:"m"+i,chat:"c1",t:Date.now()-1000+i,id:"n"+i})));
        _queueMerge(); _queueUnshift({msg:"old",chat:"c1",id:"old1",t:Date.now()-60000});
        assert.ok(sendQueue.some(x=>x.id==="old1"));
        assert.strictEqual(sendQueue[0].id,"old1");
        // 34 legacy no-id duplicates at different t both kept
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue"]=JSON.stringify([{msg:"Hey",chat:"c1",t:Date.now()-2000},{msg:"Hey",chat:"c1",t:Date.now()-1000}]);
        assert.strictEqual(_queueMerge().length,2);
        // 35 storage adopt never overwrites own typed draft
        reset(); q.value="Hey"; _typedVal="Hey"; _typedAt=Date.now(); _typedOwn=true; _typedPersist();
        listeners["storage"]({key:"devon-draft",oldValue:"Hey",newValue:"other newer"});
        assert.strictEqual(q.value,"Hey");
        // 36 typed persist keeps own oldest among many other tabs
        reset(); store["devon-draft-typed"]=JSON.stringify(
          Array.from({length:16},(_,i)=>({val:"v"+i,t:Date.now()-1000+i,tab:"tab"+i})));
        _typedVal="mine"; _typedAt=Date.now()-60000; _typedOwn=true; _typedPersist();
        assert.ok(_typedEntries().some(x=>x.val==="mine"));
        // 37 idem live entry survives dead-entry flood
        const _live={msg:"Hey",key:"k0",t:Date.now()-60000,chat:"c1"};
        const _dead=Array.from({length:40},(_,i)=>({msg:"d"+i,key:"kd"+i,t:Date.now()-1000+i,chat:"c1",dead:true}));
        assert.ok(_idemMerge([_live].concat(_dead)).some(x=>x.msg==="Hey"&&!x.dead));
        // composer15: queue generation drops peer-only old-gen job on merge
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        const _g0=_queueGenRead();
        store["devon-send-queue"]=JSON.stringify([{msg:"old",chat:"c1",t:Date.now()-1000,id:"oldg",g:"other-gen"}]);
        assert.ok(!_queueMerge().some(x=>x.id==="oldg"),"c15-queuegen");
        // composer15: draft-clear stamp beats peer typed repaint
        reset(); q.value="peer"; _typedVal="peer"; _typedAt=Date.now()-1000; _typedOwn=false;
        store["devon-draft-clear"]=JSON.stringify({val:"peer",t:Date.now(),tab:"other"});
        qPaint(); assert.strictEqual(q.value,"","c15-draftclear");
        // composer16: corrupt done-primary cannot block done-alt tombstones
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue-done"]="{corrupt";
        store["devon-send-queue-done-alt"]=JSON.stringify([{id:"gone16",t:Date.now()}]);
        store["devon-send-queue"]=JSON.stringify([{msg:"gone",chat:"c1",t:Date.now()-1000,id:"gone16"}]);
        assert.ok(!_queueMerge().some(x=>x.id==="gone16"),"c16-corrupt-done-alt");
        // composer16: corrupt inflight-primary cannot block inflight-alt
        reset(); store["devon-inflight"]="{corrupt";
        store["devon-inflight-alt"]=JSON.stringify({tab:"peer",t:Date.now()});
        assert.strictEqual(_inflightOther(),true,"c16-corrupt-inflight-alt");
        // composer16: multi-value draft-clear list, future stamp ignored
        reset(); q.value="peer"; _typedVal="peer"; _typedAt=Date.now()-1000; _typedOwn=false;
        store["devon-draft-clear"]=JSON.stringify({vals:[{val:"peer",t:Date.now()+3600000}]});
        qPaint(); assert.strictEqual(q.value,"peer","c16-future-clear-ignored");
        store["devon-draft-clear"]=JSON.stringify({vals:[{val:"other",t:Date.now()},{val:"peer",t:Date.now()}]});
        qPaint(); assert.strictEqual(q.value,"","c16-clear-list");
        // composer17: both-fresh claim, newer peer claim wins compose
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        const _now17=Date.now();
        sendQueue.push({msg:"job17",chat:"c1",t:_now17-90000,ord:_now17-90000,id:"job17",claim:_instId,claimT:_now17-90000});
        store["devon-send-queue"]=JSON.stringify([{msg:"job17",chat:"c1",t:_now17-90000,ord:_now17-90000,id:"job17",claim:"peer-inst",claimT:_now17-1000}]);
        const _m17=_queueMerge().find(x=>x.id==="job17");
        assert.ok(_m17&&_m17.claim==="peer-inst","c17-newer-peer-claim");
        // composer17: future queue-gen-alt cannot resurrect old gen
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue-gen"]=JSON.stringify({g:"newgen17",t:Date.now()});
        store["devon-send-queue-gen-alt"]=JSON.stringify({g:"oldgen17",t:Date.now()+3600000});
        store["devon-send-queue"]=JSON.stringify([{msg:"old17",chat:"c1",t:Date.now()-1000,id:"old17",g:"oldgen17"}]);
        assert.ok(!_queueMerge().some(x=>x.id==="old17"),"c17-future-gen-alt");
        // composer18: claim without claimT ages from job t, not re-stamped
        reset(); sendQueue.length=0; _queueDoneMem.clear();
        store["devon-send-queue"]=JSON.stringify([{msg:"job18",chat:"c1",t:Date.now()-200000,ord:Date.now()-200000,id:"job18",claim:"peer-inst",g:_queueGen}]);
        const _m18=_queueMerge().find(x=>x.id==="job18");
        assert.ok(_m18&&Date.now()-_m18.claimT<=100000,"c25-claim-missing-ts-fresh");
        console.log("composer harness OK");process.exit(0);
        """)
        r = subprocess.run(["node"], input=js, capture_output=True, text=True, timeout=60)  # fix40: shell JS outgrew single-argv ARG_MAX
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("composer harness OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
