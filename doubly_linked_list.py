class Node:
    """한 리스트에 속한 데이터와 양쪽 이웃."""
    __slots__ = ("prev", "next", "data", "owner")

    def __init__(self, data):
        self.data = data
        self.prev = self.next = self.owner = None


class DoublyLinkedList:
    """양 끝에 더미 노드를 두어 빈 리스트도 같은 방식으로 연결한다."""
    def __init__(self):
        self.head, self.tail = Node(None), Node(None)
        self.head.next, self.tail.prev = self.tail, self.head

    def _before(self, right, node):
        left = right.prev
        node.prev, node.next, node.owner = left, right, self
        left.next = right.prev = node
        return node

    def insert_front(self, data):
        return self._before(self.head.next, Node(data))

    def insert_back(self, data):
        return self._before(self.tail, Node(data))

    def remove_node(self, node):
        """노드 참조를 받아 탐색 없이 분리한다."""
        if node.owner is not self:
            raise ValueError("foreign or detached node")
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = node.next = node.owner = None
        return node.data

    def remove_front(self):
        if self.head.next is not self.tail:
            return self.remove_node(self.head.next)

    def remove_back(self):
        if self.tail.prev is not self.head:
            return self.remove_node(self.tail.prev)

    def move_to_front(self, node):
        self.remove_node(node)
        return self._before(self.head.next, node)

    def __iter__(self):
        node = self.head.next
        while node is not self.tail:
            yield node
            node = node.next

    def transfer_front(self, node):
        """기존 리스트에서 노드를 분리해 이 리스트 맨 앞에 다시 연결한다."""
        if node.owner is None:
            raise ValueError("detached node")
        node.owner.remove_node(node)
        return self._before(self.head.next, node)
