# B5-1 | Mini Redis

## 1. 프로젝트 소개

**미션: 정보를 엄청 빠르게 찾아주는 작은 저장소 만들기**

Python으로 해시맵, 이중 연결 리스트, 최소 힙을 직접 구현하고 이를 결합하여 CLI 기반의 인메모리 Key-Value 저장소를 구현한다. String 타입 명령어, LRU 기반 메모리 관리 및 TTL 기반 만료 관리를 지원한다.

## 2. 개발 환경

- Python 3.8 이상 (실행 검증: Python 3.13.5, Linux)
- 외부 패키지 설치 불필요
- 표준 라이브러리: `typing`, `time`, `shlex`, `json`

## 3. 프로젝트 구조

```text
B5-1/
├── cli.py                  # REPL, 명령어 파싱, 결과 및 에러 출력
├── mini_redis.py           # 저장소, 메모리 관리, LRU, TTL
├── doubly_linked_list.py   # 이중 연결 리스트
├── hash_map.py             # 체이닝 방식 해시맵
├── min_heap.py             # 배열 기반 최소 힙
├── README.md
└── .gitignore
```

## 4. 실행 방법

프로젝트 디렉터리에서 다음 명령어를 실행한다.

```bash
python3 --version
python3 cli.py
```

`mini-redis>` 프롬프트에서 명령어를 입력한다. 명령어는 대소문자를 구분하지 않으며, 공백이 포함된 값은 큰따옴표로 감싸 입력한다. `exit` 또는 `quit`으로 종료한다. 프로그램을 종료하면 저장된 데이터와 메모리 설정은 유지되지 않는다.

## 5. 지원 명령어

| 구분 | 명령어 | 동작 및 반환값 |
|---|---|---|
| String | `SET key value` | 저장 또는 덮어쓰기, 성공 시 `OK` |
| String | `GET key` | 저장된 문자열 또는 `(nil)` |
| String | `DEL key` | 삭제 성공 시 `(integer) 1`, 없으면 `0` |
| String | `EXISTS key` | 존재하면 `(integer) 1`, 없으면 `0` |
| String | `DBSIZE` | 전체 유효 키 개수 `(integer) N` |
| String | `KEYS` | 전체 유효 키 목록, 비어 있으면 `(empty array)` |
| 메모리 | `CONFIG SET maxmemory bytes` | 최대 메모리 설정, 성공 시 `OK` |
| 메모리 | `INFO memory` | `used_memory`, `maxmemory`, `evicted_keys` 출력 |
| TTL | `EXPIRE key seconds` | 만료 설정 성공 시 `(integer) 1`, 없으면 `0` |
| TTL | `TTL key` | 남은 초, 만료 설정이 없으면 `-1`, 키가 없으면 `-2` |

## 6. 구현 내용

### 6.1. 자료구조

| 자료구조 | 구현 메서드 | 적용 방식 |
|---|---|---|
| 이중 연결 리스트 | `insert_front`, `insert_back`, `remove_front`, `remove_back`, `remove_node`, `move_to_front` | `prev`, `next`, `data` 필드를 가진 노드 사용. 유효한 노드 참조를 기반으로 삽입·삭제·이동 O(1) |
| 해시맵 | `put`, `get`, `remove`, `contains`, `keys`, `size` | 문자별 `ord()`와 곱셈·나머지 연산으로 해시 함수 직접 구현. 충돌 해결에 이중 연결 리스트 재사용. 초기 버킷 8개, 로드 팩터 0.75 초과 시 2배 확장 및 재해싱 |
| 최소 힙 | `push`, `pop`, `peek`, `size`, `_heapify_up`, `_heapify_down` | `(expire_at, key)` 형태의 항목 저장. 배열 기반 최소 힙 직접 구현. 초기 용량 8개, 부족 시 2배 확장 |

### 6.2. 메모리 및 LRU 관리

- `HashMap`은 키와 `RedisEntry`를 저장하고, 각 엔트리는 LRU 노드 참조를 보유한다.
- 성공한 `SET`, `GET`은 해당 노드를 리스트 맨 앞으로 이동한다. `EXISTS` 등 다른 조회 명령은 LRU 순서를 변경하지 않는다.
- 메모리 제한을 초과하면 리스트 맨 뒤의 키부터 제한 이하가 될 때까지 제거한다.
- `used_memory`는 모든 유효 엔트리의 `len(key.encode("utf-8")) + len(value.encode("utf-8"))` 합계이며, 자료구조 오버헤드는 제외한다. 실제 Python 프로세스의 메모리 사용량과는 다르다.
- `maxmemory`의 초기값은 0(무제한)이다. 음수는 허용하지 않으며, 제한 축소 시 즉시 LRU 제거를 수행한다.
- 단일 엔트리가 제한보다 크면 OOM 에러를 반환하고 저장하지 않는다. 덮어쓰기 실패 시 기존 값과 TTL은 유지한다.
- `evicted_keys`는 LRU로 제거된 키의 누적 개수이며 DEL 및 TTL 만료는 포함하지 않는다.

### 6.3. TTL 관리

- `time.monotonic_ns()`를 사용하여 만료 시각을 계산하고 최소 힙에 저장한다.
- 명령어 실행 시 만료 시각이 지난 항목을 정리한다. 별도의 백그라운드 스레드는 사용하지 않는다.
- `TTL`은 남은 초를 내림하여 반환한다. `EXPIRE`의 초가 0 이하이면 즉시 삭제한다.
- `SET`으로 덮어쓰면 TTL을 초기화하며, `DEL`과 LRU 제거 시에도 TTL을 무효화한다.
- Lazy Deletion을 적용하여 과거 힙 항목은 만료 시점까지 남을 수 있다. 현재 엔트리의 만료 시각과 비교하여 유효한 항목만 삭제한다.

### 6.4. 제약 사항

- 제출 소스에서 `dict`, `set`, `collections`, `heapq`, 내장 `hash()`를 직접 사용하지 않는다.
- Python `list`는 해시맵과 최소 힙의 내부 배열로 사용하며 용량 확장은 직접 구현한다. CLI에서는 `shlex.split()`의 반환 리스트를 명령어 파싱에 사용한다.
- 자료구조별 독립 모듈 및 한국어 Docstring을 작성한다.
- 네트워크 통신, 데이터 영속성, 복잡 자료형, 동시성 처리, KEYS 패턴 매칭 및 보너스 과제는 구현 범위에서 제외한다.

## 7. 실행 및 평가 시연

각 시연은 새로운 `python3 cli.py` 세션에서 진행한다. `KEYS` 출력 순서는 보장하지 않으며 TTL 반환값은 입력 시점에 따라 달라진다.

### 7.1. String 기본 명령어

```text
mini-redis> SET name "Alice"
OK
mini-redis> GET name
"Alice"
mini-redis> EXISTS name
(integer) 1
mini-redis> DBSIZE
(integer) 1
mini-redis> KEYS
1. "name"
mini-redis> DEL name
(integer) 1
mini-redis> GET name
(nil)
mini-redis> KEYS
(empty array)
mini-redis> exit
```

### 7.2. 메모리 관리 및 LRU 자동 제거

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> SET user:3 "Charlie"
OK
mini-redis> GET user:1
(nil)
mini-redis> INFO memory
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> KEYS
1. "user:2"
2. "user:3"
mini-redis> exit
```

### 7.3. GET에 따른 LRU 순서 갱신

```text
mini-redis> CONFIG SET maxmemory 4
OK
mini-redis> SET a 1
OK
mini-redis> SET b 2
OK
mini-redis> GET a
"1"
mini-redis> SET c 3
OK
mini-redis> GET b
(nil)
mini-redis> INFO memory
used_memory:4
maxmemory:4
evicted_keys:1
mini-redis> exit
```

### 7.4. TTL 만료 처리

```text
mini-redis> SET demo value
OK
mini-redis> TTL demo
(integer) -1
mini-redis> EXPIRE demo 3
(integer) 1
mini-redis> TTL demo
(integer) 2
```

만료 시간인 3초가 지난 후 다음 명령어를 실행한다.

```text
mini-redis> GET demo
(nil)
mini-redis> TTL demo
(integer) -2
mini-redis> INFO memory
used_memory:0
maxmemory:0
evicted_keys:0
mini-redis> exit
```

### 7.5. 에러 처리

```text
mini-redis> CONFIG SET maxmemory abc
(error) ERR value is not an integer or out of range
mini-redis> GET
(error) ERR wrong number of arguments for 'GET' command
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
mini-redis> CONFIG SET maxmemory 5
OK
mini-redis> SET name Alice
(error) OOM command not allowed when used_memory > 'maxmemory'
mini-redis> exit
```

## 8. 검증 결과

첨부 프로젝트의 Python 소스를 기준으로 다음 항목을 확인했다.

| 검증 항목 | 결과 |
|---|---|
| 이중 연결 리스트 삽입·삭제·이동 및 양방향 참조 | PASS |
| 해시 충돌, 체이닝, 버킷 2배 확장 및 재해싱 | PASS |
| 최소 힙 삽입·조회·삭제 및 배열 확장 | PASS |
| String 명령어 6개 | PASS |
| 메모리 명령어 2개 및 LRU 제거 | PASS |
| TTL 명령어 2개 및 실제 시간 경과 후 만료 | PASS |
| CLI 에러 출력 및 OOM 처리 | PASS |
| 금지 자료형 및 라이브러리 직접 사용 검사 | PASS |
| Python 3.8 문법 검사 | PASS |

실행 검증은 Python 3.13.5에서 수행했다. Python 3.8은 문법 호환성 검사 결과이며 해당 버전에서 직접 실행한 결과는 아니다.

### 자료구조 직접 검증 (선택)

CLI에서 직접 확인하기 어려운 내부 자료구조의 동작을 확인할 때 사용한다. Bash 또는 Zsh 터미널에서 아래 블록 전체를 실행하며, 별도의 테스트 파일을 생성하지 않는다.

```bash
python3 <<'PY'
from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap

linked = DoublyLinkedList()
a = linked.insert_front('A')
b = linked.insert_back('B')
c = linked.insert_back('C')
linked.move_to_front(c)
assert linked.head is c and c.next is a and linked.tail is b
assert linked.remove_node(a) == 'A'
assert linked.remove_front() == 'C'
assert linked.remove_back() == 'B'
assert linked.head is None and linked.tail is None
print('이중 연결 리스트: PASS')

mapping = HashMap()
mapping.put('Aa', 'Alice')
mapping.put('BB', 'Bob')
assert mapping._hash('Aa') == mapping._hash('BB')
bucket = mapping._buckets[mapping._hash('Aa')]
assert bucket.head.next.data.key == 'BB'
mapping.put('Aa', 'Updated')
for index in range(1, 5):
    mapping.put(f'k{index}', index)
assert len(mapping._buckets) == 8
mapping.put('k5', 5)
assert len(mapping._buckets) == 16
assert mapping.get('Aa') == 'Updated'
assert mapping.get('BB') == 'Bob'
assert all(mapping.get(f'k{i}') == i for i in range(1, 6))
assert mapping.remove('Aa') == 'Updated'
assert not mapping.contains('Aa') and mapping.size() == 6
print('해시맵: PASS (충돌 처리, 버킷 8 → 16)')

heap = MinHeap()
for index in range(9, 0, -1):
    heap.push((float(index), f'k{index}'))
assert len(heap._items) == 16
assert heap.peek() == (1.0, 'k1')
for index in range(1, 10):
    assert heap.pop() == (float(index), f'k{index}')
assert heap.pop() is None
print('최소 힙: PASS')
PY
```
