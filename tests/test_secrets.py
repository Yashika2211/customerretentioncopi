from check_secrets import find_keys


def test_key_shapes_are_caught():
    # Built from pieces so this file does not trip the check itself.
    assert find_keys("AQ." + "x" * 40)
    assert find_keys("AIza" + "x" * 35)
    assert find_keys("GEMINI_API_KEY=" + "x" * 30)


def test_empty_template_is_allowed():
    assert not find_keys("GEMINI_API_KEY=\n")
