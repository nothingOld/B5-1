"""이중 연결 리스트 자료구조 구현."""

from typing import Any, Optional


class Node:
    """데이터와 이전·다음 노드의 참조를 저장하는 노드."""

    def __init__(self, data: Any) -> None:
        self.data = data
        self.prev: Optional['Node'] = None
        self.next: Optional['Node'] = None


class DoublyLinkedList:
    """양방향 연결을 지원하는 이중 연결 리스트."""

    def __init__(self) -> None:
        self.head: Optional[Node] = None
        self.tail: Optional[Node] = None

    def insert_front(self, data: Any) -> Node:
        """맨 앞에 새 노드를 삽입하고 해당 노드를 반환한다."""
        node = Node(data)
        self._insert_front_node(node)
        return node

    def insert_back(self, data: Any) -> Node:
        """맨 뒤에 새 노드를 삽입하고 해당 노드를 반환한다."""
        node = Node(data)
        node.prev = self.tail

        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node

        self.tail = node
        return node

    def remove_front(self) -> Any:
        """맨 앞 노드를 삭제하고 데이터를 반환한다. 비어 있으면 None."""
        if self.head is None:
            return None

        return self.remove_node(self.head)

    def remove_back(self) -> Any:
        """맨 뒤 노드를 삭제하고 데이터를 반환한다. 비어 있으면 None."""
        if self.tail is None:
            return None

        return self.remove_node(self.tail)

    def remove_node(self, node: Node) -> Any:
        """현재 리스트에 속한 노드를 삭제하고 데이터를 반환한다."""
        if node.prev is None:
            self.head = node.next
        else:
            node.prev.next = node.next

        if node.next is None:
            self.tail = node.prev
        else:
            node.next.prev = node.prev

        node.prev = None
        node.next = None

        return node.data

    def move_to_front(self, node: Node) -> None:
        """현재 리스트에 속한 노드를 맨 앞으로 이동한다."""
        if node is self.head:
            return

        self.remove_node(node)
        self._insert_front_node(node)

    def _insert_front_node(self, node: Node) -> None:
        """연결되지 않은 기존 노드를 맨 앞에 연결한다."""
        node.prev = None
        node.next = self.head

        if self.head is None:
            self.tail = node
        else:
            self.head.prev = node

        self.head = node
