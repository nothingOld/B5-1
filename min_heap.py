"""TTL 만료 시간 관리를 위한 최소 힙 자료구조 구현."""

from typing import List, Optional, Tuple


HeapItem = Tuple[float, str]


class MinHeap:
    """배열 기반의 최소 힙 자료구조."""

    _INITIAL_CAPACITY = 8
    _EMPTY_ITEM: HeapItem = (0.0, "")

    def __init__(self) -> None:
        self._items: List[HeapItem] = (
            [self._EMPTY_ITEM] * self._INITIAL_CAPACITY
        )
        self._size = 0

    def push(self, item: HeapItem) -> None:
        """새로운 요소를 삽입하고 최소 힙 조건을 유지한다."""
        if self._size == len(self._items):
            self._resize()

        index = self._size
        self._items[index] = item
        self._size += 1

        self._heapify_up(index)

    def pop(self) -> Optional[HeapItem]:
        """가장 작은 요소를 삭제하고 반환한다."""
        if self._size == 0:
            return None

        root = self._items[0]
        self._size -= 1

        if self._size > 0:
            self._items[0] = self._items[self._size]

        self._items[self._size] = self._EMPTY_ITEM

        if self._size > 0:
            self._heapify_down(0)

        return root

    def peek(self) -> Optional[HeapItem]:
        """가장 작은 요소를 삭제하지 않고 반환한다."""
        if self._size == 0:
            return None

        return self._items[0]

    def size(self) -> int:
        """현재 저장된 요소의 개수를 반환한다."""
        return self._size

    def _heapify_up(self, index: int) -> None:
        """삽입된 요소를 부모와 비교하며 위로 이동시킨다."""
        while index > 0:
            parent = (index - 1) // 2

            if self._items[parent] <= self._items[index]:
                break

            self._items[parent], self._items[index] = (
                self._items[index],
                self._items[parent],
            )

            index = parent

    def _heapify_down(self, index: int) -> None:
        """현재 요소를 자식과 비교하며 아래로 이동시킨다."""
        while True:
            left = index * 2 + 1
            right = index * 2 + 2
            smallest = index

            if (
                left < self._size
                and self._items[left] < self._items[smallest]
            ):
                smallest = left

            if (
                right < self._size
                and self._items[right] < self._items[smallest]
            ):
                smallest = right

            if smallest == index:
                break

            self._items[index], self._items[smallest] = (
                self._items[smallest],
                self._items[index],
            )

            index = smallest

    def _resize(self) -> None:
        """내부 저장 배열의 용량을 2배로 확장한다."""
        new_capacity = len(self._items) * 2
        new_items = [self._EMPTY_ITEM] * new_capacity

        for index in range(self._size):
            new_items[index] = self._items[index]

        self._items = new_items
