"""Regression checks for target-aware deduplication and saved quest state."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
from rdflib import Graph, Literal, RDF

import ontology_engine as engine
from evaluation.offline_store import MemoryStore
from triple_validator import deduplicate_quests

P = engine.PROD
USER = P.user_regression
UID = "regression"


def add_quest(g, name, target=None, value=None, done=False, title="같은 질문"):
    node = P[name]
    for predicate, obj in [(RDF.type, P.Quest), (P.title, Literal(title)),
                           (P.questType, Literal("데이터 보완형")),
                           (P.isCompleted, Literal(done))]:
        g.add((node, predicate, obj))
    g.add((USER, P.receivesQuest, node))
    if target is not None:
        g.add((node, P.targetEntity, target))
    if value is not None:
        g.add((node, P.targetValue, Literal(value)))
    if done:
        g.add((node, P.completedAt, Literal("2026-10-17T00:00:00Z")))
    return node


@pytest.fixture
def boundary(monkeypatch):
    import fcm_sender
    completed = Mock(return_value=0)
    monkeypatch.setattr(fcm_sender, "send_quest_completed_notification", completed)
    monkeypatch.setattr(fcm_sender, "send_room_updated_to_followers", Mock(return_value=0))
    monkeypatch.setattr(engine.firestore, "transactional", lambda fn: fn)
    return MemoryStore(), completed


@pytest.mark.parametrize("targets", [(P.visit_a, P.visit_b), (None, None)])
def test_dedup_preserves_distinct_answer_targets(targets):
    g = Graph()
    add_quest(g, "q1", targets[0], value="a" if targets[0] is None else None)
    add_quest(g, "q2", targets[1], value="b" if targets[1] is None else None)
    add_quest(g, "q3", targets[0], value="a" if targets[0] is None else None)
    assert deduplicate_quests(g) == 1
    assert len(list(g.objects(USER, P.receivesQuest))) == 2


def test_completed_duplicate_survives_pending_replay():
    g = Graph()
    add_quest(g, "a_pending", P.visit)
    completed = add_quest(g, "z_completed", P.visit, done=True)
    assert deduplicate_quests(g) == 1
    assert list(g.objects(USER, P.receivesQuest)) == [completed]


def test_new_sleep_target_is_not_suppressed_by_existing_question():
    g = Graph()
    g.bind("prod", P)
    g.add((USER, RDF.type, P.User))
    rule = engine._parse_rules(Path(engine.RULES_PATH).read_text(encoding="utf-8"))["missing_sleep_cause"]
    for sleep in (P.sleep_a, P.sleep_b):
        g.add((USER, P.hasSleepData, sleep))
        g.add((sleep, P.quality, Literal(50)))
        for triple in g.query(rule):
            g.add(triple)
        deduplicate_quests(g)
    for triple in g.query(rule):  # Replay must not create additional questions.
        g.add(triple)
    deduplicate_quests(g)
    quests = list(g.objects(USER, P.receivesQuest))
    assert len(quests) == 2
    assert {g.value(q, P.targetEntity) for q in quests} == {P.sleep_a, P.sleep_b}


def test_partial_completion_preserves_indices_claims_and_other_rows(boundary):
    db, notify = boundary
    g = Graph()
    first = add_quest(g, "q1", P.visit_a)
    add_quest(g, "q2", P.visit_b)
    engine._save_results_to_firestore(db, UID, g, [])
    rows = db.documents[f"quests/{UID}"]["quests"]
    rows[0]["claimed"] = True
    rows[0]["clientExtension"] = "keep"
    rows.append({"title": "수동 등록", "questType": "삶 개선형",
                 "isCompleted": True, "claimed": True})
    old = deepcopy(rows)
    g.set((first, P.isCompleted, Literal(True)))
    g.add((first, P.completedAt, Literal("2026-10-17T00:00:00Z")))
    assert engine._save_results_to_firestore(db, UID, g, []) == []
    saved = db.documents[f"quests/{UID}"]["quests"]
    assert [q.get("targetEntityUri") for q in saved] == [q.get("targetEntityUri") for q in old]
    assert saved[0]["isCompleted"] is True
    assert saved[0]["claimed"] is True
    assert saved[0]["clientExtension"] == "keep"
    assert saved[0]["completedAt"] == "2026-10-17T00:00:00Z"
    assert saved[1:] == old[1:]
    notify.assert_called_once()
    engine._save_results_to_firestore(db, UID, g, [])
    assert db.documents[f"quests/{UID}"]["quests"] == saved
    notify.assert_called_once()  # Replays do not send completion again.


def test_new_quest_appends_without_reopening_manual_completion(boundary):
    db, _ = boundary
    g = Graph()
    add_quest(g, "q1", P.visit_b)
    engine._save_results_to_firestore(db, UID, g, [])
    existing = db.documents[f"quests/{UID}"]["quests"][0]
    existing.update(isCompleted=True, claimed=True, completedAt="manual-time")
    old = deepcopy(existing)
    add_quest(g, "q2", P.visit_a)  # Sorts before visit_b in graph payload.
    assert engine._save_results_to_firestore(db, UID, g, []) == ["같은 질문"]
    saved = db.documents[f"quests/{UID}"]["quests"]
    assert len(saved) == 2
    assert saved[0] == old
    assert saved[1]["targetEntityUri"] == str(P.visit_a)


def test_empty_quest_title_does_not_skip_other_outputs(boundary):
    db, _ = boundary
    g = Graph()
    node = add_quest(g, "empty", title=" ")
    g.add((USER, P.hasPersona, P.persona))
    g.add((P.persona, P.socialPreference, Literal("social")))
    assert engine._save_results_to_firestore(db, UID, g, [(node, P.questType, Literal("x"))]) == []
    assert f"quests/{UID}" not in db.documents
    assert db.documents[f"users/{UID}"]["persona"]["socialPreference"] == "social"


def test_transaction_callback_rereads_client_state_on_retry(monkeypatch):
    db = MemoryStore()
    payload = [{"title": "q", "questType": "type", "targetEntityUri": "visit",
                "isCompleted": False, "createdAt": "", "completedAt": ""}]
    db.documents[f"quests/{UID}"] = {"quests": deepcopy(payload)}

    def retry_decorator(fn):
        def run(transaction):
            # Discard the first write as if the server reported a conflict.
            fn(Mock())
            row = db.documents[f"quests/{UID}"]["quests"][0]
            row.update(isCompleted=True, claimed=True, completedAt="client-time")
            return fn(transaction)
        return run

    monkeypatch.setattr(engine.firestore, "transactional", retry_decorator)
    incoming = deepcopy(payload)
    incoming[0].update(isCompleted=True, completedAt="engine-time")
    assert engine._persist_quests(db, UID, incoming) == ([], [])
    row = db.documents[f"quests/{UID}"]["quests"][0]
    assert row["claimed"] is True
    assert row["completedAt"] == "client-time"
