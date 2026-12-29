import os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK","1")
import browser_deck as bd
class AxDepth(unittest.TestCase):
 def test_bare_link_spawns_browser(self):
  self.assertEqual(bd.parse_chat_command("https://example.com/gold"),{"action":"open","url":"https://example.com/gold"})
  self.assertEqual(bd.parse_chat_command("example.com"),{"action":"open","url":"https://example.com"})
 def test_observe_carries_ax_tree(self):
  page={"url":"https://x.example","title":"X","ax":[{"role":"button","name":"Pay now"},{"role":"link","name":"Gold"}]}
  obs=bd.observe(page)
  self.assertEqual(obs["ax"][0],{"role":"button","name":"Pay now"})
  card=bd.card_from_out({"page":page},"open")
  self.assertEqual(card["ax"][1]["name"],"Gold")
if __name__=="__main__":unittest.main()
