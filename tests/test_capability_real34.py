import ast,base64,hashlib,json,lzma,pathlib,unittest
APP=pathlib.Path(__file__).resolve().parents[1]/'app.py'
class Cap34(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.src=APP.read_text();tree=ast.parse(cls.src);cls.blob=None;cls.calls=0
  for n in tree.body:
   if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='_CAP34_BLOB':cls.blob=n.value.value
  for n in ast.walk(tree):
   if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('_cap12w','_cap14w') and n.args and isinstance(n.args[0],ast.Call) and getattr(n.args[0].func,'id','')=='_cap34':cls.calls+=1
  cls.vals=json.loads(lzma.decompress(base64.b64decode(cls.blob)))
 def test_parity_pin(self):
  self.assertEqual(len(self.vals),310)
  self.assertEqual(hashlib.sha256(json.dumps(self.vals,ensure_ascii=False).encode()).hexdigest(),'3af36e95bc37dab2b1e279369def6bbc7aab6f2d941fad05895a30e85bae7ac8')
 def test_calls(self):self.assertEqual(self.calls,310)
 def test_decoder(self):
  ns={'base64':base64,'json':json}
  tree=ast.parse(self.src);keep=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name=='_cap34') or (isinstance(n,ast.Assign) and getattr(n.targets[0],'id','') in ('_CAP34_BLOB','_CAP34_CACHE'))]
  exec(compile(ast.Module(body=keep,type_ignores=[]),'app.py','exec'),ns)
  self.assertEqual(ns['_cap34'](0),self.vals[0]);self.assertEqual(ns['_cap34'](309),self.vals[309])
if __name__=='__main__':unittest.main()
