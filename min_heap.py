class Handle:
    """힙 원소가 이동해도 현재 위치를 알려 주는 참조."""
    __slots__ = ("item", "index")

    def __init__(self, item, index):
        self.item, self.index = item, index


class MinHeap:
    """부모가 자식보다 크지 않은 완전 이진 트리."""
    def __init__(self):
        self._items = []

    def size(self):
        return len(self._items)

    def peek(self):
        return self._items[0].item if self._items else None

    def _swap(self, i, j):
        a = self._items
        a[i], a[j] = a[j], a[i]
        a[i].index, a[j].index = i, j

    def _heapify_up(self, i):
        while i:
            parent = (i - 1) // 2
            if self._items[parent].item <= self._items[i].item:
                break
            self._swap(parent, i)
            i = parent

    def _heapify_down(self, i):
        a = self._items
        while 2 * i + 1 < len(a):
            child = 2 * i + 1
            if child + 1 < len(a) and a[child + 1].item < a[child].item:
                child += 1
            if a[i].item <= a[child].item:
                break
            self._swap(i, child)
            i = child

    def push(self, item):
        handle = Handle(item, self.size())
        self._items.append(handle)
        self._heapify_up(handle.index)
        return handle

    def remove(self, handle):
        """마지막 원소로 빈자리를 채우고 한 방향으로 복구한다."""
        i = handle.index
        if not 0 <= i < self.size() or self._items[i] is not handle:
            raise ValueError("invalid handle")
        last = self._items.pop()
        handle.index = -1
        if i < self.size():
            self._items[i] = last
            last.index = i
            if i and last.item < self._items[(i - 1) // 2].item:
                self._heapify_up(i)
            else:
                self._heapify_down(i)
        return handle.item

    def pop(self):
        if self._items:
            return self.remove(self._items[0])
