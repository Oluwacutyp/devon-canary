"""P0 composer: sent text never returns; New-messages pill tells truth.

Death claim: "Hey" thrice, composer not clearing after reply, reload
brings it back, false New-messages pill. Extracted-JS harness (node)
over the real functions in app.py plus static wiring assertions.
"""
import pathlib, re, subprocess, textwrap, unittest

APP = pathlib.Path(__file__).resolve().parents[1] / "app.py"
SRC = APP.read_text(errors="ignore")


def extract(start, end):
    i = SRC.index(start); j = SRC.index(end, i)
    return SRC[i:j]


class ComposerStatic(unittest.TestCase):
    def test_autocomplete_off(self):
        self.assertIn('id="q"', SRC)
        m = re.search(r'<textarea id="q"[^>]*>', SRC)
        self.assertIn('autocomplete="off"', m.group(0))

    def test_send_clears_and_marks(self):
        send = extract("async function send(text)", "let judgeBusy")
        self.assertIn("qMarkSent(msg);qClearSent(msg);scrollToChat()", send)
        # re-clear after settle + render (IME/render reinsertion)
        self.assertIn("qClearSent(msg,true);render(d.state);qClearSent(msg,true)", send)
        # timeout must not refill composer (duplicate-send trap)
        self.assertIn("/^That took too long/", send)
        self.assertIn("composer is clear so it won't send twice", send)

    def test_history_not_new_messages(self):
        fn = extract("function showStateChat(st,keepScroll)", "async function fetchTimeout")
        self.assertIn("chatPinned=true", fn)
        self.assertIn('_nm.hidden=true', fn)
        self.assertIn("qDropSentDraft(", fn)
        self.assertIn("else pinChat()}", fn)

    def test_gap_before_append(self):
        self.assertIn("function maybeScroll(who,gapBefore)", SRC)
        self.assertIn("maybeScroll(who,gapBefore)", SRC)
        self.assertIn('maybeScroll("devon",gapBefore)', SRC)

    def test_draft_timestamp_and_guards(self):
        self.assertIn("devon-draft-t", SRC)
        self.assertIn("compositionend", SRC)
        self.assertIn("pageshow", SRC)
        self.assertIn('"composer": "p0-composer-clear+sent-draft-drop+newmsg-truth-v1"', SRC)


class ComposerHarness(unittest.TestCase):
    def test_node_behaviour(self):
        helpers = extract("function chatGap()", 'chatEl.addEventListener("scroll"')
        js = textwrap.dedent("""
        const store={};const sstore={};
        global.localStorage={getItem:k=>k in store?store[k]:null,
          setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]}};
        global.sessionStorage={getItem:k=>k in sstore?sstore[k]:null,
          setItem:(k,v)=>{sstore[k]=String(v)},removeItem:k=>{delete sstore[k]}};
        global.window={addEventListener:()=>{}};
        let chatPinned=false;
        const pill={hidden:true};
        const chatEl={scrollHeight:2000,scrollTop:0,clientHeight:500};
        const q={value:"Hey"};
        global.document={getElementById:id=>id==="newmsg"?pill:null};
        function pinChat(){chatPinned=true;pill.hidden=true;chatEl.scrollTop=chatEl.scrollHeight}
        function qPaint(){if(q.value){if(localStorage.getItem("devon-draft")!==q.value)
            localStorage.setItem("devon-draft-t",String(Date.now()));
           localStorage.setItem("devon-draft",q.value)}
          else{localStorage.removeItem("devon-draft");localStorage.removeItem("devon-draft-t")}}
        """) + helpers + textwrap.dedent("""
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
        // different draft never touched by clear-sent
        q.value="next job"; assert.strictEqual(qClearSent("Hey"),false);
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
        console.log("composer harness OK");
        """)
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("composer harness OK", r.stdout)


if __name__ == "__main__":
    unittest.main()
