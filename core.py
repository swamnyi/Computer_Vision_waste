"""Shared class IDs, station rules and scan confirmation."""
import json
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLASSES = ("plastic_bottle", "metal_can", "cardboard_box", "banana_peel",
           "snack_wrapper", "paper_cup")
CHECK = "Check the station instructions."


def load_rules():
    rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
    for key in CLASSES:
        item = rules["items"][key]
        fields = ("question", "yes", "no") if "question" in item else ("destination",)
        for field in ("name", "material", *fields):
            if not item[field].strip():
                raise ValueError(f"Missing text for {key}: {field}")
    return rules


def destination(item, answer=None):
    if "question" not in item:
        return item["destination"]
    return item.get(answer, CHECK) if answer else CHECK


class ScanGate:
    """Require five agreeing observations within seven recent frames."""
    def __init__(self):
        self.window = deque(maxlen=7)
        self.anchor = None

    def reset(self):
        self.window.clear()
        self.anchor = None

    def observe(self, detections):
        if len(detections) > 1:
            self.reset()
            return None
        if not detections:
            self.window.append(None)
            return None
        key, x, y = detections[0]
        if self.anchor and (abs(x - self.anchor[0]) > .15 or abs(y - self.anchor[1]) > .15):
            self.reset()
        self.anchor = (x, y)
        self.window.append(key)
        return key if Counter(self.window)[key] >= 5 else None
