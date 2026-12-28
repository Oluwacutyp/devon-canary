import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME","/tmp/devon-test-home.json")
import app
SHOT=("Got it! You live in Nigeria.\n\nWhat would you like to do next?\n"
 "- Quick brief of what I can help with?\n- Set up a task or reminder?\n"
 "- Check the weather, news, or anything else?")
def test_screenshot_list_becomes_tappable():
    disp,opts=app.extract_suggestions(SHOT)
    assert opts==["Quick brief of what I can help with","Set up a task or reminder",
                  "Check the weather, news, or anything else"]
    assert "Quick brief" not in disp and "What would you like" in disp
def test_plan_bullets_stay_text():
    txt="Plan:\n- Gather evidence\n- Ship it\n- Receipt it"
    assert app.extract_suggestions(txt)==(txt,[])
def test_numbered_options_capped():
    txt="Pick one:\n1. A day plan\n2. A money plan\n3. A repo plan\n4. A memory audit\n5. Extra"
    disp,opts=app.extract_suggestions(txt); assert len(opts)==4
def test_ui_renders_suggest_buttons():
    assert 'className="suggest"' in app.HTML and "d.suggestions" in app.HTML
    assert "splitSuggest" in app.HTML  # history replay too
