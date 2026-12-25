"""Exercise passive Ninja link-inventory parsing for issue #1457."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[1] / "scripts/adhoc/inspect_retained_ninja_links_20261019.py"
SPEC = importlib.util.spec_from_file_location("retained_ninja_links", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def test_link_inputs_keep_explicit_implicit_and_order_only_distinct(tmp_path: Path) -> None:
    ninja = tmp_path / "build.ninja"
    ninja.write_text(
        "build library.a: STATIC_LINKER member-one.o member-two.o\n"
        " LINK_ARGS = csrDT\n"
        "build result.so: cpp_LINKER direct.o $\n"
        " another.o | library.a /usr/lib/libm.so || generated-header.h\n"
        " LINK_ARGS = -shared library.a\n"
    )
    edges = AUDIT.parse_edges(ninja)
    assert edges["library.a"]["direct"] == ["member-one.o", "member-two.o"]
    assert edges["result.so"] == {
        "rule": "cpp_LINKER",
        "direct": ["direct.o", "another.o"],
        "implicit": ["library.a", "/usr/lib/libm.so"],
        "order_only": ["generated-header.h"],
        "link_args": "-shared library.a",
    }
    assert edges["library.a"]["link_args"] == "csrDT"


def test_escaped_space_dollar_and_colon_are_path_characters(tmp_path: Path) -> None:
    ninja = tmp_path / "build.ninja"
    ninja.write_text("build result$:name$ with$$.so: c_LINKER source$ file.o dollar$$file.o colon$:file.o\n")
    edges = AUDIT.parse_edges(ninja)
    assert edges["result:name with$.so"]["direct"] == [
        "source file.o", "dollar$file.o", "colon:file.o",
    ]


def test_duplicate_outputs_are_rejected(tmp_path: Path) -> None:
    ninja = tmp_path / "build.ninja"
    ninja.write_text("build same.o: c_COMPILER first.c\nbuild same.o: c_COMPILER second.c\n")
    with pytest.raises(ValueError, match="Repeated output: same.o"):
        AUDIT.parse_edges(ninja)


@pytest.mark.parametrize("value", ["$variable", "${variable}", "unfinished$"])
def test_unresolved_expansion_is_not_counted_as_a_real_path(value: str) -> None:
    with pytest.raises(ValueError, match="Unsupported Ninja path expansion"):
        AUDIT.tokens(value)
