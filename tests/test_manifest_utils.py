from patch import manifest_utils as mu


def test_version_comparison_operators():
    assert mu.is_version_at_least("2.0.2", ">=2.0")
    assert mu.is_version_at_least("2.0.2", "1.13")
    assert mu.is_version_at_least("2.0.2", ">=1.13,<=2.1")
    assert not mu.is_version_at_least("1.0", ">=2.0")
    assert mu.is_version_at_least("2.0.2", "==2.0.2")
    assert mu.is_version_at_least("2.0.2", "=2.0.2")
    assert not mu.is_version_at_least("2.0.2", ">2.0.2")
    assert mu.is_version_at_least("2.0.2", "<2.0.3")
    assert mu.is_version_at_least("2.0.0-rc1", "<2.0.0")
    assert not mu.is_version_at_least("bad", ">=1")
    assert not mu.is_version_at_least(None, ">=1")


def test_effective_settings_merges_defaults_and_user_values():
    cfg = {"settings": [{"key": "a", "default": 1}, {"key": "b", "default": "x"}, {"bad": True}]}
    merged = mu.get_effective_settings(cfg, {"b": "y", "extra": True})
    assert merged == {"a": 1, "b": "y", "extra": True}
    assert mu.get_effective_settings(None, None) == {}


def test_truthiness():
    for value in (True, 1, -1, 0.5, "yes", "on", "text"):
        assert mu.is_truthy(value)
    for value in (False, 0, None, "", "false", "FALSE", "0", "no", "off", "null", "none"):
        assert not mu.is_truthy(value)


def test_conditions_and_interpolation():
    settings = {"flag": True, "off": "false", "name": "abc"}
    assert mu.evaluate_condition(None, settings)
    assert mu.evaluate_condition(True, settings)
    assert not mu.evaluate_condition(False, settings)
    assert mu.evaluate_condition("flag", settings)
    assert not mu.evaluate_condition("off", settings)
    assert not mu.evaluate_condition("missing", settings)
    assert mu.interpolate_variables("x <&name> y <&missing>", settings) == "x abc y <&missing>"


def test_blacklist_conditionals_and_interpolation():
    lines = [
        "always.vtex_c\n",
        "# comment\n",
        "#if:flag\n",
        "inside_<&name>.vsnd_c\n",
        "#if:off\n",
        "hidden.vsnd_c\n",
        "#endif\n",
        "still_inside.vpcf_c\n",
        "#endif\n",
        "tail.vtex_c\n",
    ]
    out = mu.process_blacklist_lines(lines, {"flag": True, "off": False, "name": "x"})
    joined = "".join(out)
    assert "always.vtex_c" in joined and "inside_x.vsnd_c" in joined
    assert "hidden.vsnd_c" not in joined
    assert "still_inside.vpcf_c" in joined and "tail.vtex_c" in joined


def test_css_conditionals_and_interpolation():
    css = """A { color: red; }\n/* if:flag */\nB { margin: <&size>; }\n/* if:off */\nC { display: none; }\n/* endif */\nD { color: blue; }\n/* endif */\nE { color: green; }\n"""
    out = mu.process_css_content(css, {"flag": True, "off": False, "size": "4px"})
    assert "A {" in out and "B { margin: 4px; }" in out and "D {" in out and "E {" in out
    assert "C {" not in out
    assert "if:" not in out and "endif" not in out
