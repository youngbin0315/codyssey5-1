from doubly_linked_list import DoublyLinkedList


def my_hash(key):
    """UTF-8 바이트 순서를 반영하는 32비트 다항 해시."""
    h = 0
    for byte in key.encode("utf-8"):
        h = (h * 131 + byte) & 0xffffffff
    return h ^ (h >> 16)


class HashMap:
    """비어 있지 않은 버킷에만 체인을 만든다."""
    def __init__(self):
        self.buckets = [None] * 8
        self._size = 0

    def size(self):
        return self._size

    def _find_node(self, key):
        chain = self.buckets[my_hash(key) % len(self.buckets)]
        if chain:
            for node in chain:
                if node.data[0] == key:
                    return node

    def contains(self, key):
        return self._find_node(key) is not None

    def get(self, key):
        node = self._find_node(key)
        return node.data[1] if node else None

    def _chain_for(self, key):
        i = my_hash(key) % len(self.buckets)
        if self.buckets[i] is None:
            self.buckets[i] = DoublyLinkedList()
        return self.buckets[i]

    def put(self, key, value):
        node = self._find_node(key)
        if node:
            node.data = (key, value)
            return
        self._chain_for(key).insert_front((key, value))
        self._size += 1
        if self._size * 4 > len(self.buckets) * 3:
            self._resize()

    def _resize(self):
        """기존 체인 노드를 새 버킷으로 옮긴다. 원소 수는 그대로다."""
        old = self.buckets
        self.buckets = [None] * (2 * len(old))
        for chain in old:
            if chain:
                # 이동 시 next가 바뀌므로 매번 옛 체인의 첫 노드를 읽는다.
                while chain.head.next is not chain.tail:
                    node = chain.head.next
                    self._chain_for(node.data[0]).transfer_front(node)

    def remove(self, key):
        node = self._find_node(key)
        if node:
            self._size -= 1
            return node.owner.remove_node(node)[1]

    def keys(self):
        return [node.data[0] for chain in self.buckets if chain for node in chain]
