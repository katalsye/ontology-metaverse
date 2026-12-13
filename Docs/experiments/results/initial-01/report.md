# 오프라인 추론 실험 결과

기준 커밋: `b3edb5b255639d90cf146c2d2e60b65443a5d825` / 규칙: 44개
전체 반복에서 통과한 시나리오: **19/25**
반복: 각 1회. 반복 횟수는 독립적인 사용자/데이터 표본 수가 아니다.

실제 운영 추론 함수를 사용하고 Firestore/Storage/FCM 경계만 로컬 대역으로 교체했다.
시간은 시나리오 내 모든 추론 호출의 합계이며 앱 응답시간/서버 성능이 아니다.
규칙 명세에 대한 합성 사례 검증이다. 사용자 상태 정확도/생산성 효과를 뜻하지 않는다.

| ID | 시나리오 | 호출 수/반복 | 통과/반복 | 중앙값(ms) |
|---|---|---:|---:|---:|
| P01 | 카페 방문 3건: coffee_cup/desk | 1 | 1/1 | 2544.383 |
| P02 | 카페 방문 2건: 임계값 미달 | 1 | 1/1 | 2146.219 |
| P03 | 음식점 방문 3건: dish_plate/desk | 1 | 1/1 | 2289.009 |
| P04 | placeType 누락: 장소 습관 오브젝트 없음 | 1 | 1/1 | 3323.172 |
| P05 | 동일 카페 입력 재전송: 객체 1개 유지 | 2 | 1/1 | 7001.138 |
| S01 | 3일 연속 2999보: 산책 퀘스트/운동화 | 1 | 1/1 | 2365.31 |
| S02 | 2일 연속 저보행: 산책 퀘스트 없음 | 1 | 1/1 | 2372.135 |
| S03 | 3000보 경계: 저보행 아님 | 1 | 1/1 | 2369.691 |
| S04 | 1/3/5일 저보행: 연속 3일 아님 | 1 | 1/1 | 2390.266 |
| S05 | 동일 날짜 노드 재전송: 연속일 과대 계산 없음 | 2 | 1/1 | 4859.855 |
| M01 | 동행자 누락: 보완 질문 1개 | 1 | 1/1 | 2654.399 |
| M02 | 동행자 존재: 보완 질문 없음 | 1 | 1/1 | 2402.335 |
| M03 | 방문 정보 없음: 방문 질문 없음 | 1 | 1/1 | 2354.296 |
| M04 | 동일 미완료 방문 재전송: 질문 1개 유지 | 2 | 1/1 | 4713.081 |
| M05 | 이름이 같은 별도 방문: 각각 답할 질문 보존 | 1 | 0/1 | 2394.278 |
| A01 | 정확한 방문에 응답: 그래프와 저장 퀘스트 완료 | 2 | 0/1 | 4667.639 |
| A02 | 다른 방문 응답: 원래 질문은 미완료 | 2 | 1/1 | 4687.264 |
| A03 | 정답 응답 재전송: 완료 질문 1개 유지 | 3 | 0/1 | 7296.973 |
| A04 | 방문 목적만 추가: 동행자 질문 미완료 유지 | 2 | 1/1 | 4814.664 |
| A05 | 서로 다른 방문 질문 2건 중 1건 응답: 해당 질문만 완료 | 2 | 0/1 | 4707.013 |
| R01 | 동행자 방문 3건: social | 1 | 1/1 | 2306.29 |
| R02 | 동행자 방문 2건: solitary | 1 | 0/1 | 2384.79 |
| R03 | 4일 7000보: active/트로피 | 1 | 1/1 | 2372.513 |
| R04 | 4일 6999보: active 임계값 미달 | 1 | 1/1 | 2380.523 |
| R05 | 2건→3건 동행자 방문: solitary→social 갱신 | 2 | 0/1 | 4801.39 |

## 실패 상세

- **M05**: stage 1: documents quest 오늘 같은카페 누구랑 갔어? (expected=[False, False], actual=[False]); stage 1: graph quest 오늘 같은카페 누구랑 갔어? (expected=[False, False], actual=[False])
- **A01**: stage 2: documents quest 오늘 테스트장소0 누구랑 갔어? (expected=[True], actual=[False])
- **A03**: stage 2: documents quest 오늘 테스트장소0 누구랑 갔어? (expected=[True], actual=[False]); stage 3: documents quest 오늘 테스트장소0 누구랑 갔어? (expected=[True], actual=[False])
- **A05**: stage 2: documents quest 오늘 테스트장소0 누구랑 갔어? (expected=[True], actual=[False])
- **R02**: stage 1: documents persona socialPreference (expected=['solitary'], actual=[]); stage 1: graph persona socialPreference (expected=['solitary'], actual=[])
- **R05**: stage 1: documents persona socialPreference (expected=['solitary'], actual=[]); stage 1: graph persona socialPreference (expected=['solitary'], actual=[])
