from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parent

QUESTION_BANKS: Dict[str, Dict[str, Any]] = {
    "CSA2": {
        "label": "Computer Science A2",
        "json": "A2Questions.json",
        "search_placeholder": "Search A2 CS topics — e.g. recursion, enumerated, floating point",
        "search_examples": ["recursion", "enumerated", "floating point", "binary search"],
    },
    "CSAS": {
        "label": "Computer Science AS",
        "json": "ASQuestions.json",
        "search_placeholder": "Look up AS topics like - SQL, Logic Gate, 2D array",
        "search_examples": ["Logic Gate", "SQL", "Router", "2D array"],
    },
    "CSIG": {
        "label": "Computer Science IGCSE",
        "json": "IGTheory.json",
        "search_placeholder": "Look up IGCSE concepts — e.g. lossy, sensors, flowchart",
        "search_examples": ["lossy compression", "sensor", "flowchart", "binary"],
    },
    "ECAS": {
        "label": "Economics AS",
        "json": "ASQuestions.json",
        "search_placeholder": "Search AS Economics MCQs — e.g. opportunity cost, demand, inflation",
        "search_examples": ["opportunity cost", "demand", "inflation", "market failure"],
    },
    "ECIG": {
        "label": "Economics IGCSE",
        "json": "IGCSEEconomics.json",
        "search_placeholder": "Search IGCSE Economics — e.g. opportunity cost, demand, inflation",
        "search_examples": ["opportunity cost", "demand", "inflation", "market failure"],
    },
    "PHAS": {
        "label": "Physics AS",
        "json": "ASPhysicsQB.json",
        "search_placeholder": "Search AS Physics — e.g. SHM, resistivity, acceleration",
        "search_examples": ["SHM", "resistivity", "acceleration", "electromagnetic"],
    },
    "PHIG": {
        "label": "Physics IGCSE",
        "json": "IGPQ.json",
        "search_placeholder": "Try GCSE ideas — e.g. momentum, refraction, graph",
        "search_examples": ["momentum", "refraction", "graph", "radiation"],
    },
    "PHA2": {
        "label": "Physics A2",
        "json": "A2Questions.json",
        "search_placeholder": "Search A2 Physics — e.g. capacitors, nuclei, simple harmonic",
        "search_examples": ["capacitor", "radioactive decay", "SHM", "magnetic flux"],
    },
}


def default_bank_id() -> str:
    return next(iter(QUESTION_BANKS.keys()))


def build_bank_config(bank_id: str, *, root_dir: str | Path | None = None) -> Dict[str, Any]:
    bank = QUESTION_BANKS.get(bank_id)
    if not bank:
        raise KeyError(f"Unknown question bank: {bank_id}")

    root_path = Path(root_dir) if root_dir is not None else PROJECT_ROOT
    base_dir = root_path / bank_id
    json_path = base_dir / bank["json"]
    if not base_dir.is_dir() or not json_path.exists():
        raise FileNotFoundError(f"Question bank content is missing for {bank_id}")

    config: Dict[str, Any] = {
        "id": bank_id,
        "label": bank["label"],
        "base_dir": str(base_dir),
        "json_path": str(json_path),
        "images_dir": str(base_dir / "images"),
        "notes_path": str(base_dir / "notes.json"),
    }
    if "search_placeholder" in bank:
        config["search_placeholder"] = bank["search_placeholder"]
    if "search_examples" in bank:
        config["search_examples"] = bank["search_examples"]
    return config


@lru_cache(maxsize=None)
def load_questions_data(bank_id: str, *, root_dir: str | Path | None = None) -> Any:
    config = build_bank_config(bank_id, root_dir=root_dir)
    with Path(config["json_path"]).open("r", encoding="utf-8") as file:
        payload = json.load(file)
    if isinstance(payload, dict) and "topics" in payload:
        return payload["topics"]
    return payload
