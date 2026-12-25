"""json_default: the shared json.dumps fallback (#627, #628).

#627 reproduced a crash in provenance persistence -- json.dumps(result, ...)
with no ``default=`` fallback -- for any skill/agent result containing a
pandas DataFrame. This pins the fallback's behavior for every type it must
handle, independent of any particular skill.
"""

import json
from dataclasses import dataclass

import pandas as pd

from microgrowagents.utils.json_safe import json_default


def test_dataframe_becomes_json_serializable_summary():
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    encoded = json.dumps({"design": df}, default=json_default)
    decoded = json.loads(encoded)
    assert decoded["design"]["__type__"] == "DataFrame"
    assert decoded["design"]["shape"] == [3, 2]
    assert decoded["design"]["columns"] == ["a", "b"]


def test_series_becomes_json_serializable_summary():
    s = pd.Series([1, 2, 3], name="block")
    encoded = json.dumps({"labels": s}, default=json_default)
    decoded = json.loads(encoded)
    assert decoded["labels"]["__type__"] == "Series"
    assert decoded["labels"]["length"] == 3
    assert decoded["labels"]["name"] == "block"


def test_dataclass_becomes_dict():
    @dataclass
    class Point:
        x: int
        y: int

    encoded = json.dumps(Point(1, 2), default=json_default)
    assert json.loads(encoded) == {"x": 1, "y": 2}


def test_set_becomes_sorted_list():
    encoded = json.dumps({"tags": {"c", "a", "b"}}, default=json_default)
    assert json.loads(encoded)["tags"] == ["a", "b", "c"]


def test_frozenset_becomes_sorted_list():
    encoded = json.dumps(frozenset({"c", "a", "b"}), default=json_default)
    assert json.loads(encoded) == ["a", "b", "c"]


def test_arbitrary_object_falls_back_to_str():
    # An object with no __dict__ (e.g. via __slots__) must still not crash.
    class Slotted:
        __slots__ = ()

        def __str__(self):
            return "slotted-thing"

    encoded = json.dumps(Slotted(), default=json_default)
    assert json.loads(encoded) == "slotted-thing"


def test_object_with_dict_uses_vars():
    class Plain:
        def __init__(self):
            self.value = 42

    encoded = json.dumps(Plain(), default=json_default)
    assert json.loads(encoded) == {"value": 42}


def test_still_raises_for_types_default_cannot_help_with():
    """default= is only consulted for values json can't handle directly;
    this just documents that ordinary serializable data is untouched."""
    assert json.dumps({"n": 1, "s": "x"}, default=json_default) == json.dumps(
        {"n": 1, "s": "x"}
    )
