import unittest
from random import Random

from doubly_linked_list import DoublyLinkedList
from hashmap import HashMap, my_hash
from min_heap import MinHeap
from mini_redis import MiniRedis, SECOND


class Structures(unittest.TestCase):
    def test_links(self):
        seq = DoublyLinkedList()
        self.assertIsNone(seq.remove_back())
        a = seq.insert_front("a")
        b = seq.insert_back("b")
        seq.move_to_front(b)
        self.assertIs(seq.head.next, b)
        self.assertIs(a.prev, b)
        self.assertEqual(seq.remove_node(a), "a")
        self.assertEqual(seq.remove_front(), "b")
        self.assertIs(seq.tail.prev, seq.head)

    def test_collision_resize(self):
        h = HashMap()
        self.assertEqual(my_hash("a") % 8, my_hash("i") % 8)
        for k in "aibcde":
            h.put(k, k)
        h.put("a", "A")
        self.assertEqual(len(h.buckets), 8)
        h.put("f", "f")
        self.assertEqual(len(h.buckets), 16)
        self.assertEqual(h.size(), 7)
        self.assertEqual(h.remove("a"), "A")
        self.assertFalse(h.contains("a"))
        self.assertEqual(h.get("i"), "i")
        self.assertEqual(sorted(h.keys()), sorted("ibcdef"))

    def test_heap_handles(self):
        rng = Random(42)
        heap = MinHeap()
        handles = [heap.push((rng.randrange(30), str(i))) for i in range(500)]
        rng.shuffle(handles)
        for h in handles[:250]:
            self.assertEqual(heap.remove(h), h.item)
        expected = sorted(h.item for h in handles[250:])
        self.assertEqual(heap.peek(), expected[0])
        self.assertEqual([heap.pop() for _ in expected], expected)
        self.assertIsNone(heap.pop())


class Commands(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.db = MiniRedis(lambda: self.now)
        self.run_cmd = self.db.execute

    def check(self, *pairs):
        for line, expected in pairs:
            self.assertEqual(self.run_cmd(line), expected, line)

    def test_strings(self):
        self.check(("KEYS", "(empty array)"), ('set 한 "a b"', "OK"),
                   ("GET 한", '"a b"'), ("KEYS", '1. "한"'),
                   ("INFO memory", "used_memory:6\nmaxmemory:0\nevicted_keys:0"),
                   ("EXISTS 한", "(integer) 1"), ("DEL 한", "(integer) 1"),
                   ("DEL 한", "(integer) 0"), ("DBSIZE", "(integer) 0"),
                   ('SET a ""', "OK"), ("GET a", '""'), ("quit", None), ("exit", None))

    def test_lru(self):
        for line in ("CONFIG SET maxmemory 4", "SET a 1", "SET b 2", "GET a",
                     "EXISTS b", "EXPIRE b 5", "TTL b", "SET c 3"):
            self.run_cmd(line)
        self.check(("GET b", "(nil)"), ("GET a", '"1"'),
                   ("INFO memory", "used_memory:4\nmaxmemory:4\nevicted_keys:1"),
                   ("SET d 123", "OK"), ("DBSIZE", "(integer) 1"),
                   ("CONFIG SET maxmemory 1", "OK"), ("DBSIZE", "(integer) 0"),
                   ("INFO memory", "used_memory:0\nmaxmemory:1\nevicted_keys:4"),
                   ("CONFIG SET maxmemory 0", "OK"), ("SET d 123", "OK"))
        self.assertEqual(self.db.heap.size(), 0)

    def test_expiration(self):
        self.check(("EXPIRE k 5", "(integer) 0"), ("SET k v", "OK"),
                   ("TTL k", "(integer) -1"), ("EXPIRE k 1", "(integer) 1"),
                   ("EXPIRE k 3", "(integer) 1"))
        self.now = SECOND + 1
        self.check(("TTL k", "(integer) 1"), ("GET k", '"v"'))
        self.now = 3 * SECOND
        self.check(("GET k", "(nil)"), ("TTL k", "(integer) -2"),
                   ("INFO memory", "used_memory:0\nmaxmemory:0\nevicted_keys:0"))
        self.assertIs(self.db.lru.head.next, self.db.lru.tail)

    def test_overwrite_delete(self):
        for action in ("DEL k", "EXPIRE k 0", "EXPIRE k -1", "SET k new"):
            self.run_cmd("SET k old")
            self.run_cmd("EXPIRE k 1")
            self.run_cmd(action)
            self.assertEqual(self.db.heap.size(), 0)
            self.assertEqual(self.db.store.size(), int(action.startswith("SET")))
        self.now = SECOND
        self.check(("TTL k", "(integer) -1"), ("GET k", '"new"'))

    def test_expire_before_eviction(self):
        for line in ("CONFIG SET maxmemory 4", "SET a 1", "SET b 2", "EXPIRE b 1"):
            self.run_cmd(line)
        self.now = SECOND
        self.check(("SET c 3", "OK"), ("GET a", '"1"'), ("EXISTS b", "(integer) 0"))
        self.assertEqual(self.db.evicted_keys, 0)

    def test_errors(self):
        err = "(error) ERR value is not an integer or out of range"
        self.check(("HELLO", "(error) ERR unknown command 'HELLO'"),
                   ("GET", "(error) ERR wrong number of arguments for 'GET' command"),
                   ("CONFIG SET maxmemory -1", err), ("CONFIG SET maxmemory abc", err),
                   ("EXPIRE a 9223372036854775808", err), ("EXPIRE a 1_0", err),
                   ('SET a "x', "(error) ERR syntax error"),
                   ("CONFIG SET maxmemory 2", "OK"), ("SET a b", "OK"),
                   ("EXPIRE a 4", "(integer) 1"),
                   ("SET a bb", "(error) OOM command not allowed when used_memory > 'maxmemory'"),
                   ("TTL a", "(integer) 4"), ("GET a", '"b"'))


class RehashTests(unittest.TestCase):
    def test_reuse_collision_nodes(self):
        h = HashMap()
        for key in "aiqxyz":
            h.put(key, key)
        a, i, q = (h._find_node(k) for k in "aiq")
        old = a.owner
        self.assertIs(i.owner, old)
        self.assertIs(q.owner, old)
        h.put("a", "updated")
        self.assertIs(h._find_node("a"), a)
        h.put("b", "trigger")
        self.assertEqual(h.size(), 7)
        self.assertEqual(h.get("a"), "updated")
        self.assertIs(old.head.next, old.tail)
        for key, node, index in (("a", a, 1), ("i", i, 9), ("q", q, 1)):
            self.assertIs(h._find_node(key), node)
            self.assertIs(node.owner, h.buckets[index])
            self.assertIs(node.prev.next, node)
            self.assertIs(node.next.prev, node)

    def test_rehash_preserves_lru_and_timer(self):
        db = MiniRedis(lambda: 0)
        db.execute("SET i value")
        db.execute("EXPIRE i 3")
        entry = db.store.get("i")
        timer, lru = entry.timer, entry.lru_node
        for k in "aqxyzb":
            db.execute("SET " + k + " v")
        self.assertIs(db.store.get("i"), entry)
        self.assertIs(entry.timer, timer)
        self.assertIs(db.lru.tail.prev, lru)
        self.assertEqual(db.execute("TTL i"), "(integer) 3")
