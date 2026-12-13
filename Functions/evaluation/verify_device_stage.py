"""Verify downloaded live RDF and documents; never writes to Firebase."""

import argparse
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("stage", type=int, choices=(2, 3, 4))
    parser.add_argument("--public-output", type=Path, required=True)
    args = parser.parse_args()
    read = lambda name: json.loads((args.directory / name).read_text(encoding="utf-8-sig"))
    fixture = read("seed.json")
    state = read(f"stage-{args.stage}.json")
    graph = Graph().parse(args.directory / f"stage-{args.stage}.ttl", format="turtle")
    previous = read(f"stage-{args.stage - 1}.json")
    assert int(state["graph"]["generation"]) > int(previous["graph"]["generation"]), "No new graph write observed"
    assert state["meta"]["lastInferenceAt"] > previous["meta"]["lastInferenceAt"], "No new inference observed"
    if args.stage == 3:
        assert state["quests"] == previous["quests"], "Replay changed question documents"
        assert state["objects"] == previous["objects"], "Replay changed room objects"
        previous_graph = Graph().parse(args.directory / "stage-2.ttl", format="turtle")
        assert isomorphic(graph, previous_graph), "Replay changed RDF graph content"
    ns = Namespace("http://7team.dev/ontology#")
    targets = fixture["targets"]
    quests = state["testQuests"]
    assert len(quests) == len(state["quests"]) == 2, "Question count changed"
    assert {q["targetEntityUri"] for q in quests} == set(targets), "Question targets changed"
    assert state["pending"] == 0, "Temporary inputs remain"
    offline_stage = read("offline-check.json")["results"][args.stage - 1]
    expected_objects, = [doc["objects"] for name, doc in offline_stage["saved_documents"].items()
                         if name.startswith("room_objects/")]
    by_id = lambda objects: sorted(objects, key=lambda item: item["objectId"])
    assert by_id(state["objects"]) == by_id(expected_objects), "Room objects differ from the pre-upload offline record"
    cups = [item for item in state["objects"] if item["objectType"] == "coffee_cup"]
    assert len(cups) == 1, "Coffee cup missing or duplicated"
    cup = cups[0]
    assert (cup["objectType"], cup["placementZone"]) == ("coffee_cup", "desk")

    if args.stage == 2:
        completed = [q["targetEntityUri"] for q in quests if q["isCompleted"]]
        assert len(completed) == 1, "Exactly one question must complete"
        first = completed[0]
    else:
        first = read("first-answer-reference.json")["subject"]
    other, = set(targets) - {first}
    values = {target: list(graph.objects(URIRef(target), ns.companion)) for target in targets}
    assert len(values[first]) == 1 and isinstance(values[first][0], Literal)
    assert str(values[first][0]) == "친구랑", "First answer was lost or changed"
    if args.stage == 4:
        assert len(values[other]) == 1 and isinstance(values[other][0], Literal)
        assert str(values[other][0]) == "가족이랑", "Second answer missing"
        assert all(q["isCompleted"] for q in quests), "Both questions must complete"
    else:
        assert not values[other], "Unanswered target received a companion"
        assert {q["targetEntityUri"] for q in quests if q["isCompleted"]} == {first}
    if args.stage == 2:
        reference = dict(subject=first, predicate=str(ns.companion), object=str(values[first][0]), datatype="xsd:string")
        (args.directory / "first-answer-reference.json").write_text(
            json.dumps(reference, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = dict(stage=args.stage, passed=True, scope="Live server documents and downloaded RDF",
                  questions=quests, objects=state["objects"], pending=state["pending"],
                  graph_triples=len(graph),
                  new_graph_write_observed=True, new_inference_observed=True,
                  objects_match_pre_upload_offline_record=True,
                  replay_documents_and_rdf_unchanged=True if args.stage == 3 else None,
                  companion_values={target: [str(value) for value in value_list] for target, value_list in values.items()})
    args.public_output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(result, ensure_ascii=False, indent=2).replace(fixture["uid"], "TEST_UID")
    args.public_output.write_text(serialized + "\n", encoding="utf-8")
    print(f"Stage {args.stage}: live documents and RDF verified; {sum(q['isCompleted'] for q in quests)}/2 completed.")


if __name__ == "__main__":
    main()
