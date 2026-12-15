import json
import re
import shlex
import time

from doubly_linked_list import DoublyLinkedList
from hashmap import HashMap
from min_heap import MinHeap

INTEGER_ERROR = "(error) ERR value is not an integer or out of range"
OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"
SECOND = 1_000_000_000
COMMANDS = (("SET", 2), ("GET", 1), ("DEL", 1), ("EXISTS", 1),
            ("KEYS", 0), ("DBSIZE", 0), ("CONFIG", 3), ("INFO", 1),
            ("EXPIRE", 2), ("TTL", 1), ("QUIT", 0), ("EXIT", 0))


def integer(n):
    return f"(integer) {int(n)}"


def quote(s):
    return json.dumps(s, ensure_ascii=False)


def parse_number(s):
    """부호 있는 64비트 십진수만 허용한다."""
    if re.fullmatch(r"[+-]?[0-9]+", s):
        digits = s.lstrip("+-").lstrip("0") or "0"
        if len(digits) <= 19:
            n = int(digits) * (-1 if s.startswith("-") else 1)
            if -(2**63) <= n < 2**63:
                return n


class Entry:
    """하나의 키가 소유하는 값, 바이트 수, 두 자료구조의 참조."""
    __slots__ = ("value", "weight", "lru_node", "timer")

    def __init__(self, value, weight, node):
        self.value, self.weight = value, weight
        self.lru_node, self.timer = node, None


class MiniRedis:
    """명령이 시작될 때 시각을 한 번 읽고 만료된 데이터를 먼저 정리한다."""
    def __init__(self, clock=time.monotonic_ns):
        self.clock = clock
        self.store = HashMap()
        self.lru = DoublyLinkedList()
        self.heap = MinHeap()
        self.used_memory = self.maxmemory = self.evicted_keys = 0

    def _cancel(self, entry):
        if entry.timer:
            self.heap.remove(entry.timer)
            entry.timer = None

    def _delete(self, key):
        """DEL, 만료, 교체, 용량 퇴출의 공통 정리 경로."""
        entry = self.store.remove(key)
        if entry is None:
            return False
        self._cancel(entry)
        self.lru.remove_node(entry.lru_node)
        self.used_memory -= entry.weight
        return True

    def _purge(self, now):
        while self.heap.size() and self.heap.peek()[0] <= now:
            self._delete(self.heap.peek()[1])

    def _evict(self):
        while self.maxmemory and self.used_memory > self.maxmemory:
            self._delete(self.lru.tail.prev.data)
            self.evicted_keys += 1

    def _write(self, key, value):
        weight = len(key.encode("utf-8")) + len(value.encode("utf-8"))
        # 실패한 덮어쓰기가 기존 값과 TTL까지 지우지 않도록 먼저 검사한다.
        if self.maxmemory and weight > self.maxmemory:
            return OOM
        self._delete(key)
        entry = Entry(value, weight, self.lru.insert_front(key))
        self.store.put(key, entry)
        self.used_memory += weight
        self._evict()
        return "OK"

    def execute(self, line):
        """결과 문자열을 반환한다. 종료 요청은 None으로 구별한다."""
        try:
            parts = shlex.split(line)
        except ValueError:
            return "(error) ERR syntax error"
        if not parts:
            return ""
        cmd, args = parts[0].upper(), parts[1:]
        for name, count in COMMANDS:
            if cmd == name:
                if len(args) != count:
                    return f"(error) ERR wrong number of arguments for '{parts[0]}' command"
                break
        else:
            return f"(error) ERR unknown command '{parts[0]}'"

        if cmd in ("EXIT", "QUIT"):
            return None
        now = self.clock()
        self._purge(now)
        if cmd == "CONFIG":
            if args[0].upper() != "SET" or args[1].lower() != "maxmemory":
                return "(error) ERR syntax error"
            limit = parse_number(args[2])
            if limit is None or limit < 0:
                return INTEGER_ERROR
            self.maxmemory = limit
            self._evict()
            return "OK"
        if cmd == "INFO":
            if args[0].lower() != "memory":
                return "(error) ERR syntax error"
            return (f"used_memory:{self.used_memory}\nmaxmemory:{self.maxmemory}"
                    f"\nevicted_keys:{self.evicted_keys}")
        if cmd == "DBSIZE":
            return integer(self.store.size())
        if cmd == "KEYS":
            return "\n".join(f"{i}. {quote(k)}" for i, k in
                             enumerate(self.store.keys(), 1)) or "(empty array)"
        key = args[0]
        if cmd == "SET":
            return self._write(key, args[1])
        if cmd == "DEL":
            return integer(self._delete(key))
        entry = self.store.get(key)
        if cmd == "GET":
            if entry is None:
                return "(nil)"
            result = quote(entry.value)
            self.lru.move_to_front(entry.lru_node)
            return result
        if cmd == "EXISTS":
            return integer(entry is not None)
        if cmd == "EXPIRE":
            seconds = parse_number(args[1])
            if seconds is None:
                return INTEGER_ERROR
            if entry is None:
                return integer(0)
            if seconds <= 0:
                self._delete(key)
            else:
                self._cancel(entry)
                entry.timer = self.heap.push((now + seconds * SECOND, key))
            return integer(1)
        if cmd == "TTL":
            if entry is None:
                return integer(-2)
            if entry.timer is None:
                return integer(-1)
            return integer((entry.timer.item[0] - now) // SECOND)
