# 실기기 추론 실험 배포 준비

2026-10-19 KST. 배포 전 검사와 사용자 승인 후 실제 배포·4단계 연결 실험 결과를 기록한다.

## 확인한 기존 환경

- 프로젝트: `ontology-metaverse`, 콘솔 표시 요금제: Blaze.
- 함수: `on_new_triple_written`, Cloud Run 서비스: `on-new-triple-written`.
- 리전: `asia-northeast3`, Python 3.11, 메모리 256MiB, CPU 167m.
- 인스턴스: 최소 0·최대 10, 제한 시간 60초.
- 입력: `temp_triples/{uid}/items/{itemId}`의 document.written 이벤트.
- `STORAGE_BUCKET`: `ontology-metaverse.firebasestorage.app`.
- 배포 전 콘솔의 최근 배포 시각: 2026-06-10 21:17.

## 로컬 준비

`triggers.py`에 기존 리전·자원 한도를 명시했다. CPU는 SDK의 `gcf_gen1` 설정으로
기존 256MiB 함수의 분할 CPU 할당을 유지한다. 동시 요청 수는 1로 명시한다.
실제 SDK 명세 검사는 `results/deploy-checks-01/manifest-check.json`에 있다.

기존 Storage 버킷은 Git에서 제외하는 `Functions/.env.ontology-metaverse`에 설정했다.
Firebase Functions SDK는 이번 검사에 사용한 `0.6.0`으로 고정했다.

배포 소스 목록에서 `serviceAccountKey.json`이라는 파일명을 확인했다. 내용이나 키의
유효성은 확인하지 않았다. 새 배포의 `firebase.json` 제외 목록에는 서비스 계정 키,
평가 코드, 테스트, 디버그 그래프, Python 캐시 및 로컬 세션 기록을 추가했다.
키 내용이나 유효성은 조사하지 않았으며 키 폐기 작업은 수행하지 않았다.
새 배포 묶음에는 이 파일이 포함되지 않는 것을 확인했다.

## 검증

- 서버 전체 회귀 검사: 121개 통과 (`results/deploy-checks-01/pytest.xml`).
- 자원 한도 명시 후 트리거 검사: 8개 통과 (`trigger-options-check.log`).
- SDK 명세: 리전, 메모리, CPU, 인스턴스 한도, 제한 시간, 입력 경로 검사 통과.
- APK 3: 업데이트 설치, 로그인 유지·마이룸·자동 수집 중지·SQLite 쿼리 및 실제 질문 답변 연결 확인.

새 배포용 Python 환경에서도 121개 검사가 통과했다 (`deploy-env-pytest.xml`).
Firebase 공식 CLI 15.34.0의 실제 함수 탐색·소스 압축 검사도 통과했다.
최종 압축 파일은 약 52KB이며 인증키·환경 파일·평가 코드·테스트·캐시를 제외한다.
결과는 `cli-discovery-check.json`, `package-check.json`에 있다.

## 사용자 승인 후 배포와 첫 서버 실험

사용자가 관리 계정의 Firebase CLI 로그인과 기존 함수 업데이트 및 테스트 계정의
합성 입력 실험을 명시적으로 승인했다. 공식 CLI 인증 후 다음 범위만 배포했다.

```powershell
node build/firebase-cli/node_modules/firebase-tools/lib/bin/firebase.js deploy --only functions:on_new_triple_written --project ontology-metaverse --non-interactive
```

종료 코드 0과 `Successful update operation`, `Deploy complete!`를 확인했다.
Firestore 보안 규칙과 결제 설정은 변경하지 않았다.

앱 로그로 식별한 테스트 계정의 퀘스트·방·임시 트리플·Storage 그래프가 모두 비어 있는
상태를 확인한 뒤 합성 트리플 18개만 원자적 배치로 입력했다.
실제 onWrite 추론으로 질문 두 개(서로 다른 대상, 모두 미완료)와 `desk` 영역의
`coffee_cup` 한 개가 생성됐고, Storage RDF 저장 및 임시 트리플 정리까지 확인했다.
답변 이벤트와 겹치지 않도록 실제 debounce 상태가 안정된 뒤 첫 단계를 통과로 기록했다.
질문·방 문서를 직접 주입하지 않았다.

익명화한 첫 단계 결과는 `results/device-e2e-01/stage-1.json`에 있다.
실제 앱에서 발견한 SQLite 초기화 오류는 Android 네이티브 라이브러리 추가 후
세 번째 APK로 수정했고, 기기에서 초기화와 `SELECT 1`을 통과했다.
이후 사용자가 앱에서 두 질문에 차례로 답변하여 각각의 대상 완료와 실제 완료 탭 표시를
확인했다. 중간에 같은 첫 답변을 재전송해 새 추론 이후에도 문서·RDF 내용이 유지되는지
확인했다. 4단계 모두 통과했으며 전체 증거와 한계는 `results/device-e2e-01/report.md`에 있다.
당시에는 서버 방 결과를 확인했고 실제 3D 표시는 후속 작업으로 남겨 두었다.

## 이후 추가한 방 표시·권한 검증

방 씬의 데이터 표시 연결과 컵의 책상 본체 표면 계산을 수정했다.
Unity 검사 49/49와 APK7 빌드·서명·SQLite 포함 확인을 통과한 뒤 실제 휴대폰에 설치했다.
컵의 책상 배치·벽 액자 표시, 기존 완료 질문 2개 유지, 방 재진입 후 복원을 확인했다.
원본 화면과 기록은 `results/room-visual-01/report.md`에 있다.

앞선 서버 실험 이후 별도 작업으로 `room_skins`, `room_shop_items`,
`room_custom_positions`에 본인 접근 규칙만 추가했다. 로컬 권한 검사 53/53을 통과했고
배포 직전 원격 변경 여부 및 배포 후 소스 일치도 확인했다.
APK7의 관찰 기간 로그에 기존 권한 오류·SQLite 초기화 예외·치명적 예외는 없었다.
질문 응답의 4단계 실험은 APK3이며 APK7에서 전체를 재실행한 것은 아니다.
