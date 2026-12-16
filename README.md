# Mini Redis

[실행 기록 9장 보기](#evidence)

[평가 연습장 HTML 다운로드](https://raw.githubusercontent.com/youngbin0315/codyssey5-1/main/DEFENSE.html) · [GitHub에서 바로 읽기](DEFENSE.md)

HTML은 파일로 저장한 뒤 브라우저에서 열면 17개 질문의 답변을 가리거나 펼치고 코드 근거로 이동할 수 있다.

Python 3.8 이상에서 외부 패키지 없이 실행한다. 프로그램을 종료하면 데이터가 사라진다.

```powershell
python main.py
python -m unittest -v
Get-Content scenarios/spec_example.txt | python main.py
Get-Content scenarios/defense.txt | python main.py
python benchmark.py
```

각 줄은 독립 실행이다. 첫 줄로 시작한 대화는 quit 또는 exit로 종료한다. [평가 연습장](DEFENSE.md)에 시연 순서와 예상 질문을 정리했다.

| 명령 | 결과 예시 또는 규칙 |
|---|---|
| SET user:1 "Alice Kim" | OK, 기존 TTL 초기화 |
| GET user:1 | "Alice Kim" 또는 (nil) |
| DEL user:1 | 삭제 성공 (integer) 1, 없으면 0 |
| EXISTS user:1 | 존재 (integer) 1, 없으면 0 |
| DBSIZE | (integer) 1 |
| KEYS | 1. "user:1" 등 순서 무관, 비면 (empty array) |
| CONFIG SET maxmemory 30 | OK, 0은 무제한 |
| INFO memory | used_memory:15, maxmemory:30, evicted_keys:0을 각각 한 줄에 표시 |
| EXPIRE user:1 3 | (integer) 1, 없으면 0, 0초 이하는 즉시 삭제 |
| TTL user:1 | 남은 초 내림, 만료 설정 없음 -1, 키 없음 -2 |

명령 이름은 대소문자를 구분하지 않는다. 키와 값은 구분한다. shlex.split으로 공백과 따옴표, 역슬래시를 처리한다. 공백이 든 값과 빈 문자열은 큰따옴표로 감싼다. KEYS는 인자 없이 사용한다. 숫자는 부호 있는 64비트 십진 정수로 제한했다. 잘못된 따옴표와 지원하지 않는 하위 명령은 syntax error로 처리한다.

## 데이터 구조

```text
HashMap.buckets[i] → 체인 노드 (key, Entry)
                                     ├─ value, weight
                                     ├─ lru_node ──→ [key]
                                     └─ timer ─────→ Handle(index, (deadline, key))

LRU       head ↔ [최근 키] ↔ ... ↔ [퇴출 후보] ↔ tail
MinHeap   [가장 이른 Handle, ...]    교환할 때마다 index 갱신
```

- 해시맵은 작은 초기 용량 8로 시작한다. UTF-8 바이트마다 131을 곱하고 다음 바이트를 더한다. 홀수라 2의 거듭제곱으로 나눌 때 곱셈만으로 하위 비트가 사라지지 않는다. 32비트로 제한하고 상위 16비트를 하위에 XOR로 섞는다. 체인 길이를 짧게 유지하기 위해 부하율이 0.75를 넘으면 용량을 두 배로 늘린다.
- SET과 GET 성공만 최근 사용으로 취급한다. 메모리 합계는 키와 값의 UTF-8 바이트 수만 반영한다. 단일 항목이 제한보다 크면 기존 데이터를 변경하기 전에 OOM을 반환한다. 제한을 낮추면 즉시 퇴출한다.
- 단조 시계의 나노초를 사용해 시스템 시각 변경 영향을 피한다. 유휴 중에는 대기하고 다음 유효한 데이터 명령 직전에 기한이 지난 항목을 전부 정리한다. 힙 원소의 위치를 저장하므로 이전 만료 예약이 쌓이지 않는다.

## 시간 비용

키와 값 길이를 상수로 보고 해시가 고르게 분포한다고 가정한다. n은 키 수, B는 버킷 수, t는 예약 수다.

| 연산 | 비용 |
|---|---|
| 리스트 삽입, 알려진 노드 삭제와 이동 | 최악 O(1) |
| 해시 조회와 삭제 | 평균 O(1), 한 체인에 몰리면 O(n) |
| 해시 삽입 | 평균 상각 O(1), 확장 한 번 O(B+n) |
| 힙 최소 확인, 삽입과 제거 | 확인 O(1), 삽입과 제거 O(log(t+1)) 수준, 배열 확장은 상각 |
| GET, EXISTS, TTL, DBSIZE, INFO | 만료 정리 제외 평균 O(1) |
| SET, DEL, EXPIRE | 기본 평균 상각 O(1), 예약 변경 건당 힙 비용 추가 |
| CONFIG, SET으로 인한 퇴출 | 퇴출 건마다 해시 삭제와 리스트 분리, 예약이 있으면 힙 제거 추가 |
| KEYS | O(B+n) 및 출력 길이에 비례하는 비용 |

모든 데이터 명령에 만료된 항목 수만큼 삭제 비용이 추가된다. 실제로는 해시 계산에 키 바이트 수, GET 출력에는 값 길이만큼의 시간도 든다.

## 10만 건 측정

Windows Python 3.13.2에서 user:0부터 user:99999까지 값 x로 한 번 측정했다. 파싱과 결과 문자열 생성을 포함하며 화면 출력은 제외했다.

| SET 10만 회 | GET 10만 회 | KEYS 1회 | 버킷 | 빈 버킷 | 원소 하나 | 최장 체인 |
|---:|---:|---:|---:|---:|---:|---:|
| 2.5311초 | 1.1538초 | 0.1133초 | 262144 | 177986 | 69884 | 5 |

입력 분포와 실행 환경에 따라 달라진다. TTL과 퇴출 부하는 이 측정에 포함되지 않는다. 구현 범위는 필수 CLI 10개이며 선택 보너스는 제외했다.

위 표는 최초 버전의 기록이다. 체인 노드 재사용 적용 후 단일 재측정에서는 SET 2.1227초, GET 1.6674초, KEYS 0.1922초였다. KEYS 결과는 줄바꿈 LF, 마지막 개행 제외 UTF-8 1,977,784바이트다. 화면 출력은 별도 비용이며 단일 측정으로 개선 여부를 판정하지 않는다.

충돌한 새 키에는 새 노드를 배정하고, 확장할 때는 기존 체인 노드를 새 버킷으로 옮긴다. [평가 연습장](DEFENSE.md)의 8번과 16번에서 재사용 경로, 샤딩과 병렬 처리, 출력 I/O의 한계를 설명한다.

<a id="evidence"></a>

## 실행 기록 9장

실제 CLI 입력과 출력, 테스트 및 벤치마크 로그를 브라우저에서 읽기 쉽게 표시해 캡처했다. 04와 05는 같은 세션이며 나머지는 각각 새로 실행했다. 아래 제목을 열면 캡처와 텍스트 기록을 볼 수 있다.

<details>
<summary>01 · 문자열 명령 6개</summary>

두 키를 넣고 user:1을 삭제하면 조회 결과는 (nil), 남은 키 수는 1이다.

![문자열 명령 6개](docs/screenshots/01_basic_commands.png)

[입출력 기록 열기](docs/screenshots/01_basic_commands.txt)

</details>

<details>
<summary>02 · LRU 자동 퇴출</summary>

GET a로 최근 사용 순서가 바뀌어 b가 퇴출된다.

![LRU 자동 퇴출](docs/screenshots/02_lru_eviction.png)

[입출력 기록 열기](docs/screenshots/02_lru_eviction.txt)

</details>

<details>
<summary>03 · 메모리 사용량</summary>

20바이트에 13바이트를 더한 뒤 11바이트를 퇴출해 22바이트가 남는다.

![메모리 사용량](docs/screenshots/03_memory_info.png)

[입출력 기록 열기](docs/screenshots/03_memory_info.txt)

</details>

<details>
<summary>04 · TTL 설정 전후</summary>

기한이 없으면 -1이다. 10초를 설정하면 남은 초를 내림해 9가 표시된다.

![TTL 설정 전후](docs/screenshots/04_ttl_setting.png)

[입출력 기록 열기](docs/screenshots/04_ttl_setting.txt)

</details>

<details>
<summary>05 · TTL 만료 후</summary>

04와 같은 세션에서 10.50초 기다렸다. TTL은 -2이고 사용량과 퇴출 수는 모두 0이다.

![TTL 만료 후](docs/screenshots/05_ttl_expired.png)

[입출력 기록 열기](docs/screenshots/05_ttl_expired.txt)

</details>

<details>
<summary>06 · 잘못된 입력</summary>

명령 이름, 인자 개수, 정수 형식과 음수 제한을 검사한다.

![잘못된 입력](docs/screenshots/06_error_handling.png)

[입출력 기록 열기](docs/screenshots/06_error_handling.txt)

</details>

<details>
<summary>07 · OOM과 기존 값 보존</summary>

2바이트 한도를 넘는 덮어쓰기와 신규 저장 모두 실패하고 기존 값과 퇴출 수는 유지된다.

![OOM과 기존 값 보존](docs/screenshots/07_oom.png)

[입출력 기록 열기](docs/screenshots/07_oom.txt)

</details>

<details>
<summary>08 · 단위 테스트</summary>

충돌 노드 재사용과 만료 예약 유지 검사를 포함해 11개가 통과했다.

![단위 테스트](docs/screenshots/08_unit_tests.png)

[입출력 기록 열기](docs/screenshots/08_unit_tests.txt)

</details>

<details>
<summary>09 · 10만 키 벤치마크</summary>

별도 실행에서 KEYS 결과 생성은 315.6ms였다. 출력 크기는 1,977,784바이트이며 화면에 쓰는 시간은 제외했다. 실행마다 시간은 달라진다.

![10만 키 벤치마크](docs/screenshots/09_benchmark.png)

[입출력 기록 열기](docs/screenshots/09_benchmark.txt)

</details>
