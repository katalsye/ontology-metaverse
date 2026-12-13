"""Run production inference against synthetic inputs and local I/O doubles.

This is NOT a Firebase emulator, Unity E2E test, LLM benchmark or user study.
Run from any directory; every output directory is created fresh (no overwrite).
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from importlib.metadata import distributions
import json
import logging
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import sys
from time import perf_counter
import traceback
from unittest.mock import patch
import csv

FUNCTIONS = Path(__file__).resolve().parents[1]
ROOT = FUNCTIONS.parent
sys.path.insert(0, str(FUNCTIONS))

from rdflib import Graph, RDF, URIRef  # noqa: E402
import ontology_engine as engine  # noqa: E402
import fcm_sender  # noqa: E402
from offline_store import MemoryStore  # noqa: E402
from scenarios import UID, USER, scenarios  # noqa: E402


class Capture(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages = []

    def emit(self, record):
        self.messages.append({"level": record.levelname, "logger": record.name,
                              "message": record.getMessage()})


def git(*args):
    proc = subprocess.run(
        ["git", "-c", f"safe.directory={ROOT.as_posix()}", *args],
        cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True)
    return proc.stdout.strip() if proc.returncode == 0 else "unavailable"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def deny_network(*args, **kwargs):
    raise RuntimeError("Network is disabled for the offline paper evaluation")


def observe(store):
    g = Graph()
    latest = store.bucket.blob(f"graphs/{UID}/latest.ttl")
    if latest.exists():
        g.parse(data=latest.download_as_bytes().decode(), format="turtle")
    user_uri = URIRef(USER)
    graph_quests = defaultdict(list)
    for q in g.objects(user_uri, engine.PROD.receivesQuest):
        title = str(g.value(q, engine.PROD.title) or "")
        values = sorted(v.toPython() for v in g.objects(q, engine.PROD.isCompleted))
        graph_quests[title].extend(values)
    graph_objects = Counter(str(g.value(o, engine.PROD.objectType))
                            for o in g.objects(user_uri, engine.PROD.hasRoomObject)
                            if (o, RDF.type, engine.PROD.RoomObject) in g)
    graph_persona = defaultdict(set)
    for p in g.objects(user_uri, engine.PROD.hasPersona):
        for key in ("energyType", "socialPreference", "lifePattern", "recoveryLevel"):
            graph_persona[key].update(str(v) for v in g.objects(p, engine.PROD[key]))

    docs = store.documents
    saved_quests = docs.get(f"quests/{UID}", {}).get("quests", [])
    saved_objects = docs.get(f"room_objects/{UID}", {}).get("objects", [])
    saved_persona = docs.get(f"users/{UID}", {}).get("persona", {})
    document_quests = defaultdict(list)
    zones = defaultdict(set)
    for q in saved_quests:
        document_quests[q["title"]].append(q["isCompleted"])
    for o in saved_objects:
        zones[o["objectType"]].add(o["placementZone"])
    return {
        "graph": {
            "quests": {k: sorted(v) for k, v in graph_quests.items()},
            "objects": dict(graph_objects),
            "persona": {k: sorted(v) for k, v in graph_persona.items()},
        },
        "documents": {
            "quests": {k: sorted(v) for k, v in document_quests.items()},
            "objects": dict(Counter(o["objectType"] for o in saved_objects)),
            "zones": {k: sorted(v) for k, v in zones.items()},
            "persona": {k: [v] for k, v in saved_persona.items() if v and k != "updatedAt"},
        },
    }


def lookup(observation, path):
    value = observation
    for key in path:
        if key not in value:
            return 0 if path[1] == "objects" else []
        value = value[key]
    return value


def run_stage(store, stage, rules, capture):
    for i, row in enumerate(stage["input"]):
        store.documents[f"temp_triples/{UID}/items/{i:04d}"] = deepcopy(row)

    capture.messages.clear()
    exception = None
    result = None
    with ExitStack() as stack:
        # Actual validation, aggregation, all 44 rules, deduplication, output
        # serialization and temp-data cleanup execute inside run_inference.
        stack.enter_context(patch.object(engine, "_init_firebase"))
        stack.enter_context(patch.object(engine.firestore, "client", return_value=store))
        # The double executes sequentially; cloud transaction retries are not measured.
        stack.enter_context(patch.object(engine.firestore, "transactional", side_effect=lambda fn: fn))
        stack.enter_context(patch.object(engine, "_send_quest_notifications"))
        stack.enter_context(patch.object(engine.storage, "bucket", return_value=store.bucket))
        stack.enter_context(patch.object(fcm_sender, "send_room_updated_to_followers", return_value=0))
        stack.enter_context(patch.object(fcm_sender, "send_quest_completed_notification", return_value=0))
        stack.enter_context(patch.object(socket.socket, "connect", side_effect=deny_network))
        stack.enter_context(patch.object(socket, "create_connection", side_effect=deny_network))
        started = perf_counter()
        try:
            result = engine.run_inference(UID, "offline-only", rules)
        except Exception:
            exception = traceback.format_exc()
        elapsed_ms = (perf_counter() - started) * 1000

    observation = observe(store)
    checks = []
    for spec in stage["checks"]:
        actual = lookup(observation, spec["path"])
        checks.append({**spec, "actual": actual, "passed": actual == spec["expected"]})
    # Do not let swallowed rule exceptions or missing output count as success.
    errors = [r for r in capture.messages if r["level"] in ("ERROR", "CRITICAL")]
    temp_count = sum(k.startswith(f"temp_triples/{UID}") for k in store.documents)
    checks += [
        {"label": "engine returned ok", "expected": "ok",
         "actual": (result or {}).get("status"), "passed": (result or {}).get("status") == "ok"},
        {"label": "no engine errors", "expected": 0, "actual": len(errors), "passed": not errors},
        {"label": "temp inputs consumed", "expected": 0, "actual": temp_count, "passed": temp_count == 0},
    ]
    return {"input": stage["input"], "checks": checks, "observation": observation,
            "elapsed_ms": elapsed_ms, "engine_result": result,
            "messages": deepcopy(capture.messages), "exception": exception,
            "passed": exception is None and all(c["passed"] for c in checks),
            "saved_documents": deepcopy(store.documents)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    if args.output.exists():
        parser.error("output directory already exists; choose a new directory to preserve evidence")
    args.output.mkdir(parents=True)
    cases = scenarios()
    rules = Path(engine.RULES_PATH).read_text(encoding="utf-8")
    if set(engine._parse_rules(rules)) != set(engine.RULE_ORDER):
        raise RuntimeError("Rule file and engine execution order differ")
    # Initialize schema validator before timing; rule parsing remains timed.
    if engine._get_validator() is None:
        raise RuntimeError("Validator unavailable; refusing to bypass validation")
    capture = Capture()
    root_logger = logging.getLogger()
    root_logger.addHandler(capture)
    source_files = [FUNCTIONS / "ontology_engine.py", FUNCTIONS / "triple_validator.py",
                    FUNCTIONS / "ontology/core.ttl", Path(engine.RULES_PATH),
                    *sorted(Path(__file__).parent.glob("*.py"))]
    metadata = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git("rev-parse", "HEAD"),
        "git_branch": git("branch", "--show-current"),
        "git_status": git("status", "--short", "--untracked-files=no"),
        "python": sys.version, "platform": platform.platform(),
        "machine": platform.machine(), "processor": platform.processor(),
        "packages": {d.metadata["Name"]: d.version for d in distributions()},
        "source_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in source_files},
        "scope": "synthetic production-engine evaluation with local I/O doubles; no cloud or app",
        "clock": "SPARQL NOW() uses wall clock; fixture dates are fixed in June 2026",
        "timing": "run_inference wall time incl. local TTL serialization; excludes imports, validator init, network, FCM, Unity",
        "repeats": args.repeats, "rule_count": len(engine.RULE_ORDER),
    }
    runs = []
    try:
        for case in cases:
            for repetition in range(1, args.repeats + 1):
                store = MemoryStore()
                stages = [run_stage(store, s, rules, capture) for s in case["stages"]]
                passed = all(s["passed"] for s in stages)
                run = {"id": case["id"], "group": case["group"],
                       "description": case["description"], "repetition": repetition,
                       "passed": passed, "elapsed_ms": sum(s["elapsed_ms"] for s in stages),
                       "stages": stages}
                runs.append(run)
                print(f"{case['id']} repeat={repetition} {'PASS' if passed else 'FAIL'} "
                      f"{run['elapsed_ms']:.1f} ms", flush=True)
    finally:
        root_logger.removeHandler(capture)
        (args.output / "runs.json").write_text(
            json.dumps({"metadata": metadata, "runs": runs}, ensure_ascii=False, indent=2,
                       default=lambda v: v.isoformat() if isinstance(v, datetime) else str(v)),
            encoding="utf-8")

    rows = []
    for case in cases:
        selected = [r for r in runs if r["id"] == case["id"]]
        times = [r["elapsed_ms"] for r in selected]
        failures = sorted({f"stage {i+1}: {c['label']} (expected={c['expected']}, actual={c['actual']})"
                           for r in selected for i, s in enumerate(r["stages"])
                           for c in s["checks"] if not c["passed"]})
        rows.append({"id": case["id"], "group": case["group"],
                     "description": case["description"], "stage_count": len(case["stages"]),
                     "passed_runs": sum(r["passed"] for r in selected), "runs": len(selected),
                     "median_ms": round(statistics.median(times), 3),
                     "min_ms": round(min(times), 3), "max_ms": round(max(times), 3),
                     "failures": "; ".join(failures)})
    with (args.output / "summary.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    passed_cases = sum(r["passed_runs"] == args.repeats for r in rows)
    lines = ["# 오프라인 추론 실험 결과", "",
             f"기준 커밋: `{metadata['git_commit']}` / 규칙: {len(engine.RULE_ORDER)}개",
             f"전체 반복에서 통과한 시나리오: **{passed_cases}/{len(cases)}**",
             f"반복: 각 {args.repeats}회. 반복 횟수는 독립적인 사용자/데이터 표본 수가 아니다.", "",
             "실제 운영 추론 함수를 사용하고 Firestore/Storage/FCM 경계만 로컬 대역으로 교체했다.",
             "시간은 시나리오 내 모든 추론 호출의 합계이며 앱 응답시간/서버 성능이 아니다.",
             "규칙 명세에 대한 합성 사례 검증이다. 사용자 상태 정확도/생산성 효과를 뜻하지 않는다.", "",
             "| ID | 시나리오 | 호출 수/반복 | 통과/반복 | 중앙값(ms) |",
             "|---|---|---:|---:|---:|"]
    lines += [f"| {r['id']} | {r['description']} | {r['stage_count']} | {r['passed_runs']}/{r['runs']} | {r['median_ms']} |" for r in rows]
    lines += ["", "## 실패 상세", ""]
    lines += [f"- **{r['id']}**: {r['failures']}" for r in rows if r["failures"]] or ["없음"]
    (args.output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Scenarios passed: {passed_cases}/{len(cases)}; output={args.output}")
    return 0 if passed_cases == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
