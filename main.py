from mini_redis import MiniRedis


def main():
    """대화형 입력과 파일 입력을 같은 경로로 실행한다."""
    db = MiniRedis()
    while True:
        try:
            line = input("mini-redis> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        result = db.execute(line)
        if result is None:
            break
        if result:
            print(result)


if __name__ == "__main__":
    main()
