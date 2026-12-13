"""Synthetic fixtures and explicit expected observations for a pilot study.

Threshold cases test specified rule behavior, not clinical or user-state truth.
Each case starts with an empty user graph, as production does for a new user.
"""
from copy import deepcopy

NS = "http://7team.dev/ontology#"
UID = "paper_eval"
USER = NS + "user_" + UID
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"


def triple(subject, predicate, value, datatype=None):
    row = {"subject": subject,
           "predicate": NS + predicate if ":" not in predicate else predicate,
           "object": value}
    if datatype:
        row["datatype"] = "http://www.w3.org/2001/XMLSchema#" + datatype
    return row


def user():
    return [triple(USER, RDF_TYPE, NS + "User"),
            triple(USER, "uid", UID, "string")]


def location(index, place_type="cafe", companion="friend", place_name=None):
    node = NS + f"location_{index}"
    name = place_name or f"테스트장소{index}"
    rows = [triple(USER, "hasLocation", node),
            triple(node, RDF_TYPE, NS + "Location"),
            triple(node, "placeName", name, "string"),
            # Suppress unrelated missing_purpose questions unless requested.
            triple(node, "purpose", "휴식", "string")]
    if place_type is not None:
        rows.append(triple(node, "placeType", place_type, "string"))
    if companion is not None:
        rows.append(triple(node, "companion", companion, "string"))
    return rows


def visits(n, **kwargs):
    return user() + [row for i in range(n) for row in location(i, **kwargs)]


def steps(counts, days=None):
    rows = user()
    for i, count in enumerate(counts):
        node = NS + f"steps_{i}"
        day = days[i] if days else i + 1
        rows += [triple(USER, "hasStepCount", node),
                 triple(node, RDF_TYPE, NS + "StepCount"),
                 triple(node, "count", count, "integer"),
                 triple(node, "date", f"2026-06-{day:02d}", "date")]
    return rows


def check(path, expected, label):
    return {"path": path, "expected": expected, "label": label}


def stage(rows, *checks):
    return {"input": deepcopy(rows), "checks": list(checks)}


def obj(name, count=1, zone=None):
    checks = [check(["graph", "objects", name], count, f"graph object {name}"),
              check(["documents", "objects", name], count, f"saved object {name}")]
    if zone:
        checks += [check(["documents", "zones", name], [zone], "placement zone")]
    return checks


def quest(title, status):
    # Empty list means absent; [False] means exactly one pending quest.
    return [check([layer, "quests", title], status, f"{layer} quest {title}")
            for layer in ("graph", "documents")]


def persona(prop, value):
    return [check([layer, "persona", prop], value, f"{layer} persona {prop}")
            for layer in ("graph", "documents")]


QUESTION = "오늘 테스트장소0 누구랑 갔어?"
WALK = "30분 산책하기"


def scenarios():
    cases = []

    def add(case_id, group, description, *stages):
        cases.append({"id": case_id, "group": group,
                      "description": description, "stages": list(stages)})

    add("P01", "place", "카페 방문 3건: coffee_cup/desk",
        stage(visits(3), *obj("coffee_cup", zone="desk")))
    add("P02", "place", "카페 방문 2건: 임계값 미달",
        stage(visits(2), *obj("coffee_cup", 0)))
    add("P03", "place", "음식점 방문 3건: dish_plate/desk",
        stage(visits(3, place_type="restaurant"), *obj("dish_plate", zone="desk")))
    add("P04", "place", "placeType 누락: 장소 습관 오브젝트 없음",
        stage(visits(3, place_type=None), *obj("coffee_cup", 0), *obj("generic_marker", 0)))
    add("P05", "place", "동일 카페 입력 재전송: 객체 1개 유지",
        stage(visits(3), *obj("coffee_cup")), stage(visits(3), *obj("coffee_cup")))

    add("S01", "steps", "3일 연속 2999보: 산책 퀘스트/운동화",
        stage(steps([2999]*3), *quest(WALK, [False]), *obj("running_shoes")))
    add("S02", "steps", "2일 연속 저보행: 산책 퀘스트 없음",
        stage(steps([2999]*2), *quest(WALK, []), *obj("running_shoes", 0)))
    add("S03", "steps", "3000보 경계: 저보행 아님",
        stage(steps([3000]*3), *quest(WALK, []), *obj("running_shoes", 0)))
    add("S04", "steps", "1/3/5일 저보행: 연속 3일 아님",
        stage(steps([2999]*3, [1, 3, 5]), *quest(WALK, []), *obj("running_shoes", 0)))
    add("S05", "steps", "동일 날짜 노드 재전송: 연속일 과대 계산 없음",
        stage(steps([2999]*2), *quest(WALK, [])),
        stage(steps([2999]*2), *quest(WALK, []), *obj("running_shoes", 0)))

    missing = visits(1, companion=None)
    add("M01", "missing", "동행자 누락: 보완 질문 1개",
        stage(missing, *quest(QUESTION, [False])))
    add("M02", "missing", "동행자 존재: 보완 질문 없음",
        stage(visits(1), *quest(QUESTION, [])))
    add("M03", "missing", "방문 정보 없음: 방문 질문 없음",
        stage(user(), *quest(QUESTION, [])))
    add("M04", "missing", "동일 미완료 방문 재전송: 질문 1개 유지",
        stage(missing, *quest(QUESTION, [False])),
        stage(missing, *quest(QUESTION, [False])))
    add("M05", "missing", "이름이 같은 별도 방문: 각각 답할 질문 보존",
        stage(user() + location(0, companion=None, place_name="같은카페")
              + location(1, companion=None, place_name="같은카페"),
              *quest("오늘 같은카페 누구랑 갔어?", [False, False])))

    answer = [triple(NS + "location_0", "companion", "friend", "string")]
    add("A01", "answer", "정확한 방문에 응답: 그래프와 저장 퀘스트 완료",
        stage(missing, *quest(QUESTION, [False])), stage(answer, *quest(QUESTION, [True])))
    add("A02", "answer", "다른 방문 응답: 원래 질문은 미완료",
        stage(missing, *quest(QUESTION, [False])),
        stage(location(1), *quest(QUESTION, [False])))
    add("A03", "answer", "정답 응답 재전송: 완료 질문 1개 유지",
        stage(missing, *quest(QUESTION, [False])), stage(answer, *quest(QUESTION, [True])),
        stage(answer, *quest(QUESTION, [True])))
    add("A04", "answer", "방문 목적만 추가: 동행자 질문 미완료 유지",
        stage(missing, *quest(QUESTION, [False])),
        stage([triple(NS + "location_0", "purpose", "공부", "string")],
              *quest(QUESTION, [False])))
    two_missing = user() + location(0, companion=None) + location(1, companion=None)
    question_two = "오늘 테스트장소1 누구랑 갔어?"
    add("A05", "answer", "서로 다른 방문 질문 2건 중 1건 응답: 해당 질문만 완료",
        stage(two_missing, *quest(QUESTION, [False]), *quest(question_two, [False])),
        stage(answer, *quest(QUESTION, [True]), *quest(question_two, [False])))

    add("R01", "persona", "동행자 방문 3건: social",
        stage(visits(3), *persona("socialPreference", ["social"])))
    # P4 requires >=70% companion-missing visits AND <3 companion-present
    # visits. Fewer than 3 social visits alone does not imply solitary.
    add("R02", "persona", "동행자 정보 없는 방문 2/2건: solitary",
        stage(visits(2, companion=None), *persona("socialPreference", ["solitary"])))
    add("R03", "persona", "4일 7000보: active/트로피",
        stage(steps([7000]*4), *persona("energyType", ["active"]), *obj("sports_trophy")))
    add("R04", "persona", "4일 6999보: active 임계값 미달",
        stage(steps([6999]*4), *persona("energyType", []), *obj("sports_trophy", 0)))
    add("R05", "persona", "동행자 누락 2건→보완 및 새 방문: solitary→social 갱신",
        stage(visits(2, companion=None), *persona("socialPreference", ["solitary"])),
        stage([triple(NS + "location_0", "companion", "friend", "string"),
               triple(NS + "location_1", "companion", "friend", "string")]
              + location(2), *persona("socialPreference", ["social"])))
    return cases
