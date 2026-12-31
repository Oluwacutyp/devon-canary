import ast,pathlib,re,unittest
APP=pathlib.Path(__file__).resolve().parents[1]/'app.py'
class Cap12(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  src=APP.read_text();cls.src=src;tree=ast.parse(src);keep=[]
  for n in tree.body:
   if isinstance(n,ast.FunctionDef) and n.name in ('_cap12w','_cap34'):keep.append(n)
   elif isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and (re.match(r'_(FALL|AMBIG|REFUSE)\d+$',n.targets[0].id) or n.targets[0].id in ('_CAP16','_CAP17','_N','_F','_T','_CAP34_BLOB','_CAP34_CACHE')):keep.append(n)
   elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and isinstance(n.value.func.value,ast.Name) and re.match(r'_(FALL|AMBIG|REFUSE)\d+$',n.value.func.value.id):keep.append(n)
  mod=ast.Module(body=keep,type_ignores=[]);ast.fix_missing_locations(mod)
  import base64 as _b64,json as _json;cls.ns={'base64':_b64,'json':_json};exec(compile(mod,'app.py','exec'),cls.ns)
 def test_counts(self):
  sets={k:v for k,v in self.ns.items() if re.match(r'_(FALL|AMBIG|REFUSE)\d+$',k)}
  self.assertEqual(len(sets),193)
  self.assertEqual(sum(len(v) for v in sets.values()),18815)
 def test_samples(self):
  self.assertIn('auckland fiji',self.ns['_REFUSE18'])
  self.assertIn('sahara',self.ns['_AMBIG17'])
  self.assertNotIn('rome',self.ns['_AMBIG19'])
  self.assertTrue(any(x.startswith('time in ') for x in self.ns['_FALL81']))
 def test_front_coded(self):
  # No absolute app.py size ceiling: feature growth made those
  # pins stale (real20). The exact set dump above is the guard.
  self.assertGreaterEqual(self.src.count('_cap12w('),100)
if __name__=='__main__':unittest.main()
