"""A haptic route's pan / rate and a loop route's panMap / rateMap (contracts cue-table §4.4 / §5.6 / §10, DEC-113):
the cue table checks, the inventory checks, ``cues scan`` (Unity StreamPan / StreamRate bindings) and ``cues init``."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace

from hapbeat_helper import unity_scan
from hapbeat_helper.cue_inventory import validate_inventory
from hapbeat_helper.cue_table import validate_cue_table

from tests.test_cue_init import L, R, ev, inventory, run
from tests.test_unity_scan import write_wav

FIXTURES = Path(__file__).parent / "fixtures"


def table() -> dict:
    return json.loads((FIXTURES / "sample-cue-table.json").read_text(encoding="utf-8"))


def test_contracts_sample_has_pan_rate_and_is_valid():
    t = table()
    assert t["cues"]["grab"]["haptics"][0]["pan"] == -0.5 and t["cues"]["grab"]["haptics"][0]["rate"] == 1.25
    assert "panMap" in t["cues"]["rub"]["haptics"][0] and "rateMap" in t["cues"]["rub"]["haptics"][0]
    assert validate_cue_table(t) == []


def test_cue_table_rejects():
    def problems(path, value):
        t = table()
        target = t
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        return validate_cue_table(t)

    grab, rub = ["cues", "grab", "haptics", 0], ["cues", "rub", "haptics", 0]
    assert problems(grab + ["pan"], 1.5) == ["grab route 1: pan must be -1..1"]
    assert problems(grab + ["rate"], 0.2) == ["grab route 1: rate must be 0.25..4"]
    assert problems(grab + ["panMap"], {"points": [[1, 0]]}) == [
        "grab route 1: route panMap is for loop cues", "grab route 1: a route has pan or panMap, not both"]
    assert problems(rub + ["pan"], 0) == ["rub route 1: a route has pan or panMap, not both"]
    assert problems(rub + ["rate"], 1) == ["rub route 1: a route has rate or rateMap, not both"]
    assert problems(rub + ["rateMap"], {"points": [[1, 5]]})[0].startswith("rub route 1: route rateMap must be {points: [[input > 0, output 0.25..4]")
    assert problems(rub + ["panMap"], {"points": [[1, 0.5]], "intercept": -2})[0].startswith("rub route 1: route panMap must be")
    # A negative pan output is fine; input 0 is not a point.
    assert problems(rub + ["panMap"], {"points": [[0.5, -1], [1, 1]]}) == []
    assert problems(rub + ["rateMap"], {"points": [[0, 1]]})[0].startswith("rub route 1: route rateMap must be")


def test_inventory_checks():
    base = {"schema_version": 1, "engine": "unity", "events": [
        ev("a1", "Hit", pan=0.3, rate=0.8),
        ev("a2", "Rub", target=R, loop=True, levelMap={"points": [[1, 1]]}, rateMap={"points": [[1, 1.5]], "intercept": 0.8}),
    ]}
    assert validate_inventory(base) == []
    bad = copy.deepcopy(base)
    bad["events"][0].update(pan=-2, rate=0.1, panMap={"points": [[1, 0]]})
    bad["events"][1]["rate"] = 1
    errs = validate_inventory(bad)
    assert any("pan must be -1..1" in e for e in errs)
    assert any("rate must be 0.25..4" in e for e in errs)
    assert any("panMap is for loop items" in e for e in errs)
    assert any("has rate or rateMap, not both" in e for e in errs)


def binding(output: str, lo: float, hi: float, src="LocalPositionY", in_max="1", curve="0") -> dict:
    return {"outputParameter": output, "outputMin": str(lo), "outputMax": str(hi), "inputMin": "0", "inputMax": in_max,
            "sourceTransformPath": "", "sourceProperty": src, "ownerObjectName": "", "curveType": curve}


def scan_maps(bindings: list, loop=True) -> tuple[dict, list]:
    warnings: list[str] = []
    stub = SimpleNamespace(warn=warnings.append)
    return unity_scan._Scanner.binding_maps(stub, {"bindings": bindings}, loop, "Map entry 0 (Rub)"), warnings


def test_scan_pan_and_rate_bindings():
    # StreamRate is the binding output after StreamPan (Unity SDK BindingOutputParameter, track A).
    assert unity_scan.OUTPUT_MAPS[unity_scan.OUTPUT_RATE] == ("StreamRate", "rateMap")
    maps, warnings = scan_maps([binding("0", 0, 1), binding("1", -1, 1), binding("2", 0.5, 2, curve="2")])
    assert maps == {
        "levelMap": {"points": [[1, 1]], "curve": "linear"},
        "panMap": {"points": [[1, 1]], "intercept": -1, "curve": "linear"},
        "rateMap": {"points": [[1, 2]], "intercept": 0.5, "curve": "easeOut"},
    }
    assert warnings == []
    # The entry's only binding: written even without a strength binding; rate 1 at input 0 is the default intercept.
    maps, _ = scan_maps([binding("2", 1, 3)])
    assert maps == {"rateMap": {"points": [[1, 3]], "curve": "linear"}}


def test_scan_pan_rate_left_out():
    # Another input than the strength binding: the cue table has one loop input.
    maps, warnings = scan_maps([binding("0", 0, 1), binding("1", -1, 1, src="LocalPositionX")])
    assert "panMap" not in maps and any("StreamPan binding reads another input" in w for w in warnings)
    # Outside the kind's range.
    maps, warnings = scan_maps([binding("0", 0, 1), binding("2", 0, 2)])
    assert "rateMap" not in maps and any("outputs outside 0.25..4" in w for w in warnings)
    # A one-shot entry.
    maps, warnings = scan_maps([binding("1", -1, 1)], loop=False)
    assert maps == {} and warnings == ["Map entry 0 (Rub): StreamPan binding on a one-shot entry (left out)"]
    # Pan and rate without a strength binding: neither is the only binding.
    maps, warnings = scan_maps([binding("1", -1, 1), binding("2", 1, 2)])
    assert maps == {} and len(warnings) == 2


def test_init_writes_pan_rate_and_maps(capsys, tmp_path):
    root = tmp_path / "game"
    write_wav(root / "src" / "hit.wav", b"\x01\x00")
    write_wav(root / "src" / "rub.wav", b"\x02\x00")
    rate_map = {"points": [[1, 1.5]], "intercept": 0.8}
    inv = inventory(tmp_path, [
        ev("a1", "Hit", wav="src/hit.wav", pan=-0.4, rate=1.5),
        ev("a2", "Hit", target=R, wav="src/hit.wav", pan=-0.4, rate=1.5),
        ev("a3", "Rub", target="player_1/pos_neck", loop=True, wav="src/rub.wav", levelMap={"points": [[1, 1]]}, rateMap=rate_map),
        ev("a4", "Tap", target="player_1/pos_neck", wav="src/hit.wav", pan=0, rate=1),
    ])
    code, report = run(capsys, "--inventory", str(inv), "--out", str(root / "cues.json"), "--project-root", str(root))
    assert code == 0, report
    t = json.loads((root / "cues.json").read_text(encoding="utf-8"))
    assert t["cues"]["hit"]["haptics"] == [{"clip": "hit", "at": "hand", "gain": 1, "pan": -0.4, "rate": 1.5}]
    assert t["cues"]["rub"]["haptics"][0]["rateMap"] == rate_map
    assert "pan" not in t["cues"]["tap"]["haptics"][0] and "rate" not in t["cues"]["tap"]["haptics"][0]  # defaults left out
    assert validate_cue_table(t) == []


def test_init_does_not_merge_items_that_differ_in_pan(capsys, tmp_path):
    root = tmp_path / "game"
    write_wav(root / "src" / "hit.wav", b"\x01\x00")
    inv = inventory(tmp_path, [ev("a1", "Hit", wav="src/hit.wav", pan=-1), ev("a2", "Hit", target=R, wav="src/hit.wav", pan=1)])
    code, report = run(capsys, "--inventory", str(inv), "--out", str(root / "cues.json"), "--project-root", str(root))
    assert code == 0, report
    assert report["renamed"] and report["renamed"][0]["to"] == "hit_2"
    # Without pan they merge into one `hand` route (defaults compare as 0 / 1).
    inv = inventory(tmp_path, [ev("b1", "Hit", wav="src/hit.wav"), ev("b2", "Hit", target=R, wav="src/hit.wav", pan=0, rate=1)])
    code, report = run(capsys, "--inventory", str(inv), "--out", str(root / "cues2.json"), "--project-root", str(root))
    t = json.loads((root / "cues2.json").read_text(encoding="utf-8"))
    assert code == 0 and t["cues"]["hit"]["haptics"][0]["at"] == "hand"
    assert L  # the left wrist item is the default target of ev()
