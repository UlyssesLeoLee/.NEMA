import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bodice_config_has_five_required_actions():
    cfg = json.loads((ROOT / "model/anchors/bodice_dynamics_v883.json").read_text())
    names = {x["name"] for x in cfg["actions"]}
    assert names == {
        "Breathing_Natural", "Torso_Twist_LR", "Arms_Raise_Return",
        "Torso_Flex_Extend", "Dance_Composite"
    }
    assert sum(x["end"] - x["start"] + 1 for x in cfg["actions"]) == 720


def test_contract_keeps_model_edits_non_destructive():
    text = (ROOT / "docs/ARIADNE_V883_BODICE_FIT_DYNAMICS.md").read_text()
    assert "never overwrite source" in text
    assert "NOT ACCEPTED" in text
    assert "unsigned" in text.lower()
