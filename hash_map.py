"""체이닝 방식의 해시맵 자료구조 구현."""

from typing import Any, Iterator, Optional, Tuple
from doubly_linked_list import DoublyLinkedList, Node


class HashEntry:
    """해시맵에 저장되는 키와 값."""

    def __init__(self, key: str, value: Any) -> None:
        self.key = key
        self.value = value


class HashMap:
    """체이닝 및 버킷 확장을 지원하는 해시맵."""

    _INITIAL_CAPACITY = 8
    _LOAD_FACTOR = 0.75

    def __init__(self) -> None:
        self._buckets = [None] * self._INITIAL_CAPACITY
        self._size = 0

    def put(self, key: str, value: Any) -> None:
        """키와 값을 저장하고 기존 키가 있으면 값을 갱신한다."""
        node = self._find_node(key)

        if node is not None:
            node.data.value = value
            return

        self._insert_entry(HashEntry(key, value))
        self._size += 1

        if self._size / len(self._buckets) > self._LOAD_FACTOR:
            self._resize()

    def get(self, key: str) -> Any:
        """키에 해당하는 값을 반환한다. 키가 없으면 None을 반환한다."""
        node = self._find_node(key)

        if node is None:
            return None

        return node.data.value

    def remove(self, key: str) -> Any:
        """키를 삭제하고 기존 값을 반환한다. 키가 없으면 None이다."""
        index = self._hash(key)
        bucket = self._buckets[index]
        node = self._find_node(key)

        if node is None:
            return None

        entry = bucket.remove_node(node)
        self._size -= 1

        if bucket.head is None:
            self._buckets[index] = None

        return entry.value

    def contains(self, key: str) -> bool:
        """키의 존재 여부를 반환한다."""
        return self._find_node(key) is not None

    def keys(self) -> Tuple[str, ...]:
        """저장된 전체 키를 튜플로 반환한다."""
        return tuple(entry.key for entry in self._iter_entries())

    def size(self) -> int:
        """현재 저장된 키의 개수를 반환한다."""
        return self._size

    def _hash(self, key: str) -> int:
        """문자의 정수 값을 이용해 버킷 인덱스를 계산한다."""
        hash_value = 0
        capacity = len(self._buckets)

        for character in key:
            hash_value = (
                hash_value * 31 + ord(character)
            ) % capacity

        return hash_value

    def _find_node(self, key: str) -> Optional[Node]:
        """해당 키를 저장하고 있는 노드를 탐색한다."""
        bucket = self._buckets[self._hash(key)]

        if bucket is None:
            return None

        node = bucket.head

        while node is not None:
            if node.data.key == key:
                return node

            node = node.next

        return None

    def _insert_entry(self, entry: HashEntry) -> None:
        """엔트리를 해당 버킷의 연결 리스트에 삽입한다."""
        index = self._hash(entry.key)
        bucket = self._buckets[index]

        if bucket is None:
            bucket = DoublyLinkedList()
            self._buckets[index] = bucket

        bucket.insert_back(entry)

    def _iter_entries(self) -> Iterator[HashEntry]:
        """전체 버킷을 순회하며 저장된 엔트리를 반환한다."""
        for bucket in self._buckets:
            if bucket is None:
                continue

            node = bucket.head

            while node is not None:
                yield node.data
                node = node.next

    def _resize(self) -> None:
        """버킷 용량을 2배로 확장하고 기존 데이터를 재해싱한다."""
        old_buckets = self._buckets
        new_capacity = len(old_buckets) * 2

        self._buckets = [None] * new_capacity

        for bucket in old_buckets:
            if bucket is None:
                continue

            node = bucket.head

            while node is not None:
                self._insert_entry(node.data)
                node = node.next
