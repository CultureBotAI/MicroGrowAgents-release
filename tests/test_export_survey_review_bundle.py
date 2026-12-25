"""The name check of the survey review bundle's exporter (#2293 to #2298, #2301 to #2305). Every name here is made up."""
from __future__ import annotations

import json

import pytest

from scripts.adhoc import export_survey_review_bundle_20261218 as exporter


def hits(names: list[str], text: str) -> int:
    return sum(len(pattern.findall(text)) for pattern in exporter.name_patterns(names))


def test_a_two_letter_part_of_a_name_is_checked() -> None:
    assert hits(["Bo Quillfeather"], "returned by Bo on Monday") == 1


@pytest.mark.parametrize("text", ["sent to zed", "sent to Zed", "sent to ZED"])
def test_a_short_name_is_found_as_written_capitalised_and_in_capitals(text: str) -> None:
    assert hits(["zed"], text) == 1


def test_a_short_name_is_not_found_in_another_letter_case_or_inside_a_word() -> None:
    assert hits(["Bo"], "bo is a word here, and so are Bob, elbow and BOLD") == 0


def test_a_long_name_is_found_in_any_letter_case() -> None:
    assert hits(["Quillfeather"], "QUILLFEATHER, quillfeather and QuillFeather") == 3


def test_a_name_of_several_words_is_checked_whole_and_by_part() -> None:
    patterns = exporter.name_patterns(["Bo Quillfeather"])

    assert len(patterns) == 3  # the whole name, "Quillfeather" and "Bo": one pattern for each
    assert hits(["Bo Quillfeather"], "Quillfeather alone") == 1


@pytest.mark.parametrize("names", [["Q"], ["Bo Quillfeather", "Y"], ["Q R"], ["B. Q."]])
def test_a_term_with_no_part_long_enough_to_check_is_refused(names: list[str]) -> None:
    with pytest.raises(SystemExit, match="no part of two characters"):
        exporter.name_patterns(names)


def test_a_one_letter_part_beside_a_longer_one_is_left_out_without_refusing() -> None:
    assert hits(["Q Quillfeather"], "Q is a letter; quillfeather is not") == 1


def test_a_reviewed_string_is_kept_and_counted_while_the_name_elsewhere_is_still_found() -> None:
    patterns = exporter.name_patterns(["Reed"])
    text = "the {REED_SWITCH_STATE} placeholder twice, {REED_SWITCH_STATE}, and a note from Reed"

    assert exporter.listed_name_hits(text, patterns, keep=[]) == (3, 0)
    assert exporter.listed_name_hits(text, patterns, keep=["{REED_SWITCH_STATE}"]) == (1, 2)


@pytest.mark.parametrize(("term", "text"), [
    ("Quillfeather, Bo", "reviewed by Quillfeather on Monday"),
    ("Reed-Quillfeather", "reviewed by quillfeather on Monday"),
    ("Quillfeather (Bo)", "returned by Bo."),
    ("bo_quillfeather", "reviewed by Quillfeather on Monday"),
])
def test_a_term_is_split_at_punctuation_as_well_as_spaces(term: str, text: str) -> None:
    assert hits([term], text) == 1


def test_a_name_written_with_a_combining_accent_is_found_in_text_with_the_single_letter() -> None:
    patterns = exporter.name_patterns(["Jose\u0301 Quill"])

    assert exporter.listed_name_hits(exporter.texts_to_check("note.md", "from Jos\u00e9".encode())[0], patterns, []) == (1, 0)


def test_a_name_escaped_in_a_json_file_is_found() -> None:
    patterns = exporter.name_patterns(["Jos\u00e9 Quill"])
    data = json.dumps({"comment": "read by Jos\u00e9", "path": "a/b"}).encode()
    assert b"\\u00e9" in data

    found = [exporter.listed_name_hits(text, patterns, [])[0] for text in exporter.texts_to_check("record.json", data)]

    assert max(found) == 1


def test_a_file_with_no_escape_and_no_accent_that_is_not_json_has_one_form_to_check() -> None:
    assert exporter.texts_to_check("table.tsv", b"item\tjudgement\n") == ["item\tjudgement\n"]


def test_a_json_file_that_does_not_parse_is_refused() -> None:
    with pytest.raises(SystemExit, match="record.json: not valid JSON"):
        exporter.texts_to_check("record.json", b"{not json")


def test_each_copy_of_the_record_has_its_own_marks_hash() -> None:
    record = {"copies": {"first": {"marks_sha256": "a" * 64}, "second": {"marks_sha256": "b" * 64}}}

    assert exporter.roles_by_marks_hash(record) == {"a" * 64: "first", "b" * 64: "second"}


def test_two_copies_with_the_same_marks_table_are_refused() -> None:
    record = {"copies": {"first": {"marks_sha256": "a" * 64}, "second": {"marks_sha256": "a" * 64}}}

    with pytest.raises(SystemExit, match="first and second have the same marks table"):
        exporter.roles_by_marks_hash(record)


def test_a_kept_string_belongs_to_the_file_it_was_read_in() -> None:
    lines = ["# read on a made-up date", "", "conclusions/a.md\t{REED_SWITCH_STATE}", "conclusions/a.md\t{REED_RELAY}"]

    keep = exporter.read_keep(lines, {"conclusions/a.md", "conclusions/b.md"}, exporter.name_patterns(["Reed"]))

    assert keep == {"conclusions/a.md": ["{REED_SWITCH_STATE}", "{REED_RELAY}"]}
    assert keep.get("conclusions/b.md", []) == []


@pytest.mark.parametrize(("line", "why"), [
    ("{REED_SWITCH_STATE}", "not written as file, tab, string"),
    ("conclusions/c.md\t{REED_SWITCH_STATE}", "is not a file of the copy"),
    ("conclusions/a.md\t", "not written as file, tab, string"),
])
def test_a_kept_line_without_a_file_of_the_copy_is_refused(line: str, why: str) -> None:
    with pytest.raises(SystemExit, match=why):
        exporter.read_keep([line], {"conclusions/a.md"}, exporter.name_patterns(["Reed"]))


def test_a_names_file_that_gives_no_term_is_refused() -> None:
    with pytest.raises(SystemExit, match="no listed term"):
        exporter.name_patterns([])


@pytest.mark.parametrize("text", ["survey_Quillfeather2.docx", "2Quillfeather", "copy_of_Bo2"])
def test_a_name_next_to_a_digit_or_an_underscore_is_found(text: str) -> None:
    assert hits(["Bo Quillfeather"], text) == 1


def test_initials_are_stripped_and_matched_as_whole_tokens() -> None:
    patterns = exporter.initials_patterns("XQ, YZ")

    assert [len(pattern.findall("(YZ) and /XQ/ but not XQY, AYZ or yz")) for pattern in patterns] == [1, 1]


@pytest.mark.parametrize("value", ["", " , "])
def test_an_empty_list_of_initials_is_refused(value: str) -> None:
    with pytest.raises(SystemExit, match="no initials"):
        exporter.initials_patterns(value)


@pytest.mark.parametrize("value", ["read on Monday\nQuillfeather agreed", "read on Monday\tQuillfeather agreed"])
def test_a_name_after_a_newline_or_a_tab_inside_a_json_string_is_found(value: str) -> None:
    patterns = exporter.name_patterns(["Quillfeather"])
    data = json.dumps({"comment": [value, 3, None], "nested": {"deeper": True}}).encode()

    found = [exporter.listed_name_hits(text, patterns, [])[0] for text in exporter.texts_to_check("record.json", data)]

    assert max(found) == 1


def test_a_name_used_as_a_json_key_is_found() -> None:
    patterns = exporter.name_patterns(["Quillfeather"])
    data = json.dumps({"copies": [{"n\u0303ame": 1, "Quillfeather": {"marks": 2}}]}).encode()

    assert exporter.listed_name_hits(exporter.texts_to_check("record.json", data)[1], patterns, []) == (1, 0)


@pytest.mark.parametrize("text", ["/Users/qfeather/notes", "/home/qfeather", "projects/-Users-qfeather-Documents-work/memory"])
def test_a_home_path_is_found_with_slashes_and_joined_by_dashes(text: str) -> None:
    assert len(exporter.HOME.findall(text)) == 1


@pytest.mark.parametrize("text", ["~/agent-work/notes", "the home page and its Users table", "a take-home message"])
def test_text_without_an_account_folder_is_not_a_home_path(text: str) -> None:
    assert exporter.HOME.findall(text) == []


def test_a_long_term_listed_in_two_letter_cases_is_counted_once() -> None:
    assert hits(["Quillfeather", "quillfeather"], "from Quillfeather") == 1


@pytest.mark.parametrize("string", ["Reed", "REED", "(Reed)", "Reed Quillfeather", "quillfeather, reed"])
def test_a_kept_string_that_holds_nothing_but_a_listed_name_is_refused(string: str) -> None:
    with pytest.raises(SystemExit, match="holds nothing but a listed name"):
        exporter.read_keep([f"conclusions/a.md\t{string}"], {"conclusions/a.md"}, exporter.name_patterns(["Reed Quillfeather"]))


def test_a_kept_string_that_does_not_occur_in_its_file_is_refused() -> None:
    with pytest.raises(SystemExit, match="conclusions/a.md: a kept string does not occur in it"):
        exporter.kept_strings_occur("conclusions/a.md", ["the {REED_SWITCH_STATE} placeholder"], ["{REED_RELAY}"])


def test_a_kept_string_that_occurs_in_its_file_passes() -> None:
    exporter.kept_strings_occur("conclusions/a.md", ["no such thing", "the {REED_RELAY} placeholder"], ["{REED_RELAY}"])


@pytest.mark.parametrize("text", ["github.example/bquillfeather", "data/BQuillfeather/x", "the Quillfeathers copy"])
def test_a_long_part_of_a_name_is_found_joined_to_other_letters(text: str) -> None:
    assert hits(["Bo Quillfeather"], text) == 1


def test_a_long_name_whose_casefold_is_not_its_spelling_is_found_as_written() -> None:
    assert hits(["Stra\u00dfer"], "returned by Stra\u00dfer") == 1


def test_the_terms_of_a_names_file_are_its_first_fields() -> None:
    lines = ["# made-up terms", "", "Bo Quillfeather\t[the second reader]", "  Reed  "]

    assert exporter.read_names(lines) == ["Bo Quillfeather", "Reed"]


@pytest.mark.parametrize("lines", [[], ["# comments only", "", "   "]])
def test_a_names_file_with_no_term_is_refused_before_the_account_name_is_added(lines: list[str]) -> None:
    with pytest.raises(SystemExit, match="the names file gives no listed term"):
        exporter.read_names(lines)


def most_hits(names: list[str], name: str, data: bytes, keep: tuple[str, ...] = ()) -> int:
    """The largest count of listed names over the forms of a file, as the exporter takes it."""
    patterns = exporter.name_patterns(names)
    forms, _ = exporter.forms_to_check(name, data, list(keep))
    return max(exporter.listed_name_hits(text, patterns, [])[0] for text in forms)


@pytest.mark.parametrize(("listed", "text"), [
    ("Jos\u00e9 Quill", "from Jose"),
    ("Jos\u00e9 Quill", "from JOSE"),
    ("Stra\u00dfer", "returned by Strasser"),
    ("Stra\u00dfer", "returned by STRASSER"),
    ("S\u00f8ren \u0141uk", "read by Soren"),
    ("S\u00f8ren \u0141uk", "read by Luk"),
])
def test_a_name_listed_with_an_accent_or_a_special_letter_is_found_written_without_it(listed: str, text: str) -> None:
    assert hits([listed], text) == 1


@pytest.mark.parametrize(("listed", "text"), [
    ("Jose Quill", "from Jos\u00e9"),
    ("Jose Quill", "from Jose\u0301"),
    ("Jose Quill", "from JOS\u00c9"),
    ("Strasser", "returned by Stra\u00dfer"),
    ("Strasser", "returned by STRA\u1e9eER"),
    ("Soren Luk", "read by S\u00f8ren"),
    ("Soren Luk", "read by \u0141uk"),
    ("Quillfeather", "read by Quill\uff46eather"),
])
def test_a_name_listed_without_an_accent_is_found_written_with_it(listed: str, text: str) -> None:
    assert most_hits([listed], "note.md", text.encode()) >= 1


def test_plain_text_keeps_its_letter_case_so_a_short_name_is_still_not_found_as_a_lower_case_word() -> None:
    assert exporter.plain("Zo\u00eb, zo\u00eb, Stra\u00dfe, STRA\u1e9eE and \ufb01n") == "Zoe, zoe, Strasse, STRASSE and fin"
    assert most_hits(["Zoe"], "note.md", "the zo\u00eb of the plot".encode()) == 0


@pytest.mark.parametrize("escape", ["\\u0061", "\\U00000061", "\\x61"])
@pytest.mark.parametrize("name", ["note.md", "table.tsv", "script.py"])
def test_a_name_written_with_an_escape_in_a_file_that_is_not_json_is_found(name: str, escape: str) -> None:
    data = f'line = "read by Quillfe{escape}ther"\n'.encode()

    assert hits(["Quillfeather"], data.decode()) == 0
    assert most_hits(["Quillfeather"], name, data) == 1


def test_an_escape_that_is_half_of_a_pair_or_no_character_does_not_stop_the_check() -> None:
    data = b"a pair \\ud83d\\ude00, a half \\ud83d and too large \\U00110000, then Quillfeather"

    assert most_hits(["Quillfeather"], "note.md", data) == 1


def test_every_value_of_a_repeated_json_key_is_checked() -> None:
    data = b'{"comment": "read by Quillfeather", "comment": "nothing here", "inner": {"a": "Reed", "a": 1}}'

    parsed = exporter.texts_to_check("record.json", data)[1]

    assert exporter.listed_name_hits(parsed, exporter.name_patterns(["Quillfeather"]), []) == (1, 0)
    assert exporter.listed_name_hits(parsed, exporter.name_patterns(["Reed"]), []) == (1, 0)


def test_a_kept_string_is_passed_over_in_every_form_of_its_file() -> None:
    string = "{JOS\u00c9_STATE}"
    as_text = f"the {string} placeholder, twice: {string}".encode()

    assert most_hits(["Jos\u00e9"], "conclusions/a.md", as_text) == 2
    assert most_hits(["Jos\u00e9"], "conclusions/a.md", as_text, keep=(string,)) == 0
    assert most_hits(["Jose"], "conclusions/a.md", as_text, keep=(string,)) == 0
    assert exporter.forms_to_check("conclusions/a.md", as_text, [string])[1] == 2


def test_a_kept_string_of_a_json_file_is_listed_as_the_file_writes_it_and_as_it_parses() -> None:
    string = "{JOS\u00c9_STATE}"
    as_json = json.dumps({"note": f"the {string} placeholder"}).encode()
    written = "{JOS\\u00c9_STATE}"
    assert written.encode() in as_json

    assert most_hits(["Jos\u00e9"], "record.json", as_json, keep=(string,)) == 1  # the spelling with the escape was not listed
    assert most_hits(["Jos\u00e9"], "record.json", as_json, keep=(string, written)) == 0


@pytest.mark.parametrize(("listed", "kept", "data"), [
    ("Jos\u00e9", "{JOS\u00c9_STATE}", "the {JOS\u00c9_STATE} placeholder and {JOSE_STATE}"),
    ("Jose", "{JOSE_STATE}", "the {JOSE_STATE} placeholder and {JOS\u00c9_STATE}"),
    ("Jose", "{JOSE_STATE}", "the {JOSE_STATE} placeholder and {JOSE\u0301_STATE}"),
    ("Reed", "Reed bed", "a Reed bed, and R\\u0065ed bed"),
    ("Reed", "Reed bed", "a Reed bed, and R\\x65ed bed"),
])
def test_a_kept_string_is_not_passed_over_in_a_spelling_nobody_read(listed: str, kept: str, data: str) -> None:
    assert most_hits([listed], "conclusions/a.md", data.encode(), keep=(kept,)) == 1


@pytest.mark.parametrize(("kept", "data"), [
    ("{JOSE_STATE}", "the {JOS\u00c9_STATE} placeholder"),
    ("Reed bed", "a R\\u0065ed bed"),
])
def test_a_kept_string_that_is_in_its_file_in_another_spelling_only_is_refused(kept: str, data: str) -> None:
    bases = exporter.bases_to_check("conclusions/a.md", data.encode())

    with pytest.raises(SystemExit, match="conclusions/a.md: a kept string does not occur in it"):
        exporter.kept_strings_occur("conclusions/a.md", bases, [kept])


def test_the_texts_a_kept_string_is_looked_for_in_are_the_file_as_written_and_as_parsed() -> None:
    data = json.dumps({"note": "caf\u00e9"}).encode()

    assert exporter.bases_to_check("record.json", data) == ['{"note": "caf\\u00e9"}', "note\ncaf\u00e9"]
    assert exporter.bases_to_check("note.md", b"plain") == ["plain"]


def test_a_capital_that_becomes_two_letters_takes_the_case_of_the_letter_after_it() -> None:
    assert exporter.plain("\u00c6sa, \u00deOR, \u00deor, \u0152uvre, \u0152UVRE, \u00c6") == "Aesa, THOR, Thor, Oeuvre, OEUVRE, AE"


@pytest.mark.parametrize(("listed", "text"), [
    ("Aesa", "read by \u00c6sa"),
    ("Aesa", "read by \u00c6SA"),
    ("Thor", "read by \u00deor"),
    ("Thor", "read by \u00deOR"),
    ("\u00c6sa", "read by Aesa"),
])
def test_a_short_name_with_a_capital_ligature_or_thorn_is_found_in_either_spelling(listed: str, text: str) -> None:
    assert most_hits([listed], "note.md", text.encode()) == 1


@pytest.mark.parametrize(("listed", "string"), [
    ("Jose Quill", "Jos\u00e9"),
    ("Jos\u00e9 Quill", "JOSE"),
    ("Strasser", "(Stra\u00dfer)"),
    ("Reed", "R\\u0065ed"),
    ("Reed", "\\x52eed"),
])
def test_a_kept_string_that_is_a_listed_name_in_another_spelling_is_refused(listed: str, string: str) -> None:
    with pytest.raises(SystemExit, match="holds nothing but a listed name"):
        exporter.read_keep([f"conclusions/a.md\t{string}"], {"conclusions/a.md"}, exporter.name_patterns([listed]))


def test_a_kept_string_hides_a_listed_name_and_nothing_else() -> None:
    kept = "{REED_SWITCH at /home/qfeather for XQ}"
    data = f"the {kept} placeholder and a note from Reed".encode()

    counts, passed_over = exporter.counts_in_file(
        "conclusions/a.md", data, exporter.name_patterns(["Reed"]), exporter.initials_patterns("XQ"), [kept]
    )

    assert counts == {"listed name": 1, "email": 0, "home path": 1, "initials": 1}
    assert passed_over == 1


def test_the_counts_of_a_file_are_the_largest_over_its_forms() -> None:
    data = json.dumps({"note": "read by Quillfe\u00e4ther", "path": "a/b"}).encode()

    counts, passed_over = exporter.counts_in_file(
        "record.json", data, exporter.name_patterns(["Quillfeather"]), exporter.initials_patterns("XQ"), []
    )

    assert counts == {"listed name": 1, "email": 0, "home path": 0, "initials": 0}
    assert passed_over == 0


def test_a_small_letter_that_becomes_two_takes_capitals_inside_a_word_in_capitals() -> None:
    assert exporter.plain("VO\u00df, Vo\u00df, STRA\u00dfE, Stra\u00dfe, S\u00f8, S\u00d8REN") == "VOSS, Voss, STRASSE, Strasse, So, SOREN"


@pytest.mark.parametrize(("listed", "text"), [
    ("Voss", "read by VO\u00df"),
    ("Vo\u00df", "read by VO\u00df"),
    ("Soren", "read by S\u01ffren"),
    ("Aesa", "read by \u01fcsa"),
    ("Aesa", "read by \u01e2sa"),
    ("Jose", "read by Jos\u00e9\u1d43 and others"),
    ("Jose", "read by Jos\u00e9\u2122"),
    ("Jose", "read by Jos\u00e9\u00b2"),
    ("Jose", "read by JOS\u00c9\u2081"),
])
def test_a_short_name_is_found_in_three_further_spellings(listed: str, text: str) -> None:
    assert most_hits([listed], "note.md", text.encode()) >= 1  # two patterns of one term can find the same word


def test_plain_letters_without_the_compatibility_mapping_read_a_superscript_as_a_separator() -> None:
    assert exporter.plain("Jos\u00e9\u1d43, x\u00b2 and \ufb01n", compatible=False) == "Jose , x  and fin"
    assert exporter.plain("Jos\u00e9\u1d43, x\u00b2 and \ufb01n") == "Josea, x2 and fin"


def test_a_name_written_in_compatibility_letters_is_still_found() -> None:
    assert most_hits(["Quillfeather"], "note.md", "read by \uff31uillfeather".encode()) == 1


@pytest.mark.parametrize("backslashes", [2, 3, 4])
@pytest.mark.parametrize("escape", ["u0061", "U00000061", "x61"])
def test_a_letter_escaped_more_than_once_is_found(escape: str, backslashes: int) -> None:
    data = ('x = "read by Quillfe' + "\\" * backslashes + escape + 'ther"\n').encode()

    assert most_hits(["Quillfeather"], "note.md", data) == 1


def test_a_name_in_a_json_string_nested_two_levels_deep_is_found() -> None:
    inner = '{"comment": "read by Quillfe\\u0061ther"}'
    data = json.dumps({"payload": json.dumps({"payload": inner})}).encode()
    assert b"\\\\\\\\u0061" in data

    assert most_hits(["Quillfeather"], "record.json", data) == 1


@pytest.mark.parametrize("term", ["M\u00aa", "X\u00b2"])
def test_a_term_whose_derived_form_has_nothing_to_check_is_accepted_as_listed(term: str) -> None:
    assert hits([term, "Quill"], f"read by {term}.") >= 1


def test_a_term_with_nothing_to_check_as_listed_is_still_refused() -> None:
    with pytest.raises(SystemExit, match="no part of two characters"):
        exporter.name_patterns(["Quill", "\u00aa"])


@pytest.mark.parametrize("text", [
    "read by Quill\u00adfeather",
    "read by Quill\u200bfeather",
    "read by Quill\u200dfea\u2060ther",
    "read by Quill\\u00adfeather",
])
def test_a_name_with_an_invisible_format_character_inside_it_is_found(text: str) -> None:
    assert hits(["Quillfeather"], text) == 0
    assert most_hits(["Quillfeather"], "note.md", text.encode()) == 1


@pytest.mark.parametrize("text", [
    "read by \uff2aose\u1d43 and others",
    "read by Jo\u017fe\u1d43",
    "read by Jose\u2776 and others",
    "read by Jose\u2161",
])
def test_a_short_name_with_a_footnote_mark_of_any_kind_beside_it_is_found(text: str) -> None:
    assert most_hits(["Jose"], "note.md", text.encode()) == 1


@pytest.mark.parametrize("listed", ["Jos\u00e9", "Jose"])
@pytest.mark.parametrize("data", [rb"b'Jos\xc3\xa9 returned'", rb"b'Jos\\xc3\\xa9 returned'", rb"'Jos\xe9 returned'"])
def test_an_accented_letter_written_as_byte_escapes_is_found(data: bytes, listed: str) -> None:
    assert most_hits([listed], "run.log", data) >= 1


def test_byte_escapes_that_are_not_utf8_are_read_one_by_one() -> None:
    assert exporter.unescaped(r"\xc3\xa9, \xe9 and \xc3(") == "\u00e9, \u00e9 and \u00c3("


@pytest.mark.parametrize("escape", ["\\n", "\\t", "\\r", "\\\\n"])
def test_a_short_name_right_after_a_control_escape_is_found(escape: str) -> None:
    data = f'print("{escape}Reed returned the copy")\n'.encode()

    assert hits(["Reed"], data.decode()) == 0
    assert most_hits(["Reed"], "script.py", data) == 1


def test_a_kept_string_does_not_hide_the_part_of_a_longer_name_it_overlaps() -> None:
    data = b"sent by Quillfeather bed notes, written on a feather bed"

    assert most_hits(["Quillfeather"], "conclusions/a.md", data, keep=("feather bed",)) == 1
    assert exporter.forms_to_check("conclusions/a.md", data, ["feather bed"])[1] == 1


def test_a_kept_string_that_stands_only_inside_a_longer_word_does_not_occur() -> None:
    with pytest.raises(SystemExit, match="conclusions/a.md: a kept string does not occur in it"):
        exporter.kept_strings_occur("conclusions/a.md", ["sent by Quillfeather bed notes"], ["feather bed"])


def test_reading_control_escapes_does_not_take_away_a_name_that_follows_a_backslash() -> None:
    data = b'p = "C:\\\\data\\\\b\\u0061rnaby"\n'
    assert data == rb'p = "C:\\data\\b\u0061rnaby"' + b"\n"

    assert hits(["Barnaby"], data.decode()) == 0
    assert most_hits(["Barnaby"], "script.py", data) == 1


def test_control_escapes_are_read_only_when_asked() -> None:
    assert exporter.unescaped(r"a\nb and \u0063") == r"a\nb and c"
    assert exporter.unescaped(r"a\nb and \u0063", control=True) == "a b and c"


def test_a_kept_string_written_right_after_a_control_escape_is_listed_with_the_escape() -> None:
    data = json.dumps({"note": "line one\nReed bed here"}).encode()
    assert rb"\nReed bed" in data

    assert most_hits(["Reed"], "record.json", data, keep=("Reed bed",)) == 1  # stops the export: the written text is not passed over
    assert most_hits(["Reed"], "record.json", data, keep=("Reed bed", "\\nReed bed")) == 0
