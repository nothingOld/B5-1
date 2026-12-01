"""Mini Redis의 String, 메모리 관리, LRU 및 TTL 기능 구현."""

import time
from typing import Optional, Tuple

from doubly_linked_list import DoublyLinkedList, Node
from hash_map import HashMap
from min_heap import MinHeap


class RedisEntry:
    """저장 값, 만료 시각 및 LRU 노드 참조를 관리한다."""

    def __init__(self, value: str, lru_node: Node) -> None:
        self.value = value
        self.expire_at: Optional[int] = None
        self.lru_node = lru_node


class MiniRedis:
    """직접 구현한 자료구조를 사용하는 인메모리 저장소."""

    _NS_PER_SECOND = 1_000_000_000

    def __init__(self) -> None:
        self._data = HashMap()
        self._lru = DoublyLinkedList()
        self._expiry_heap = MinHeap()
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    def set(self, key: str, value: str) -> str:
        """키와 값을 저장하고 메모리 제한을 적용한다."""
        self._purge_expired()
        new_size = self._entry_size(key, value)

        if self.maxmemory > 0 and new_size > self.maxmemory:
            raise MemoryError(
                "OOM command not allowed when used_memory > 'maxmemory'"
            )

        entry = self._data.get(key)

        if entry is None:
            node = self._lru.insert_front(key)
            self._data.put(key, RedisEntry(value, node))
            self.used_memory += new_size
        else:
            old_size = self._entry_size(key, entry.value)
            entry.value = value
            entry.expire_at = None
            self.used_memory += new_size - old_size
            self._lru.move_to_front(entry.lru_node)

        self._evict_to_limit()
        return "OK"

    def get(self, key: str) -> Optional[str]:
        """키의 값을 조회하고 성공한 경우 LRU 순서를 갱신한다."""
        self._purge_expired()
        entry = self._data.get(key)

        if entry is None:
            return None

        self._lru.move_to_front(entry.lru_node)
        return entry.value

    def delete(self, key: str) -> int:
        """키를 삭제하고 성공 여부를 정수로 반환한다."""
        self._purge_expired()
        return int(self._delete_key(key))

    def exists(self, key: str) -> int:
        """키의 존재 여부를 정수로 반환한다."""
        self._purge_expired()
        return int(self._data.contains(key))

    def dbsize(self) -> int:
        """만료되지 않은 키의 개수를 반환한다."""
        self._purge_expired()
        return self._data.size()

    def keys(self) -> Tuple[str, ...]:
        """만료되지 않은 전체 키를 반환한다."""
        self._purge_expired()
        return self._data.keys()

    def config_set_maxmemory(self, maxmemory: int) -> str:
        """최대 메모리 제한을 설정하고 필요한 경우 LRU 제거를 수행한다."""
        if maxmemory < 0:
            raise ValueError("ERR value is not an integer or out of range")

        self._purge_expired()
        self.maxmemory = maxmemory
        self._evict_to_limit()
        return "OK"

    def info_memory(self) -> Tuple[int, int, int]:
        """현재 메모리 사용량, 제한, 누적 LRU 제거 횟수를 반환한다."""
        self._purge_expired()
        return self.used_memory, self.maxmemory, self.evicted_keys

    def expire(self, key: str, seconds: int) -> int:
        """키의 만료 시간을 초 단위로 설정한다."""
        now = self._purge_expired()
        entry = self._data.get(key)

        if entry is None:
            return 0

        if seconds <= 0:
            self._delete_key(key)
            return 1

        expire_at = now + seconds * self._NS_PER_SECOND
        entry.expire_at = expire_at
        self._expiry_heap.push((expire_at, key))
        return 1

    def ttl(self, key: str) -> int:
        """키의 남은 만료 시간을 초 단위 정수로 반환한다."""
        now = self._purge_expired()
        entry = self._data.get(key)

        if entry is None:
            return -2

        if entry.expire_at is None:
            return -1

        return (entry.expire_at - now) // self._NS_PER_SECOND

    @staticmethod
    def _entry_size(key: str, value: str) -> int:
        """키와 값의 UTF-8 바이트 수를 반환한다."""
        return len(key.encode("utf-8")) + len(value.encode("utf-8"))

    def _delete_key(self, key: str) -> bool:
        """데이터, LRU, TTL 및 메모리 사용량을 함께 정리한다."""
        entry = self._data.remove(key)

        if entry is None:
            return False

        self._lru.remove_node(entry.lru_node)
        self.used_memory -= self._entry_size(key, entry.value)
        # 기존 힙 항목은 만료 시점에 지연 삭제한다.
        entry.expire_at = None
        return True

    def _purge_expired(self) -> int:
        """만료된 키를 정리하고 기준 시각을 나노초 단위로 반환한다."""
        now = time.monotonic_ns()

        while self._expiry_heap.size() > 0:
            item = self._expiry_heap.peek()
            if item is None or item[0] > now:
                break

            expire_at, key = item
            self._expiry_heap.pop()
            entry = self._data.get(key)

            # 삭제되거나 만료 시간이 변경된 키의 과거 항목은 무시한다.
            if entry is not None and entry.expire_at == expire_at:
                self._delete_key(key)

        return now

    def _evict_to_limit(self) -> None:
        """메모리 제한을 충족할 때까지 LRU 키를 제거한다."""
        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            node = self._lru.tail
            assert node is not None
            self._delete_key(node.data)
            self.evicted_keys += 1
