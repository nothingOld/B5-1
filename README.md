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
├── .gitignore
└── images/                 # 실행 로그 및 검증·성능 시각화 (PNG 9개)
```

## 4. 실행 방법

`images/`는 문서용 증빙 자료이며 프로그램 실행에 필요하지 않다.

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
- 메모리 제한을 초과하면 리스트 맨 뒤의 키부터 제한 이하가 될 때까지 제거한다. LRU 제거는 `SET` 또는 `CONFIG SET maxmemory` 실행 시 동기적으로 수행하며 백그라운드 제거 스레드는 없다.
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

### 6.4. 자료구조 간 구성 및 호출 흐름

```mermaid
flowchart TD
    CLI[cli.py] --> R[MiniRedis]
    R --> H[HashMap: 키 조회]
    R --> L[DoublyLinkedList: LRU 순서]
    R --> M[MinHeap: TTL]
    H --> B[버킷별 DoublyLinkedList: 체이닝]
    B --> E[HashEntry → RedisEntry]
    E -->|lru_node 참조| L
    M -->|만료 항목의 키로 현재 엔트리 조회| H
```

LRU 리스트의 `head`는 가장 최근에 사용한 키(MRU), `tail`은 가장 오래 사용하지 않은 키(LRU)다. 해시맵 버킷의 연결 리스트와 LRU 리스트는 동일한 클래스를 사용하지만 서로 다른 노드와 인스턴스를 갖는다.

- `GET`: `_purge_expired()` → 해시맵 조회 → 유효한 키의 `lru_node`를 맨 앞으로 이동 → 값 반환. 이미 만료된 키는 삭제하고 `(nil)`을 반환하므로 LRU 갱신을 하지 않는다.
- `SET`: 만료 정리 → 단일 엔트리 크기 검사 → 저장/덮어쓰기 및 LRU 갱신 → 메모리 초과 시 `tail`부터 반복 제거.
- `DEL` / TTL / LRU: 공통 `_delete_key()`로 해시맵 삭제, LRU 노드 분리, `used_memory` 차감, TTL 무효화를 수행한다. `evicted_keys`는 LRU 제거 경로에서만 증가한다.

**노드 삭제 및 재사용 정책:** `HashMap.put()`은 기존 키의 값을 갱신할 때 기존 버킷 노드를 그대로 사용한다. LRU의 `move_to_front()`도 기존 노드 객체를 분리한 후 다시 연결한다. `remove_node()`는 `prev`, `next`를 `None`으로 초기화하며, 삭제된 노드를 보관하는 풀은 사용하지 않는다. 동일 키를 다시 저장하면 새 엔트리와 노드가 생성된다. 재해싱은 기존 `HashEntry` 객체를 새 버킷의 새 노드에 연결한다. LRU 노드 참조는 `RedisEntry`에 있으므로 재해싱으로 변경되지 않는다. 더 이상 참조되지 않는 객체는 Python의 메모리 관리에 맡긴다.

**시간 복잡도 및 전제:** 단일 스레드 REPL에서 유효한 노드 참조를 직접 전달하고, 키 길이가 일정하며 해시가 충분히 분산된다는 조건에서 해시맵 조회는 평균 O(1), LRU 노드 이동은 O(1)이다. LRU 대상 선택 자체도 `tail` 참조로 O(1)이다. 해시 충돌이 집중되면 조회는 최악 O(n)이며, 재해싱·TTL 정리·복수 키 제거·UTF-8 인코딩까지 포함한 전체 명령 실행 시간이 항상 O(1)인 것은 아니다. 동시성 제어와 멀티스레드 안전성은 보장하지 않는다.

| 연산 | 시간 복잡도 (키 길이 일정 가정) |
|---|---|
| 연결 리스트 삽입·삭제·이동 | O(1) |
| 해시맵 조회·삭제 | 평균 O(1), 최악 O(n) |
| 해시맵 삽입 | 평균 상각 O(1), 재해싱 시 O(n + B) |
| 최소 힙 조회 | O(1) |
| 최소 힙 삽입·삭제 | O(log h) (삽입의 배열 확장 비용은 별도, 상각 기준) |
| KEYS | O(B + n) 및 문자열 출력 비용 |

`n`은 저장 키 수, `B`는 버킷 수, `h`는 무효 항목을 포함한 힙 항목 수다. TTL 정리는 만료된 힙 항목을 `k`개 처리할 때 평균 O(k log h), 복수 LRU 제거는 제거 대상 수에 비례하는 추가 비용이 발생한다.

### 6.5. 제약 사항

- 제출 소스에서 `dict`, `set`, `collections`, `heapq`, 내장 `hash()`를 직접 사용하지 않는다.
- Python `list`는 해시맵과 최소 힙의 내부 배열로 사용하며 용량 확장은 직접 구현한다. CLI에서는 `shlex.split()`의 반환 리스트를 명령어 파싱에 사용한다.
- 자료구조별 독립 모듈 및 한국어 Docstring을 작성한다.
- 네트워크 통신, 데이터 영속성, 복잡 자료형, 동시성 처리, KEYS 패턴 매칭 및 보너스 과제는 구현 범위에서 제외한다.

## 7. 실행 및 평가 시연

아래 이미지는 첨부 소스에서 실제 CLI를 실행하여 수집한 입출력 로그를 이미지로 렌더링한 것이다(사용자 PC의 화면 캡처 또는 가상의 실행 결과가 아니다). 테스트와 성능 그림도 실제 실행 결과를 사용한다.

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

![String 명령어 6개 — 실제 실행 로그](images/01_basic_commands.png)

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

![LRU 제거 후 used_memory 22 B, evicted_keys 1 — 실제 실행 로그](images/02_lru_eviction.png)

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

![TTL 설정 후 3.2초 경과 — 실제 실행 로그](images/03_ttl_expiration.png)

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

![입력 오류 및 OOM — 실제 실행 로그](images/04_error_handling.png)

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

### 8.1. 회귀 테스트 (자료구조·LRU·TTL·CLI)

프로젝트 루트에서 Bash/Zsh로 다음 블록 전체를 실행한다. `unittest` 기반의 단위·통합 테스트를 README에 포함했으므로 별도 테스트 파일 없이 반복 검증할 수 있다. 테스트용 표준 라이브러리는 제출 소스에 추가하지 않는다. TTL 경계 검증은 모의 시계를 사용하여 실제 대기 없이 1ns 전과 만료 시각을 정확히 재현한다. 실제 시간 경과는 7.4의 시연으로 확인할 수 있다.

```bash
python3 <<'PY'
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from cli import _execute_command
from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from mini_redis import MiniRedis
from min_heap import MinHeap


class RegressionTests(unittest.TestCase):
    """평가 보완 항목의 회귀 테스트."""

    def test_lru_and_keys(self):
        redis = MiniRedis()
        redis.config_set_maxmemory(6)
        for key in ('a', 'b', 'c'):
            redis.set(key, '1')
        node = redis._data.get('a').lru_node
        redis.get('a')
        redis.set('b', '2')
        redis.exists('c')
        self.assertIsNone(redis.get('missing'))
        self.assertIs(redis._data.get('a').lru_node, node)
        self.assertEqual(redis._lru.head.data, 'b')
        self.assertEqual(redis._lru.head.next.data, 'a')
        self.assertEqual(redis._lru.tail.data, 'c')
        redis.set('d', '3')
        self.assertIsNone(redis.get('c'))
        self.assertEqual(sorted(redis.keys()), ['a', 'b', 'd'])
        output = _execute_command(redis, ['KEYS'])
        keys = [json.loads(line.split('. ', 1)[1])
                for line in output.splitlines()]
        self.assertCountEqual(keys, ['a', 'b', 'd'])

    def test_eviction_and_info(self):
        redis = MiniRedis()
        redis.config_set_maxmemory(20)
        for key, value in (('user:1', 'Alice'), ('user:2', 'Bob'),
                           ('user:3', 'Charlie')):
            redis.set(key, value)
        self.assertEqual(redis.keys(), ('user:3',))
        self.assertEqual(redis.info_memory(), (13, 20, 2))
        output = _execute_command(redis, ['INFO', 'memory'])
        self.assertEqual(output, 'used_memory:13\nmaxmemory:20\nevicted_keys:2')
        fields = tuple((name, int(value)) for name, value in
                       (line.split(':', 1) for line in output.splitlines()))
        self.assertEqual(fields, (('used_memory', 13), ('maxmemory', 20),
                                  ('evicted_keys', 2)))
        with self.assertRaises(MemoryError):
            redis.set('user:3', 'x' * 30)
        self.assertEqual(redis.get('user:3'), 'Charlie')
        self.assertEqual(redis.info_memory(), (13, 20, 2))
        redis.config_set_maxmemory(10)
        self.assertEqual(redis.info_memory(), (0, 10, 3))
        redis.config_set_maxmemory(0)
        redis.set('한글', '데이터')
        self.assertEqual(redis.info_memory(), (15, 0, 3))
        redis.delete('한글')
        self.assertEqual(redis.info_memory(), (0, 0, 3))

    def test_ttl_garbage_and_boundary(self):
        redis = MiniRedis()
        second = 1_000_000_000
        with patch('mini_redis.time.monotonic_ns', return_value=0) as clock:
            for key in ('reset', 'overwrite', 'recreate', 'evict', 'due'):
                redis.set(key, 'v')
                redis.expire(key, 1)
            redis.expire('reset', 5)
            redis.set('overwrite', 'new')
            redis.delete('recreate')
            redis.set('recreate', 'new')
            # evict를 가장 오래 사용하지 않은 키로 만든다.
            for key in ('reset', 'overwrite', 'recreate', 'due'):
                redis.get(key)
            redis.config_set_maxmemory(redis.used_memory - 6)
            self.assertIsNone(redis.get('evict'))
            redis.config_set_maxmemory(0)
            redis.set('evict', 'new')
            heap = redis._expiry_heap
            stale = sum(redis._data.get(key) is None or
                        redis._data.get(key).expire_at != expire_at
                        for expire_at, key in heap._items[:heap.size()])
            self.assertEqual((stale, heap.size()), (4, 6))
            print(f'\nTTL 무효 항목: {stale}/{heap.size()} '
                  f'({stale / heap.size():.2%})', flush=True)
            clock.return_value = second - 1
            self.assertEqual(redis.get('due'), 'v')
            self.assertEqual(redis.ttl('due'), 0)
            head_after_due = redis._lru.head.next
            clock.return_value = second
            self.assertIsNone(redis.get('due'))
            self.assertIs(redis._lru.head, head_after_due)
            self.assertEqual(redis.ttl('due'), -2)
            self.assertEqual(redis.ttl('reset'), 4)
            for key in ('overwrite', 'recreate', 'evict'):
                self.assertEqual(redis.get(key), 'new')
                self.assertEqual(redis.ttl(key), -1)
            self.assertEqual(heap.size(), 1)
            self.assertEqual(redis.evicted_keys, 1)
            redis.delete('overwrite')
            redis.expire('recreate', 0)
            self.assertEqual(redis.evicted_keys, 1)
            clock.return_value = 5 * second
            self.assertEqual(redis.dbsize(), 1)
            self.assertEqual(redis.keys(), ('evict',))
            self.assertEqual(redis.info_memory(), (8, 0, 1))
            self.assertEqual(heap.size(), 0)

    def test_linked_list_boundaries(self):
        linked = DoublyLinkedList()
        self.assertIsNone(linked.remove_front())
        self.assertIsNone(linked.remove_back())
        node = linked.insert_front('A')
        self.assertIs(linked.head, node)
        self.assertIs(linked.tail, node)
        linked.move_to_front(node)
        self.assertIs(linked.head, node)
        self.assertIsNone(node.prev)
        self.assertIsNone(node.next)
        self.assertEqual(linked.remove_node(node), 'A')
        self.assertIsNone(linked.head)
        self.assertIsNone(linked.tail)
        node = linked.insert_back('B')
        self.assertEqual(linked.remove_back(), 'B')
        self.assertIsNone(linked.head)
        self.assertIsNone(linked.tail)
        linked.insert_back('C')
        self.assertEqual(linked.remove_front(), 'C')
        self.assertIsNone(linked.head)
        self.assertIsNone(linked.tail)

    def test_hash_collision_resize(self):
        mapping = HashMap()
        mapping.put('Aa', 'Alice')
        mapping.put('BB', 'Bob')
        self.assertEqual(mapping._hash('Aa'), mapping._hash('BB'))
        node = mapping._find_node('Aa')
        mapping.put('Aa', 'Updated')
        self.assertIs(mapping._find_node('Aa'), node)
        for i in range(4):
            mapping.put(f'k{i}', i)
        self.assertEqual(len(mapping._buckets), 8)
        mapping.put('k4', 4)
        self.assertEqual(len(mapping._buckets), 16)
        self.assertEqual(mapping.size(), 7)
        self.assertEqual(mapping.get('Aa'), 'Updated')
        self.assertEqual(mapping.get('BB'), 'Bob')
        for i in range(5):
            self.assertEqual(mapping.get(f'k{i}'), i)
        self.assertEqual(mapping.remove('Aa'), 'Updated')
        self.assertEqual(mapping.get('BB'), 'Bob')
        mapping.put('Aa', 'New')
        self.assertEqual(mapping.get('Aa'), 'New')
        self.assertEqual(mapping.size(), 7)

    def test_heap(self):
        heap = MinHeap()
        for i in range(9, 0, -1):
            heap.push((float(i), f'k{i}'))
        self.assertEqual(len(heap._items), 16)
        self.assertEqual(heap.peek(), (1.0, 'k1'))
        for i in range(1, 10):
            self.assertEqual(heap.pop(), (float(i), f'k{i}'))
        self.assertIsNone(heap.pop())

    def test_cli_errors(self):
        commands = ('HELLO', 'GET', 'CONFIG SET maxmemory abc',
                    'CONFIG SET maxmemory -1', 'SET msg "broken',
                    'CONFIG SET maxmemory 5', 'SET name Alice', 'exit')
        result = subprocess.run([sys.executable, 'cli.py'],
                                input='\n'.join(commands) + '\n',
                                text=True, capture_output=True, check=True)
        expected = (
            "(error) ERR unknown command 'HELLO'",
            "(error) ERR wrong number of arguments for 'GET' command",
            '(error) ERR value is not an integer or out of range',
            '(error) ERR value is not an integer or out of range',
            '(error) ERR syntax error', 'OK',
            "(error) OOM command not allowed when used_memory > 'maxmemory'",
        )
        self.assertEqual(result.stdout.split('mini-redis> ')[1:],
                         [line + '\n' for line in expected] + [''])
        self.assertEqual(result.stderr, '')


unittest.main(verbosity=2)
PY
```

**추가 검증 실측 결과 (Python 3.13.5 / Linux):**

```text
7 tests: OK
TTL 무효 항목: 4/6 (66.67%)
```

| 검증 그룹 | 확인 내용 | 결과 |
|---|---|---|
| LRU·KEYS | GET/SET 순서 갱신, 실패 GET/EXISTS 순서 유지, KEYS 순서 비의존 비교 | PASS |
| Eviction·INFO | 복수 제거, 한도 축소, INFO 필드와 형식, OOM 및 UTF-8 계산 | PASS |
| TTL 경계·가비지 | EXPIRE 재설정, SET/DEL/LRU 후 재생성, 만료 직전/직후 GET, 힙 정리, 집계 구분 | PASS |
| 이중 연결 리스트 | 빈 리스트, 단일 노드, 기존 객체 이동 및 제거 | PASS |
| 해시 충돌·재해싱 | 충돌 노드, 갱신 시 참조 유지, 0.75 경계 및 2배 확장, 데이터 보존 | PASS |
| 최소 힙 | 용량 확장 및 최소값 순서 삭제 | PASS |
| CLI 오류 | 실제 CLI 프로세스의 에러 문구, 프롬프트, 종료 상태 | PASS |

![unittest 7개 통과 — 실제 실행 로그](images/05_regression_tests.png)

### 8.2. TTL 힙 가비지와 재해싱의 검증 범위

가비지 비율은 활성 힙 영역(`_items[:size()]`)에서 현재 엔트리가 없거나 현재 `expire_at`이 다른 항목 수를 전체 힙 항목 수로 나눈 값으로 정의한다. 힙이 비어 있으면 0%로 정의한다. 테스트에서는 6개 중 4개(66.67%)가 무효이며, 첫 만료 시각 이후 1개만 남고 마지막 만료 시각 이후 0개가 되는 것을 검증했다. 동일한 키·만료 시각이 중복 등록된 경우 이 지표는 논리적으로 중복인 항목까지 구별하지 못한다. 운영 모니터링을 추가 구현한 것은 아니다.

재해싱은 7번째 키 삽입으로 8→16 버킷 확장이 발생하고 기존 7개 키의 값이 보존되는지를 검증했다. 단일 스레드에서 정상 완료한 재해싱의 데이터 일관성을 확인한 것이며, 메모리 할당 실패 시 롤백이나 멀티스레드 원자성을 보장하는 테스트는 아니다. 재해싱 성능은 11절에서 추가 측정한다.

## 9. 에러 메시지 표준

CLI 에러는 `(error) <분류> <상세 메시지>` 형식을 사용한다. `ERR`는 명령어·인자·문법·정수 입력 오류, `OOM`은 단일 엔트리의 논리 메모리 제한 초과를 나타낸다. 별도의 숫자형 오류 코드는 현재 구현에 없다. 정상적인 미존재 키 반환값 `(nil)`, `(integer) 0`, `(integer) -2`는 오류가 아니다.

| 오류 유형 | 표준 출력 | 입력 예시 |
|---|---|---|
| 알 수 없는 명령어 | `(error) ERR unknown command '<cmd>'` | `HELLO` |
| 인자 개수 불일치 | `(error) ERR wrong number of arguments for '<cmd>' command` | `GET` |
| 정수 파싱 실패 또는 음수 maxmemory | `(error) ERR value is not an integer or out of range` | `CONFIG SET maxmemory abc` |
| 문법 오류 | `(error) ERR syntax error` | 닫히지 않은 따옴표, 잘못된 CONFIG/INFO 하위 명령 |
| 단일 엔트리 메모리 초과 | `(error) OOM command not allowed when used_memory > 'maxmemory'` | 제한 5바이트에서 `SET name Alice` |

알 수 없는 명령어는 입력된 명령어의 원래 대소문자를, 인자 개수 오류는 대문자로 변환된 명령어를 출력한다. 정수는 ASCII 10진수와 선택적 부호를 검사하며, Python 정수 변환의 제약을 적용한다. 고정된 64비트 범위를 별도로 강제하는 구현은 아니다. 오류 출력 후 REPL은 계속 동작한다. OOM으로 저장이 거부되면 기존 엔트리와 TTL은 유지된다(명령어 시작 시 이미 만료된 키 정리는 수행될 수 있음).

## 10. 해시 함수 설계 및 충돌률 분석

현재 해시 함수는 각 문자의 유니코드 정수값 `ord(character)`에 대해 `h = (31 * h + ord(character)) % B`를 반복한다. 문자열의 순서를 반영하고, 나머지 연산으로 유효한 버킷 인덱스를 유지하며, Python 내장 `hash()` 없이 결과를 재현할 수 있도록 설계했다. 31은 홀수인 소수로 선택한 상수이며, 모든 입력에서 균등 분포나 충돌 방지를 보장하지 않는다. 실제로 `Aa`와 `BB`는 같은 해시값을 가지므로 체이닝으로 충돌을 처리한다. 버킷 수가 2의 거듭제곱이므로 특정 키 패턴에 따라 하위 비트에 충돌이 집중될 수 있다.

11절의 10만 건 성능 측정 코드에서 동일한 버킷 수에 대해 다음 두 종류의 키 분포를 실측했다.

| 항목 | 순차 키 `user:000000` ~ `user:099999` | 고정 시드 무작위 접미사 키 |
|---|---:|---:|
| 키 개수 | 100,000 | 100,000 |
| 버킷 개수 | 262,144 | 262,144 |
| 사용 중인 버킷 | 85,840 | 83,126 |
| 충돌 초과 엔트리 수 | 14,160 | 16,874 |
| 충돌률 | 14.16% | 16.874% |
| 최대 체인 길이 | 2 | 6 |

충돌 초과 엔트리 수 = 전체 키 수 − 사용 중인 버킷 수, 충돌률 = 충돌 초과 엔트리 수 / 전체 키 수 × 100으로 정의한다. 이는 최종 버킷 배치에 대한 지표이며 전체 삽입 과정의 누적 충돌 횟수나 충돌하는 키 쌍의 비율은 아니다. 무작위 접미사 실험은 고정 시드 42로 동일 버킷 용량에서 해시 함수의 인덱스 분포만 측정했다. 결과는 해당 입력에 한정되며 다른 데이터 분포에 대한 일반적인 성능을 보장하지 않는다.

![순차 키와 무작위 접미사 키의 충돌률 및 최대 체인 길이](images/06_hash_distribution.png)

## 11. 10만 건 환경 성능 및 병목 분석

### 11.1. 실제 성능 측정

제출된 Python 소스를 수정하지 않고 100,000개의 고유 키와 32바이트 ASCII 값을 저장하는 단일 프로세스 실험을 수행했다. 무제한 메모리(`maxmemory=0`), 순차 삽입·조회, Python 3.13.5 / Linux x86_64(AMD EPYC 9V74) 환경의 단일 측정 결과다. TTL 일괄 만료는 모의 시계로 동일 만료 시각을 설정하고, 만료 정리 작업 자체의 시간을 측정했다.

| 측정 항목 | 실측 결과 |
|---|---:|
| 100,000건 SET 전체 | 1.060383초 |
| 100,000건 GET 전체 | 0.133642초 |
| 최종 버킷 확장 포함 SET (98,305번째) | 132.477ms |
| 최종 버킷 용량 | 262,144 |
| KEYS 결과 생성 및 문자열 포맷 | 92.438ms |
| KEYS 결과 크기 (프롬프트 제외) | 2,088,894바이트 |
| TTL 100,000건 등록 | 0.431415초 |
| 100,000건 동시 만료 정리 (DBSIZE 호출) | 0.749001초 |
| 전체 데이터의 논리 메모리 (만료 전) | 4,300,000바이트 |

실측값은 머신 부하, Python 버전, 키 길이·분포에 따라 달라진다. KEYS 측정에는 터미널 출력 비용이 포함되지 않으며, SET/GET 시간은 엔진 직접 호출 기준으로 CLI 파싱/입출력을 포함하지 않는다. 마지막 확장 시간은 재해싱만 분리한 값이 아니라 해당 SET 명령 전체의 시간이다. 평균·백분위 지연시간이나 반복 실험으로 산출한 통계는 아니다.

![10만 건 반복 처리 및 단일 명령 처리 시간 — 실제 측정값](images/07_benchmark_results.png)

### 11.2. 측정 재현 명령어

```bash
python3 <<'PY'
from time import perf_counter
from random import Random
from mini_redis import MiniRedis
from cli import _execute_command
from unittest.mock import patch

n = 100_000
redis = MiniRedis()
keys = tuple(f'user:{i:06d}' for i in range(n))
value = 'x' * 32
resize_times = []
start = perf_counter()
for i, key in enumerate(keys):
    capacity = len(redis._data._buckets)
    before = perf_counter()
    redis.set(key, value)
    if len(redis._data._buckets) != capacity:
        resize_times.append((i + 1, capacity, len(redis._data._buckets), perf_counter() - before))
insert = perf_counter() - start
assert redis.dbsize() == n
assert redis.used_memory == n * 43
start = perf_counter()
for key in keys:
    assert redis.get(key) == value
lookup = perf_counter() - start
lengths = []
for bucket in redis._data._buckets:
    count = 0
    node = bucket.head if bucket is not None else None
    while node is not None:
        count += 1
        node = node.next
    lengths.append(count)
occupied = sum(length > 0 for length in lengths)
assert sum(lengths) == n
print(f'n={n} capacity={len(lengths)} occupied={occupied} collisions={n-occupied} max_chain={max(lengths)}')
print(f'insert={insert:.6f}s lookup={lookup:.6f}s last_resize={resize_times[-1]}')
start = perf_counter()
result = _execute_command(redis, ['KEYS'])
print(f'keys_format={perf_counter()-start:.6f}s output_bytes={len(result.encode("utf-8"))}')
now = 0
with patch('mini_redis.time.monotonic_ns', new=lambda: now):
    start = perf_counter()
    for key in keys:
        assert redis.expire(key, 1) == 1
    print(f'expire_registration={perf_counter()-start:.6f}s')
    now = 1_000_000_000
    start = perf_counter()
    assert redis.dbsize() == 0
    print(f'expire_burst={perf_counter()-start:.6f}s')
assert redis.info_memory() == (0, 0, 0)
# 비교용 고정 시드 무작위 키 분포 (동일 버킷 크기)
from hash_map import HashMap
mapping = HashMap()
mapping._buckets = [None] * len(lengths)
rng = Random(42)
counts = [0] * len(lengths)
for i in range(n):
    key = f'{i:06d}:{rng.getrandbits(64):016x}'
    counts[mapping._hash(key)] += 1
occupied_random = sum(c > 0 for c in counts)
print(f'random occupied={occupied_random} collisions={n-occupied_random} max_chain={max(counts)}')
PY
```

### 11.3. 병목 후보 및 개선 대책 (향후 설계, 미구현)

| 병목 | 현재 구현 및 영향 | 개선 방향 |
|---|---|---|
| 재해싱 | `_resize()`가 한 명령에서 기존 버킷 및 엔트리를 이동한다. 확장 시 지연 급증 및 순간 메모리 증가 가능 | 신규·기존 버킷을 함께 유지하면서 명령당 일정 수를 옮기는 점진적 재해싱. 이동 중 조회·갱신·삭제는 두 테이블의 상태를 일관되게 처리 |
| 해시 충돌 | `_find_node()`는 해당 버킷을 선형 탐색한다. 편향된 키 입력에서 최악 O(n) | 입력 분포별 충돌률/최대 체인 측정, 비트 혼합이 강화된 해시 함수 검토 |
| TTL 집중 만료 | `_purge_expired()`가 만료된 힙 항목을 한 번에 정리한다. 10만 건 동시 만료 시 후속 명령 지연 | 명령당 정리 개수 또는 시간 제한을 두고 분할. 요청 키는 반드시 개별 만료 확인하고 DBSIZE/KEYS/INFO의 정확성 정책도 유지해야 함 |
| Lazy Deletion | 재설정·삭제된 TTL 항목이 과거 만료 시각까지 남아 힙 크기가 유효 키 수보다 커질 수 있음 | 무효 비율 및 힙 크기 추적, 임계치 초과 시 유효 항목만으로 힙 재구성. 재구성 자체의 지연도 측정 |
| LRU 반복 제거 | 대형 SET 또는 제한 축소 시 다수의 키를 동기적으로 제거 | 메모리 제한 충족을 보장하면서 제거 작업의 비용을 줄이도록 설계. 제한을 초과한 상태로 성공을 반환하지 않음 |
| KEYS 및 CLI I/O | 전체 버킷 순회, 결과 문자열 생성, 터미널 출력이 단일 스레드를 점유 | 커서 기반 분할 조회 및 출력 버퍼링 검토. 현재 KEYS 동작은 유지 |
| 객체 메모리 | 엔트리·버킷·노드·힙 및 Python 객체 오버헤드는 논리 메모리에 미포함 | 13절의 실제 할당량 및 RSS 측정 병행 |

### 11.4. 샤딩·파티셔닝·병렬화 제안 (미구현)

- **샤딩 기준:** 고정된 논리 파티션 수 `S`에 대해 버킷 용량과 독립적인 안정적 해시값을 계산하고 `H_route(key) % S`로 담당 파티션을 선택한다(`H_route`는 별도로 직접 설계한 안정적 해시 함수이며 Python 내장 `hash()`를 뜻하지 않는다). 현재 `_hash()`는 각 해시맵의 버킷 용량에 의존하므로 샤드 라우팅에 그대로 사용하면 재해싱 때 담당 파티션이 바뀔 수 있다.
- **파티션 내부:** 샤드별 `HashMap`, LRU 리스트, TTL 힙, 메모리 카운터를 독립 관리한다. 키 기반 명령은 담당 샤드에서 처리하여 경합을 줄인다.
- **메모리와 정책:** 전역 `maxmemory`를 샤드별 예산으로 분배하면 글로벌 LRU와 동일하지 않을 수 있다. 정확한 글로벌 LRU가 필요한 경우 샤드 간 가장 오래된 후보의 비교와 예산 조정이 필요하다. `DBSIZE`/`INFO`는 샤드별 결과를 합산하고, `KEYS`는 병합하며 일관된 스냅샷 정책을 정의한다.
- **병렬화:** 우선 단일 프로세스 내 논리 파티션으로 검증한다. CPU 병렬화를 위해 샤드별 프로세스 분리를 검토할 수 있지만 IPC·직렬화·전역 집계 비용이 추가된다. 현재의 단일 스레드 CLI 및 네트워크 미구현 범위에서는 실제 병렬화를 적용하지 않는다.
- **검증 계획:** 1/2/4개 샤드의 같은 데이터·요청 워크로드에서 처리량, p50/p95/p99 지연시간, 최대 지연, 실제 메모리 및 샤드별 불균형을 비교한다. I/O 포함/제외 조건을 분리하고 TTL 동시 만료와 충돌 집중 입력을 추가한다.

## 12. LFU 정책 전환 설계 (미구현)

현재 구현은 최근 접근 순서에 따라 제거 대상을 정하는 LRU다. LFU(Least Frequently Used)로 전환하면 접근 빈도가 가장 낮은 키를 먼저 제거하고, 빈도가 같은 키 사이에서는 LRU로 결정한다. 기존 LRU는 변경하지 않았으며 아래는 확장 설계 계획이다.

![LRU와 LFU 제거 기준 비교 — LFU는 미구현 설계](images/09_lru_lfu_comparison.png)

### 12.1. 빈도 카운트 및 자료구조 설계

| 구성 요소 | 변경 계획 |
|---|---|
| `RedisEntry` | `frequency`(접근 횟수), `frequency_bucket`(소속 빈도 버킷 참조), 빈도 버킷 내부 노드 참조 추가 |
| 기존 `HashMap` | 키 → `RedisEntry` 조회 유지 |
| 빈도 버킷 리스트 | 빈도 오름차순으로 정렬된 이중 연결 리스트. 각 버킷은 같은 빈도의 키를 관리하는 LRU 리스트 보유 |
| 최소 빈도 | 빈도 버킷 리스트의 head를 사용하여 현재 최소 빈도 버킷 확인 |
| TTL 최소 힙 | 기존 만료 관리 그대로 유지 |
| 메모리 카운터 | 기존 `used_memory`, `maxmemory`, `evicted_keys` 유지 |

```mermaid
flowchart LR
    H[HashMap: key → RedisEntry] --> E[frequency / bucket / node 참조]
    E --> B2
    B1[빈도 1: head] <--> B2[빈도 2]
    B2 <--> B5[빈도 5]
    B1 --> L1[MRU ↔ LRU]
    B2 --> L2[MRU ↔ LRU]
    B5 --> L5[MRU ↔ LRU]
    B1 -->|제거 대상| L1
```

빈도 버킷은 서로 다른 빈도 값만 보유하며 연속된 숫자일 필요는 없다. 빈 버킷을 즉시 제거하고 최소 빈도를 head로 관리하면 DEL/TTL로 최소 빈도 버킷이 사라져도 빈도를 순차 탐색할 필요가 없다.

### 12.2. 정책별 동작

| 명령/이벤트 | LFU 전환 후 계획 |
|---|---|
| 새 키 SET | 빈도 1로 시작, 빈도 1 버킷의 MRU 위치에 삽입 |
| 기존 키 SET 성공 / GET 성공 | 빈도 `f → f+1`, 다음 버킷에 해당 빈도가 없으면 현재 버킷 뒤에 생성, 기존 노드를 새 버킷의 MRU로 이동 또는 노드 참조 갱신 |
| GET 실패 / EXISTS / TTL / EXPIRE | 빈도 변경 없음 |
| DEL / TTL 만료 | 소속 버킷에서 노드 삭제, 빈 버킷 제거, 메모리 차감 및 TTL 무효화 |
| 메모리 초과 | 최소 빈도 버킷(head)의 LRU 키(tail)부터 반복 제거, `evicted_keys` 증가 |
| OOM | 저장 거부, 기존 유효 엔트리의 빈도 및 TTL 유지 |

해시맵 조회가 평균 O(1)이고 버킷·키 노드 참조를 직접 보유할 때 빈도 승격 및 제거 대상 선택은 O(1)로 설계할 수 있다. 단, 재해싱, 다중 제거 및 TTL 정리 등 전체 명령의 비용은 별도다. 최소 힙을 이용하여 `(frequency, last_access, key)`를 관리하는 대안도 있지만 빈도 갱신에 O(log n) 비용이 들고 지연 삭제 항목이 늘어날 수 있어 빈도 버킷 설계를 우선한다.

### 12.3. 전환 및 검증 계획

기존 LRU에서 LFU로 전환할 때 과거 접근 빈도는 보존되어 있지 않으므로 기존 키의 빈도를 1로 초기화하고 현재 LRU 순서를 동일 빈도 버킷에 유지한다. 이후 접근부터 빈도를 누적한다. 전환 자체는 O(n)이며 새 빈도 구조를 구축한 뒤 정책을 교체한다. 장기간 접근이 없는 고빈도 키가 과도하게 생존하는 문제는 향후 빈도 감쇠/상한 정책으로 검토한다. 빈도 감쇠는 별도 비용과 정확성 정책이 필요하다.

검증 시나리오: A를 여러 번 조회한 후 B, C를 저장하여 공간이 부족해질 때 A보다 빈도가 낮은 키가 먼저 제거되는지 확인한다. 동일 빈도의 두 키는 오래된 키부터 제거하고, 최소 빈도 버킷 전체 삭제, TTL 만료, OOM 실패 시 빈도 유지, 메모리 사용량 및 누적 제거 횟수 보존을 검증한다. 이 시나리오는 LFU 구현 이후 수행할 계획이며 현재 실행한 테스트가 아니다.

## 13. 메모리 측정 기준과 비교 보정

### 13.1. 논리 메모리와 실제 할당량 구분

미션의 채점 기준인 `used_memory = Σ(len(utf8(key)) + len(utf8(value)))`는 키와 값의 UTF-8 바이트 합만 측정한다. 해시 버킷, 연결 리스트 노드, TTL 힙 항목, Python 객체 헤더, 배열 여유 공간 및 할당자 오버헤드는 제외한다. 따라서 `maxmemory`는 운영체제 수준의 실제 메모리 상한이 아니며 프로세스의 OOM을 방지한다고 보장할 수 없다.

비교 시 같은 키·값·TTL 분포, 접근 패턴, Python 버전 및 측정 시점을 사용한다. 논리 메모리는 원래 미션 기준을 그대로 보고하고 실제 사용량을 별도 지표로 기록한다. 논리 메모리에 임의의 고정 오버헤드 계수를 더해 채점 값을 변경하지 않는다.

- Python 할당량: 빈 저장소 기준선 대비 `tracemalloc`의 현재 할당량 증가분 및 피크 증가분을 측정한다.
- 보정 지표: 추적 할당량 증가분 − `used_memory`를 차이로, 추적 할당량 증가분 / `used_memory`를 배율로 보고한다(논리 메모리가 0이면 비율은 계산하지 않음). 공유 객체, 문자열 인코딩 및 추적 범위에 따라 차이가 달라지므로 이를 순수 자료구조 오버헤드와 동일시하지 않는다.
- 프로세스 메모리: 운영 비교 시 별도 프로세스에서 동일 워크로드의 RSS/최대 RSS를 측정하고 빈 프로세스 또는 빈 저장소 기준선과 비교한다. `tracemalloc` 수치는 RSS를 대체하지 않는다.

### 13.2. 10만 건 메모리 측정 (실측)

성능 측정과 별도의 실행에서 100,000개의 서로 다른 11바이트 키 및 32바이트 값(0으로 패딩된 10진수 문자열)을 생성해 저장하고 측정했다. 값 객체 공유에 따른 영향을 줄이기 위해 고유한 값을 사용했다. TTL은 설정하지 않았다.

| 항목 | 실측 결과 |
|---|---:|
| 논리 메모리 `used_memory` | 4,300,000 B |
| 빈 저장소 할당량 기준선 | 1,440 B |
| 현재 추적 할당량 증가분 | 59,759,064 B |
| 피크 추적 할당량 증가분 | 74,905,869 B |
| 현재 증가분과 논리 메모리 차이 | 55,459,064 B |
| 현재 증가분 / 논리 메모리 | 13.90배 |

![논리 메모리 및 tracemalloc 추적 할당량 비교](images/08_memory_usage.png)

이는 Python 3.13.5 / Linux에서 한 차례 측정한 Python 추적 할당량이며 실제 프로세스 RSS나 모든 워크로드에 적용할 보정 계수는 아니다. 시간 측정과 분리하여 `tracemalloc` 자체의 시간 오버헤드가 11절 성능 측정에 포함되지 않도록 했다.

```bash
python3 <<'PY'
import gc
import tracemalloc
from mini_redis import MiniRedis

tracemalloc.start()
redis = MiniRedis()
gc.collect()
baseline, _ = tracemalloc.get_traced_memory()
tracemalloc.reset_peak()
for index in range(100_000):
    redis.set(f'user:{index:06d}', f'{index:032d}')
gc.collect()
current, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
used = redis.info_memory()[0]
assert used == 4_300_000
print(f'payload={used} baseline={baseline} current_delta={current-baseline} peak_delta={peak-baseline} ratio={(current-baseline)/used:.2f}')
PY
```

> LFU 전환, 점진적 재해싱, 샤딩, 병렬화, 운영용 가비지 모니터링은 향후 설계/검토 사항이다. 현재 제출물은 기존 필수 기능 및 Python 구현 파일 5개를 유지하며, 문서용 PNG 이미지 9개만 추가한다. 별도 테스트 파일, 보너스 과제 또는 실행 의존성을 도입하지 않는다.
