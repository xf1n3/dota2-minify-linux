import xml.etree.ElementTree as ET

from patch import xml_utils as xu

BASE_XML = """<root>
<Panel id="Main" class="Alpha Beta">
  <Panel id="Header"><Label id="Title" text="Old" /></Panel>
  <Panel id="Abilities"><Button id="Btn" class="Blue" /></Panel>
  <Panel id="Footer" />
</Panel>
</root>
"""


def _write(tmp_path, name="test.xml", content=BASE_XML):
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return str(p)


def test_selector_matching(tmp_path):
    root = ET.fromstring(BASE_XML)
    assert xu.find_by_selector(root, "#Title").get("text") == "Old"
    assert xu.find_by_selector(root, "Panel#Main").get("id") == "Main"
    assert xu.find_by_selector(root, ".Alpha.Beta").get("id") == "Main"
    assert xu.find_by_selector(root, "Panel[class='Alpha Beta']").get("id") == "Main"
    assert xu.find_by_selector(root, "Button.Blue").get("id") == "Btn"
    assert xu.find_by_selector(root, "#Missing") is None
    assert xu.find_by_selector(root, "") is None
    elem, parent = xu.find_with_parent_by_selector(root, "#Title")
    assert elem.get("id") == "Title" and parent.get("id") == "Header"
    elem, parent = xu.find_with_parent_by_selector(root, "Panel#Main")
    assert elem is root[0] and parent is root


def test_apply_xml_actions(tmp_path):
    path = _write(tmp_path)
    mods = [
        {"action": "add_script", "src": "s2r://panorama/scripts/a.vjs"},
        {"action": "add_script", "src": "s2r://panorama/scripts/a.vjs"},
        {"action": "add_style_include", "src": "s2r://panorama/styles/a.css"},
        {"action": "set_attribute", "selector": "#Title", "attribute": "text", "value": "New"},
        {"action": "insert_after", "selector": "#Header", "xml": "<Panel id='AfterHeader' />"},
        {"action": "insert_before", "selector": "#Footer", "xml": "<Panel id='BeforeFooter' />"},
        {"action": "add_child", "selector": "#Abilities", "xml": "<Label id='Child' text='child' />"},
        {"action": "move_into", "selector": "#Btn", "new_parent_selector": "#Footer"},
    ]
    xu.apply_modifications(path, mods)
    tree = ET.parse(path)
    root = tree.getroot()
    scripts = root.find("scripts")
    assert scripts is not None and len(scripts.findall("include")) == 1
    assert root.find("styles/include").get("src") == "s2r://panorama/styles/a.css"
    assert xu.find_by_selector(root, "#Title").get("text") == "New"
    main = xu.find_by_selector(root, "#Main")
    ids = [child.get("id") for child in list(main)]
    assert ids.index("AfterHeader") == ids.index("Header") + 1
    assert ids.index("BeforeFooter") == ids.index("Footer") - 1
    assert xu.find_by_selector(root, "#Footer").find("Button") is not None
    assert xu.find_by_selector(root, "#Abilities").find("Label") is not None


def test_missing_file_or_target_is_safe(tmp_path):
    xu.apply_modifications(str(tmp_path / "missing.xml"), [{"action": "add_child", "selector": "#x", "xml": "<A/>"}])
    path = _write(tmp_path)
    xu.apply_modifications(path, [{"action": "insert_after", "selector": "#Nope", "xml": "<A/>"}])
    assert ET.parse(path).getroot() is not None


def test_process_mod_xml_conditions_and_variables():
    mod_xml = {
        "panorama/layout/<&page>.xml": [
            {"action": "add_script", "if": "flag", "src": "s2r://<&src>.vjs"},
            {"action": "add_script", "if": "off", "src": "s2r://no.vjs"},
            {"action": "set_attribute", "selector": "#A", "attribute": "text", "value": "<&label>"},
        ]
    }
    processed = xu.process_mod_xml(mod_xml, {"flag": True, "off": False, "page": "dashboard", "src": "x", "label": "Hi"})
    rules = processed["panorama/layout/dashboard.xml"]
    assert len(rules) == 2
    assert rules[0] == {"action": "add_script", "src": "s2r://x.vjs"}
    assert rules[1]["value"] == "Hi"
    assert "if" not in rules[0]
