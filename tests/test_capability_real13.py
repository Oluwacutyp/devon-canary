import ast,hashlib,pathlib,re,unittest
APP=pathlib.Path(__file__).resolve().parents[1]/'app.py'
class Cap13(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.src=APP.read_text();tree=ast.parse(cls.src);keep=[]
  for n in tree.body:
   if isinstance(n,ast.FunctionDef) and n.name=='_cap13e':keep.append(n)
   elif isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or re.match(r'_CAP13_\d+$',n.targets[0].id)):keep.append(n)
  cls.ns={};exec(compile(ast.Module(body=keep,type_ignores=[]),'app.py','exec'),cls.ns)
 def test_exact_values(self):
  self.assertEqual(len(self.ns['SW_JS']),175004)
  self.assertEqual(hashlib.sha256(self.ns['SW_JS'].encode()).hexdigest(),
   '3260e6acb980ee7f92d64eb10d673dc61f98ff506f7d77e3947b55c5c09e5ac7')
  self.assertEqual(len(self.ns['_HTML_SHELL']),575022)
  self.assertEqual(hashlib.sha256(self.ns['_HTML_SHELL'].encode()).hexdigest(),
   'a3d193084e5ba7935657ec40188a64b1643228d656ac8bd762824793d8f78e7e')  # +1194 vs real13: memory11/12 controls UI, verified by shell diff (real20)
 def test_enum_helper(self):
  e=self.ns['_cap13e']
  self.assertEqual(e('spent','+',1,4),'spent+spent2+spent3+spent4')
  self.assertEqual(e('spent','/',0,3),'spent1/spent2/spent3')
  self.assertEqual(e('shown',"','",3,5),"shown3','shown4','shown5")
  self.assertGreaterEqual(self.src.count('_cap13e('),285)
 def test_consts(self):
  consts=[k for k in self.ns if re.match(r'_CAP13_\d+$',k)]
  self.assertEqual(len(consts),23)
  self.assertIn('devon-v99',self.ns['SW_JS'])
  self.assertTrue(self.ns['_HTML_SHELL'].startswith('<!doctype html>'))
if __name__=='__main__':unittest.main()
