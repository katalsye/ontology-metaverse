"""Prepare synthetic app-check data and validate it locally. Never uploads data."""
import argparse
from copy import deepcopy
import json
import logging
from pathlib import Path
import re

from run_paper_eval import Capture, MemoryStore, engine, run_stage
from scenarios import NS, UID, USER, location, obj, quest, stage, triple, user


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--uid", default="TEST_UID")
    parser.add_argument("--run-id", default="paper-device-01")
    args = parser.parse_args()
    for value in (args.uid, args.run_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
            parser.error("Use letters, digits, underscores or hyphens for uid/run-id")
    if args.output.exists():
        parser.error("Choose a fresh output directory")
    rows = user()
    for i in range(3):
        rows += location(i, companion=None if i < 2 else "친구",
                         place_name="논문테스트카페" if i < 2 else "논문테스트다른카페")
    for row in rows:
        for field in ("subject", "object"):
            if isinstance(row[field], str) and row[field].startswith(NS + "location_"):
                row[field] = row[field].replace(NS + "location_", NS + args.run_id + "_location_")
    target_a = NS + args.run_id + "_location_0"
    target_b = NS + args.run_id + "_location_1"
    answer_a = [triple(target_a, "companion", "친구랑", "string")]
    answer_b = [triple(target_b, "companion", "가족이랑", "string")]
    title = "오늘 논문테스트카페 누구랑 갔어?"
    stages = [stage(rows, *obj("coffee_cup", zone="desk"), *quest(title, [False, False])),
              stage(answer_a, *quest(title, [False, True])),
              stage(answer_a, *quest(title, [False, True])),
              stage(answer_b, *quest(title, [True, True]))]
    capture = Capture()
    logger = logging.getLogger()
    logger.addHandler(capture)
    store = MemoryStore()
    try:
        rules = Path(engine.RULES_PATH).read_text(encoding="utf-8")
        results = [run_stage(store, s, rules, capture) for s in stages]
    finally:
        logger.removeHandler(capture)
    # Verify which visit completed, not only the number of completed questions.
    for result, expected in zip(results, [(False, False), (True, False), (True, False), (True, True)]):
        saved = result["saved_documents"][f"quests/{UID}"]["quests"]
        statuses = {q["targetEntityUri"]: q["isCompleted"] for q in saved}
        result["target_status_passed"] = (statuses.get(target_a), statuses.get(target_b)) == expected
    passed = all(r["passed"] and r["target_status_passed"] for r in results)
    exported = deepcopy(rows)
    for row in exported:
        for field in ("subject", "object"):
            if row[field] == USER:
                row[field] = NS + "user_" + args.uid
        if row["predicate"] == NS + "uid":
            row["object"] = args.uid
    args.output.mkdir(parents=True)
    (args.output / "seed.json").write_text(json.dumps({
        "uid": args.uid, "run_id": args.run_id, "triples": exported,
        "scope": "synthetic triples; no sensor or Gemma extraction; upload only seed to test account",
        "targets": [target_a, target_b],
        "answer_reference_only": [answer_a, answer_b],
        "expected": "coffee_cup on desk; two pending questions; answer each via app"
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "offline-check.json").write_text(json.dumps({
        "passed": passed, "scope": "local inference only; uid remapped to paper_eval for validation",
        "results": results
    }, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Device fixture: {len(rows)} seed triples; {len(results)} stages; passed={passed}; no upload")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
