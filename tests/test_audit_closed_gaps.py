

def test_prose_just_is_not_parsed_as_a_recipe():
    """#86: JUST_RE parsed the English adverb — 'just the calibration' yielded
    recipe='the' and failed the gate; it fired during PR #81 and was worked
    around by REWORDING, which is the wrong fix. Recipe citations are
    backticked; prose is not."""
    from audit_closed_gaps import JUST_RE

    assert JUST_RE.findall("this covers just the calibration data") == []
    assert JUST_RE.findall("run `just build-db` first") == ["build-db"]
    assert JUST_RE.findall("then `just analyze-experimental data/x`") == \
        ["analyze-experimental"]
