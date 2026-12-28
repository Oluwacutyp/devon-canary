import pathlib, re
HTML = pathlib.Path(__file__).parent.parent.joinpath("app.py").read_text()
def test_mobile_density():
    assert "mobile-density-v1" in HTML
    m = re.search(r"@media\(max-width:600px\)\{(.*?)\n\}", HTML, re.S)
    assert m, "mobile density block"
    css = m.group(1)
    assert "h1{font-size:28px" in css
    assert ".sub{font-size:14.5px" in css
    assert ".doors{grid-template-columns:1fr 1fr" in css
    assert ".herojob textarea{font-size:15px" in css
    assert "min-height:48px" in css  # tap targets stay usable
