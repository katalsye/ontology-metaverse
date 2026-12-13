# 앱 연결 검증 상태

2026-10-19(KST) 기준. 서버 수정 후 반복 실험은 이미 완료했으므로 동일 실험을
사용자가 다시 실행할 필요는 없다. 실생활 기록을 며칠 모으는 단계도 아니다.

## 현재 검증 결과

| 항목 | 확인 결과 |
|---|---|
| 운영 Python 추론 경로 | 25개 사례 × 3회, 75/75 통과 |
| C# 모델 계약 | 105단계, 퀘스트 항목 144건·오브젝트 항목 96건, 기대값 검사 123개 통과 |
| 실제 Firebase–앱 질문 응답 | 합성 트리플 18개 입력, 대상별 답변, 동일 답변 재전송 등 4단계 통과(APK3) |
| Unity EditMode | 기존 41개와 방 표시·표면 배치 8개, 49/49 통과·종료 코드 0. 실제 책상 디자인 3종 포함. `results/room-visual-01/unity-tests-09.xml` |
| 최신 검증 APK | APK7 빌드 오류 0개, 240,117,667바이트. 서명·SQLite 포함 확인 및 휴대폰 업데이트 완료. `results/room-visual-01/android-build-07.json` |
| 실제 Android 화면 | Galaxy S22(SM-S901N)에서 컵의 책상 배치·벽 액자 표시, 완료 질문 2개 유지, 방 재진입 후 복원 확인. `results/room-visual-01/device-runtime-check-apk7.json` |
| 권한 수정 | 본인용 문서 3종 규칙의 로컬 검사 53/53, 배포 소스 일치 확인. APK7의 관찰 기간 로그에 기존 권한 오류 없음 |

APK4~6의 실제 화면에서 발견한 컵의 배치 문제를 수정한 뒤 APK7의 일반 화면과
책상 확대 화면을 직접 확인했다. 사용자 지정 위치가 없는 소품은 재진입 시
충돌 회피를 위해 위치가 달라질 수 있다. 소품 복원을 정확한 좌표 영속성으로 해석하지 않는다.
현재 사용자에게 필요한 추가 조작은 없다. 이전 설치 승인·Git 잠금 문제는 해결됐다.
세부 증거와 수정 이력은 `results/room-visual-01/report.md`에 있다.

Unity 6000.3.10f1에서 최초 실행은 라이선스 부재로 종료했으나, 이후 사용자의
Unity Hub 로그인으로 해결되었다. 당시 기존 41개 검사의 최종 결과는 `results/unity-checks-03/tests.xml`이다.
Quest 모델 10개, UI 표시 규칙 19개, 답변 트리플/SQLite 저장 12개가 모두 통과했다.
UI 규칙 테스트는 실제 화면 렌더링·Android 기기 검증을 의미하지 않는다.

`unity-checks-02`도 테스트 41개는 통과했지만 Editor 종료 시 SQLite 네이티브 정리에서
충돌했다. `QuestAnswerSubmitterTests`의 OneTimeTearDown에서 연결을 명시적으로
닫도록 보완한 후 `unity-checks-03`에서 41개 통과 및 정상 종료(코드 0)를 확인했다.
실행 중 Unity가 자동 변경한 무관한 메타데이터는 원래 상태로 복원했다.

## 추가한 C# 형식 검증

`Functions/evaluation/check_client_contract.ps1`은 Unity에 포함된 Mono/C# 컴파일러로
실제 `Quest.cs`, `RoomObject.cs`를 컴파일한다. Firebase SDK의 관리형 어셈블리는
모델의 특성 선언을 해석하기 위해 참조하지만 Firebase 연결·초기화는 하지 않는다.

`fixed-02/runs.json`의 저장 문서를 모델로 읽고, 필드 왕복 변환과 퀘스트 완료 상태,
오브젝트 수·배치 영역의 사전 기대값을 검사한다. 단계별 누적 문서를 읽으므로
144건/96건은 독립 사용자나 고유 오브젝트 수가 아니다.
페르소나, UI 렌더링, SDK 네트워크, SQLite, 실제 기기는 이 검사에 포함하지 않는다.

```powershell
& Functions/evaluation/check_client_contract.ps1 -Output Docs/experiments/results/client-contract-next.json
```

결과는 `results/client-contract-02.json`이다. 첫 준비 실행 `client-contract-01.json`은
JSON 로더가 날짜 문자열을 DateTime으로 자동 변환한 평가 도구 오류다.
날짜를 문자열 그대로 읽도록 고쳐 재실행했다. 제품 결함으로 집계하지 않는다.

## Firebase 복구 후 앱에서 할 실험

`device-fixture-01/seed.json`에 사용자 UID가 `TEST_UID`인 입력 템플릿을 준비했다.
현재 파일은 실제 계정에 올리지 않았다. 테스트 계정 UID와 새로운 run-id가 정해지면
아래 명령으로 그 계정용 파일을 생성한다. 이 명령 자체는 업로드하지 않는다.

```powershell
.venv/Scripts/python.exe Functions/evaluation/prepare_device_fixture.py --output Docs/experiments/device-fixture-next --uid TEST_ACCOUNT_UID --run-id paper-device-02
```

초기 입력은 카페 방문 3건이며, 그중 같은 이름의 서로 다른 방문 2건에 동행자 정보가 없다.
`seed.json`의 `triples`만 테스트 계정의 입력으로 사용한다. `answer_reference_only`는
검사에 사용할 예상 답변 트리플을 적은 참고 자료다. 실제 앱 검증에서는 답변을
앱 화면에서 입력해야 한다. 퀘스트·방 문서를 직접 만들어 넣어 생성 성공으로 기록하지 않는다.

| 순서 | 조작 | 통과 조건 | 증거 |
|---|---|---|---|
| 1 | 초기 트리플 입력 후 추론 | coffee_cup 1개, placementZone=desk; 같은 제목 질문 2개 | 입력·서버 결과·방/질문 화면 |
| 2 | 첫 질문에 “친구랑” 답변 | 해당 targetEntityUri만 완료, 다른 질문 미완료 | 답변 트리플·완료 문서·화면 |
| 3 | 동일 답변 트리플 재전송 | 질문 2개 유지, 완료 상태 유지 | 서버 결과 비교 |
| 4 | 남은 질문에 “가족이랑” 답변 | 질문 2개 모두 완료 | 답변 트리플·문서·화면 |

질문 제목이 같으므로 대상 확인은 배열 위치와 `targetEntityUri`를 함께 기록한다.
이 실험은 합성 트리플부터 화면까지의 연결 검증이다. 센서 수집이나 Gemma 추출
정확도까지 검증했다고 표현하면 안 된다.

`triggers.py`에는 30초 이내 후속 이벤트를 건너뛰는 debounce가 있으므로,
실기기에서 단순히 잠시 기다렸다는 이유만으로 추론 성공을 판단하지 않는다.
입력 배치 전체 수신, 추론 실행 로그, temp_triples 처리 및 결과 문서 변경을 확인한다.
자동 트리거가 미배포 상태라면 수동 추론 실행 여부를 실험 기록에 표시한다.

## Android 검증용 앱 준비

2026-10-18 빌드가 성공했고 Unity 종료 코드도 0이다. APK는
`Unity/Builds/paper-evaluation-01/MindRoom-paper.apk`에 있다.
`apksigner verify --print-certs`로 서명을 검증했으며 사용자 확인 SHA-1과 일치한다.
10/19 처음에는 ADB가 `unauthorized`를 반환했으나 사용자의 USB 디버깅 재승인 후
해결되었다. `adb install -r` 결과는 `Success`, Activity 실행 결과는 `Status: ok`이다.
해당 앱 프로세스 로그에서 `[Boot] → MainScene (entry: login)`,
`[ScreenManager] SetScreenActive(login, True)`, FirebaseBootstrap 초기화 완료 및
AuthService 초기화 완료를 확인했다. 이는 로그인 화면 활성화까지의 확인이며,
실제 Google 로그인, Firestore 연결 및 서버 추론 성공을 의미하지 않는다.
사용자에게 테스트 계정 로그인과 마이룸 진입 확인을 요청했다.

사용자 로그인 시도 후 Google Sign-In 플러그인이 `DeveloperError (6)`을 반환했다.
이는 해당 Unity 플러그인의 enum 값이며 Android 원시 상태 코드 6을 뜻하지 않는다.
Firebase credential 교환 이전 Google 인증 단계에서 실패했다.
콘솔의 `ontology-metaverse` → Android `com.ontology.metaverse`를 직접 확인한 결과,
기존 SHA-1 두 개(d6:d3:…:a7:36, c3:eb:…:0c:d6)만 있고 현재 APK의
`52:85:21:06:CC:32:B7:89:BE:3F:75:7B:D7:7A:A4:23:71:6E:08:60`은 없었다.
앞선 사용자 확인과 달리 실제 콘솔에서는 미등록 상태였으므로 기록을 정정한다.
로컬 AuthConfig의 웹 클라이언트 ID는 google-services.json의 client_type=3과 일치한다.
2026-10-19 사용자 승인 후 현재 APK의 SHA-1을 저장했고, 콘솔 등록 목록에 추가된 것을
확인했다. 기존 지문은 유지했다. 증거 화면은
`results/android-build-01/firebase-fingerprint-registered.png`이다.
등록 후 실제 재시도에서 Google 로그인 성공을 확인했다. 앱 로그에 사용자 문서 생성 완료,
프로필 업데이트 완료, `SetScreenActive(myroom, True)`가 기록되었다.
따라서 이 단계는 Auth·Firestore 기본 연결 및 마이룸 진입 검증 성공으로 기록한다.
서버 추론과 퀘스트·방 결과 연결 검증은 별도로 남아 있다.

마이룸 진입 후 `BatchScheduler`가 온보딩 권한 선택과 무관하게 자동 수집기 초기화를
시작하여 위치 권한을 요청하는 문제가 확인됐다. 합성 입력 실험을 분리하기 위해
`PAPER_EVALUATION` 빌드에서 자동 수집기 시작을 건너뛰도록 수정했다.
두 번째 APK `Unity/Builds/paper-evaluation-02/MindRoom-paper.apk`는 빌드 오류 0개와
종료 코드 0으로 완성됐고 기존 앱 위에 `adb install -r`로 업데이트했다.
로그인 상태를 유지하며 마이룸으로 바로 진입했고,
`[PaperEvaluation] Automatic sensor collection disabled.` 로그가 기록되었다.
새 프로세스 로그에는 자동 수집 시작 및 위치 권한 요청이 없다.
일반 앱의 권한 동의 처리 문제를 수정한 것으로 해석하지 않는다.

사용자가 권한 거부 후 앱이 닫혔다고 보고한 시점에는 에이전트가 업데이트 준비를 위해
`am force-stop`을 실행했다. 따라서 이 종료를 권한 거부에 따른 충돌로 집계하지 않는다.
업데이트 후 앱 프로세스가 유지되는 것을 확인했다.

남은 오류: `room_shop_items/{uid}` 읽기에 `PERMISSION_DENIED`가 발생한다.
로컬 `firestore.rules`에는 `room_shop_items`와 `room_custom_positions` 경로의 규칙이 없다.
이는 상점에서 배치한 가구 경로이며, 실험의 서버 추론 결과는 `room_objects/{uid}`를 쓴다.
현재 작업에서 보안 규칙을 변경·배포하거나 해당 오류를 해결했다고 기록하지 않는다.
서버 추론의 첫 생성 단계는 실제 클라우드에서 통과했다. 상세 내용은
`deployment-readiness.md`와 `results/device-e2e-01/stage-1.json`을 참고한다.
앱 화면 확인 중 Android SQLite 초기화 오류를 추가 발견했다.
APK 안에 `libe_sqlite3.so`가 없음을 확인했고, 기존 관리형 패키지와 버전이 같은
공식 Android 네이티브 라이브러리 2.1.2를 추가해 세 번째 APK를 완성했다.
빌드 오류 0개·종료 코드 0과 APK 내 `lib/arm64-v8a/libe_sqlite3.so` 포함을 확인했다.
바이너리 출처와 해시는 `results/android-build-03/sqlite-native-package.json`,
빌드 결과는 같은 폴더의 `summary.json`에 기록했다.
2026-10-19 USB 디버깅 승인 초기화 후 기기를 다시 연결했고, 세 번째 APK를
`adb install -r`로 설치했다(`Success`). Activity 실행은 `Status: ok`이며,
기기 로그에서 네이티브 `libe_sqlite3.so` 로드 성공, 네 개 테이블 초기화,
`SELECT 1` 통과 및 마이룸 활성화를 확인했다. 이 시작 로그에는
`TypeInitializationException`이 없다. 검증 결과는
`results/android-build-03/device-runtime-check.json`에 기록했다.
이후 사용자가 실제 앱에서 두 질문에 차례로 “친구랑”, “가족이랑”을 입력했다.
첫 답변 이후에는 해당 대상만 완료됐고, 동일 답변 재전송 후에도 질문·오브젝트 문서와
RDF 내용이 유지됐다. 두 번째 답변 후에는 각 대상의 RDF 답변 일치와 질문 두 개 완료,
실제 앱 완료 탭의 두 항목 표시를 확인했다. 4단계 모두 통과했다.
SQLite를 거친 실제 답변 동기화도 확인했으며 상세 결과와 화면은
`results/device-e2e-01/report.md`에 있다. 상점 가구·방 스킨 경로의 권한 오류와
이후 APK7에서 컵·액자의 실제 3D 표시와 책상 배치, 완료 상태 유지 및 방 재진입을 확인했다. 보상 수령은 실험하지 않았다.

사용자가 테스트 계정 준비와 Firebase Android 앱의 로컬 디버그 SHA-1 등록 여부를
확인했다. Unity Hub 로그인도 완료되었다. 로컬 `google-services.json`의 웹 OAuth
클라이언트 ID로 누락된 `AuthConfig.asset`을 복원했다. 이 파일은 기존대로 Git에서 제외한다.

`Assets/Editor/PaperAndroidBuild.cs`의 `Build`를 실행하면 `PAPER_EVALUATION`을
해당 빌드에만 추가한다. 이 APK는 최초 진입 화면을 로그인으로 지정하고 Gemma의
자동 모델 다운로드를 시작하지 않는다. 정상 빌드의 온보딩과 다운로드 흐름은 유지한다.
앱 표시 이름은 `마인드룸 논문검증`, 패키지는 기존 `com.ontology.metaverse`이다.
이 빌드는 센서·Gemma 정확도 실험용이 아니라 합성 트리플 이후의 UI 연결 확인용이다.
클라우드 추론을 대체하거나 모의 성공 결과를 화면에 주입하지 않는다.

설치 후 사용자가 할 일:

1. `마인드룸 논문검증` 앱에서 `Google로 계속하기`를 누른다.
2. 준비한 테스트 Google 계정을 선택한다. 비밀번호는 기기의 Google 로그인 화면에만 입력한다.
3. 권한 선택 화면은 모두 끈 상태로 다음 단계로 이동한다. 합성 입력 실험에는 센서 권한이 필요 없다.
4. 닉네임을 2~12자로 입력하고 `시작하기`를 누른다. 예: `논문테스트01`.
5. 마이룸 진입 여부를 확인한다. 로그인 성공만으로 서버 추론 성공을 기록하지 않는다.
6. Firebase Authentication의 해당 테스트 계정 UID를 확인해 실험 입력의 사용자로 지정한다.
   초기 합성 입력과 서버 추론 환경이 준비된 뒤 위의 네 단계 검증을 진행한다.

## 사용자의 준비 상태

1. Firebase의 Auth·Firestore 기본 연결과 추론 경로의 Functions·Storage 실행 환경을 구분한다.
   Blaze 해지가 Firebase 전체 중단을 뜻하지는 않는다. 비밀번호·키를 대화에 보낼 필요는 없다.
2. Unity Hub 로그인·라이선스 활성화는 완료되었다. 추가 조치가 필요하지 않다.
3. Android 기기 USB 연결과 USB 디버깅 재승인, 세 번째 APK 설치 및 SQLite 연결 검증은 완료되었다.

논문의 시스템 구조, 오프라인 실험 방법·결과를 작성할 수 있다.
앱 스크린샷과 클라우드 연결 성공 결과는 실제 확인 후에만 추가한다.

## 요금제 확인 (2026-10-17)

공식 안내상 Spark에서도 대부분의 Authentication 방식과 Firestore 무료 할당량은
사용할 수 있다. 다만 Spark로 내리면 신규·기존 Cloud Functions의 새 배포가 불가능하고,
Cloud Storage for Firebase는 기본 버킷을 포함해 Blaze를 요구한다.
마인드룸의 운영 추론 경로는 Functions와 Storage를 사용하므로 기본 로그인·문서 조회
성공만으로 추론까지 동작한다고 판단할 수 없다. 이 작업에서 결제 설정은 변경하지 않았다.

- [Firebase 요금제 및 다운그레이드 안내](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans)
- [Storage 요금제 조건](https://firebase.google.com/docs/storage/faqs-storage-changes-announced-sept-2024)
