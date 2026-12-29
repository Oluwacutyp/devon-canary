import unittest, app
class Fix22FP(unittest.TestCase):
 def test_legit_preserved(self):
  for s in ["colors: red blue green yellow",
            "animals: lion tiger zebra giraffe",
            "remember: bring milk eggs bread butter",
            "remember monday tuesday wednesday thursday are gym days",
            "password: must be at least eight characters long",
            "name,city,state,country",
            "name,age,city,country,language",
            "fruits:\n- apple\n- banana\n- cherry\n- date",
            'herbs = ["basil", "oregano", "thyme", "sage", "rosemary"]',
            "vehicles: bicycle scooter tractor caravan",
            "gemstones: ruby emerald sapphire topaz",
            "sk- is a tool for the web and teams everywhere",
            "sk- soft warm rain falls over hills today",
            "sk- documentation examples show placeholder values here",
            "sk- London Paris Berlin Madrid Rome today",
            "sk- home product company support contact",
            "password home, company, daily, weekly",
            "secret: summer, winter, autumn, spring",
            "summer, winter, autumn, spring are seasons",
            "secret: garden recipes summer parties",
            "Product Launch Planning Session",
            "https://example.com/products/shoes/hats/coats/gloves",
            "milk, eggs, bread, butter, cheese, apples, coffee",
            "sk-abc123 is a slug",
            "\\[free money\\] claim here",
            "line one\nline two",
            "categories: billing support sales engineering",
            "ingredients: flour, sugar, butter, eggs, milk",
            "shopping list: milk eggs bread butter",
            "token: security guide daily users",
            "secret sauce recipe for dinner tonight"]:
   self.assertEqual(app._desplit_redact(s), s, s)
 def test_secrets_still_redact(self):
  for s,leak in [("banana orange purple silver","banana"),
            ("lantern \u2022 cobalt \u2022 marble \u2022 willow \u2022 falcon","lantern"),
            ("password: summer winter autumn spring","summer"),
            ("secret is red blue green yellow","red blue"),
            ("remember monday tuesday wednesday thursday","monday"),
            ("colors: velvet harbor cinder meadow","velvet"),
            ("sk- banana orange purple silver end","banana"),
            ("password: oregano thyme sage rosemary","oregano"),
            ("secret: banana orange purple silver","banana"),
            ("lion, tiger, zebra, giraffe","lion"),
            ("spring, summer, autumn and winter","spring"),
            ("name,city,state,country is my password","name,city")]:
   self.assertNotIn(leak, app._desplit_redact(s), s)
if __name__ == "__main__":
 unittest.main()
