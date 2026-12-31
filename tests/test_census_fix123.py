import os,sys,tempfile,time,unittest
os.environ["DEVON_MOCK"]="1";os.environ["DEVON_HOME"]=tempfile.mktemp(suffix=".json")
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app
class CensusFix123(unittest.TestCase):
    def test_valid_tz_exact_and_cached(self):
        cases={"Africa/Lagos":"Africa/Lagos","lagos":"Africa/Lagos","utc":"UTC","hobart":"","":"",None:"","not a zone xyz":""}
        for k,v in cases.items(): self.assertEqual(app._valid_tz(k),v,k)
        t=time.time()
        for _ in range(3000):
            self.assertEqual(app._valid_tz("Africa/Lagos"),"Africa/Lagos")
            self.assertEqual(app._valid_tz("hobart"),"")
        self.assertLess(time.time()-t,0.5)
    def test_chrome_bin_cached(self):
        old={k:os.environ.get(k) for k in ("DEVON_CHROME_BIN","DEVON_BROWSER_HOME")}
        os.environ["DEVON_CHROME_BIN"]="";os.environ["DEVON_BROWSER_HOME"]="/tmp/no-browser-home-fix123"
        calls=[0];orig=app._glob.glob
        def counting(*a,**k):
            calls[0]+=1;return orig(*a,**k)
        app._glob.glob=counting
        try:
            for _ in range(50): app._chrome_bin()
        finally:
            app._glob.glob=orig
            for k,v in old.items():
                if v is None: os.environ.pop(k,None)
                else: os.environ[k]=v
        self.assertLessEqual(calls[0],4)
    def test_chrome_bin_env_change_seen(self):
        old=os.environ.get("DEVON_CHROME_BIN")
        fd,path=tempfile.mkstemp();os.close(fd);os.chmod(path,0o755)
        try:
            os.environ["DEVON_CHROME_BIN"]=path
            self.assertEqual(app._chrome_bin(),path)
            os.unlink(path)
            self.assertNotEqual(app._chrome_bin(),path)
        finally:
            if os.path.exists(path): os.unlink(path)
            if old is None: os.environ.pop("DEVON_CHROME_BIN",None)
            else: os.environ["DEVON_CHROME_BIN"]=old
if __name__=="__main__": unittest.main()
