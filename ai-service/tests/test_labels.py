import json

import pytest

from app.labels import CATEGORIES, LabelMapper, load_override

M = LabelMapper()


@pytest.mark.parametrize("raw,cat", [
    ("D00 Longitudinal", "longitudinal_crack"), ("D00", "longitudinal_crack"), ("D01", "longitudinal_crack"),
    ("d00_longitudinal_crack", "longitudinal_crack"), ("Longitudinal crack", "longitudinal_crack"),
    ("LONGITUDINAL", "longitudinal_crack"),
    ("D10 Transverse", "transverse_crack"), ("d10", "transverse_crack"), ("transverse-crack", "transverse_crack"),
    ("D20 Alligator", "alligator_crack"), ("Alligator crack", "alligator_crack"),
    ("alligator_cracking", "alligator_crack"), ("fatigue crack", "alligator_crack"),
    ("D40 Pothole", "pothole"), ("d40_pothole", "pothole"), ("  POTHOLE ", "pothole"), ("Pot Hole", "pothole"),
    ("pothole", "pothole"), ("D40", "pothole"),
])
def test_known(raw, cat):
    assert M.category(raw) == cat


@pytest.mark.parametrize("raw", ["D43", "D44", "D50", "repair", "rutting", "Manhole", "0", "", "crosswalk blur",
                                 "D400", "D4"])
def test_unknown_is_other_damage(raw):
    cat, recognised = M.lookup(raw)
    assert cat == "other_damage" and recognised is False


def test_describe_reports_unmapped():
    mapping, unmapped = M.describe(["D00 Longitudinal", "D44 Crosswalk", "repair"])
    assert mapping["D00 Longitudinal"] == "longitudinal_crack"
    assert mapping["D44 Crosswalk"] == "other_damage"
    assert unmapped == ["D44 Crosswalk", "repair"]


def test_override_file(tmp_path):
    p = tmp_path / "map.json"
    p.write_text(json.dumps({"Rutting": "other_damage", "D43": "transverse_crack", "weird_pit": "pothole"}))
    m = LabelMapper(load_override(str(p)))
    assert m.category("D43") == "transverse_crack"          # override beats built-in fallback
    assert m.category("weird pit") == "pothole"              # override keys are spacing-insensitive
    mapping, unmapped = m.describe(["Rutting", "D43", "D50"])
    assert unmapped == ["D50"]                               # explicit other_damage mapping counts as mapped


def test_override_can_beat_builtin(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"D40 Pothole": "other_damage"}))
    assert LabelMapper(load_override(str(p))).category("d40_pothole") == "other_damage"


def test_override_invalid_category(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"x": "bogus"}))
    with pytest.raises(ValueError):
        load_override(str(p))
    p.write_text("[1]")
    with pytest.raises(ValueError):
        load_override(str(p))


def test_all_outputs_are_contract_categories():
    for raw in ["D00", "D10", "D20", "D40", "x"]:
        assert M.category(raw) in CATEGORIES
