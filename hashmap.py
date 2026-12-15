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

    def _insert(self, pair):
        i = my_hash(pair[0]) % len(self.buckets)
        if self.buckets[i] is None:
            self.buckets[i] = DoublyLinkedList()
        self.buckets[i].insert_front(pair)

    def put(self, key, value):
        node = self._find_node(key)
        if node:
            node.data = (key, value)
            return
        self._insert((key, value))
        self._size += 1
        if self._size * 4 > len(self.buckets) * 3:
            self._resize()

    def _resize(self):
        """용량이 바뀌면 인덱스를 다시 계산한다. 원소 수는 그대로다."""
        old = self.buckets
        self.buckets = [None] * (2 * len(old))
        for chain in old:
            if chain:
                for node in chain:
                    self._insert(node.data)

    def remove(self, key):
        node = self._find_node(key)
        if node:
            self._size -= 1
            return node.owner.remove_node(node)[1]

    def keys(self):
        return [node.data[0] for chain in self.buckets if chain for node in chain]
