from backend.json_util import json_loads_default, json_loads_dict_default, json_loads_list_default


def test_json_loads_default_parse_ok():
    assert json_loads_default('{"a": 1}', {}) == {"a": 1}


def test_json_loads_default_invalid_returns_default():
    assert json_loads_default("{not json", []) == []


def test_json_loads_dict_default_wrong_type_returns_default():
    assert json_loads_dict_default('["x"]', {"k": 1}) == {"k": 1}


def test_json_loads_list_default_wrong_type_returns_default():
    assert json_loads_list_default('{}', []) == []
