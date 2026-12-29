from __future__ import annotations

import json
import pytest
import yaml

from sift.core.transforms import (
    json_to_yaml,
    yaml_to_compact_json,
)


def test_yaml_to_compact_json_basic() -> None:
    src = "name: sift\nversion: 1.0\n"
    assert yaml_to_compact_json(src) == '{"name":"sift","version":1.0}\n'


def test_yaml_to_compact_json_nested() -> None:
    src = "services:\n  - name: web\n    port: 8080\n"
    res = yaml_to_compact_json(src)
    assert res == '{"services":[{"name":"web","port":8080}]}\n'


def test_yaml_to_compact_json_nulls_booleans() -> None:
    src = "active: true\nvalue: null\n"
    assert yaml_to_compact_json(src) == '{"active":true,"value":null}\n'


def test_yaml_to_compact_json_unicode() -> None:
    src = "greeting: Привет\n"
    assert yaml_to_compact_json(src) == '{"greeting":"Привет"}\n'


def test_yaml_to_compact_json_trailing_newline() -> None:
    src1 = "a: 1\n"
    assert yaml_to_compact_json(src1).endswith("\n")
    src2 = "a: 1"
    assert not yaml_to_compact_json(src2).endswith("\n")


def test_yaml_to_compact_json_empty_yaml() -> None:
    assert yaml_to_compact_json("") == ""
    assert yaml_to_compact_json("# comment only\n") == "null\n"


def test_yaml_to_compact_json_invalid() -> None:
    with pytest.raises(ValueError, match="invalid YAML"):
        yaml_to_compact_json("a: [unclosed")


def test_yaml_to_compact_json_multi_doc() -> None:
    src = "a: 1\n---\nb: 2\n"
    with pytest.raises(ValueError, match="invalid YAML"):
        yaml_to_compact_json(src)


def test_yaml_to_compact_json_anchors() -> None:
    src = "defaults: &def\n  timeout: 10\nservice:\n  <<: *def\n  name: api\n"
    res = yaml_to_compact_json(src)
    assert '"timeout":10' in res
    assert '"name":"api"' in res


def test_yaml_to_compact_json_non_string_keys() -> None:
    src = "123: value\ntrue: boolkey\n"
    res = yaml_to_compact_json(src)
    assert '{"123":"value","true":"boolkey"}' in res


def test_yaml_to_compact_json_non_serializable() -> None:
    # Python sets (!!set) are parsed by PyYAML as Python sets, which are not JSON serializable in json.dumps
    src_set = "items: !!set\n  ? a\n  ? b\n"
    with pytest.raises(ValueError, match="YAML contains non-JSON-serializable data"):
        yaml_to_compact_json(src_set)


def test_json_to_yaml_basic() -> None:
    src = '{"name":"sift","version":1.0}\n'
    res = json_to_yaml(src)
    assert "name: sift" in res
    assert "version: 1.0" in res


def test_json_to_yaml_order_preserved() -> None:
    src = '{"z": 1, "a": 2, "m": 3}\n'
    res = json_to_yaml(src)
    lines = [line.strip() for line in res.splitlines() if line.strip()]
    assert lines[0].startswith("z:")
    assert lines[1].startswith("a:")
    assert lines[2].startswith("m:")


def test_json_to_yaml_unicode() -> None:
    src = '{"greeting": "Привет"}\n'
    res = json_to_yaml(src)
    assert "Привет" in res


def test_json_to_yaml_nan_inf() -> None:
    src = '{"x": NaN, "y": Infinity}\n'
    res = json_to_yaml(src)
    assert ".nan" in res or "NaN" in res or ".inf" in res


def test_json_to_yaml_empty_object() -> None:
    assert json_to_yaml("{}\n") == "{}\n"


def test_json_to_yaml_empty_array() -> None:
    assert json_to_yaml("[]\n") == "[]\n"


def test_json_to_yaml_invalid() -> None:
    with pytest.raises(ValueError, match="invalid JSON"):
        json_to_yaml("{invalid}")


def test_yaml_json_roundtrip() -> None:
    original = "name: sift\nversion: 1.0\nservices:\n  - name: web\n"
    compact = yaml_to_compact_json(original)
    back_yaml = json_to_yaml(compact)
    data_orig = yaml.safe_load(original)
    data_back = yaml.safe_load(back_yaml)
    assert data_orig == data_back


def test_json_yaml_roundtrip() -> None:
    original = '{"name": "sift", "items": [1, 2, 3]}\n'
    yaml_text = json_to_yaml(original)
    compact_json_text = yaml_to_compact_json(yaml_text)
    data_orig = json.loads(original)
    data_back = json.loads(compact_json_text)
    assert data_orig == data_back
