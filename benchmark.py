"""10만 키 실험. CLI 파싱과 출력 문자열 생성 포함, 화면 출력 제외."""
from time import perf_counter
from mini_redis import MiniRedis


def run(n=100000):
    db = MiniRedis()
    for command in ("SET user:{} x", "GET user:{}"):
        start = perf_counter()
        for i in range(n):
            db.execute(command.format(i))
        print(command, round(perf_counter() - start, 4), "s")
    start = perf_counter()
    result = db.execute("KEYS")
    print("KEYS", round(perf_counter() - start, 4), "s")
    print("KEYS UTF-8 bytes (LF, no trailing newline)", len(result.encode("utf-8")))
    assert result.count("\n") + 1 == db.store.size() == n
    buckets = db.store.buckets
    lengths = [sum(1 for _ in chain) if chain else 0 for chain in buckets]
    print("capacity, empty, single, longest", len(lengths),
          lengths.count(0), lengths.count(1), max(lengths))


if __name__ == "__main__":
    run()
