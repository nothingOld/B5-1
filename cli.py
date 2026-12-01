"""Mini Redis 명령어 입력 및 결과 출력을 위한 CLI 구현."""

import json
import shlex
from typing import List

from mini_redis import MiniRedis


_INTEGER_ERROR = "ERR value is not an integer or out of range"


def _validate_args(args: List[str], expected: int) -> None:
    """명령어의 인자 개수를 검증한다."""
    if len(args) != expected:
        raise ValueError(
            f"ERR wrong number of arguments for '{args[0].upper()}' command"
        )


def _parse_integer(value: str) -> int:
    """문자열을 정수로 변환하고 잘못된 입력을 검증한다."""
    digits = value[1:] if value.startswith(("+", "-")) else value

    if not digits.isascii() or not digits.isdecimal():
        raise ValueError(_INTEGER_ERROR)

    try:
        return int(value)
    except ValueError as error:
        raise ValueError(_INTEGER_ERROR) from error


def _execute_command(redis: MiniRedis, args: List[str]) -> str:
    """명령어를 실행하고 Redis 스타일의 결과를 반환한다."""
    command = args[0].upper()

    if command == "SET":
        _validate_args(args, 3)
        return redis.set(args[1], args[2])

    if command == "GET":
        _validate_args(args, 2)
        value = redis.get(args[1])

        if value is None:
            return "(nil)"

        return json.dumps(value, ensure_ascii=False)

    if command == "DEL":
        _validate_args(args, 2)
        return f"(integer) {redis.delete(args[1])}"

    if command == "EXISTS":
        _validate_args(args, 2)
        return f"(integer) {redis.exists(args[1])}"

    if command == "DBSIZE":
        _validate_args(args, 1)
        return f"(integer) {redis.dbsize()}"

    if command == "KEYS":
        _validate_args(args, 1)
        keys = redis.keys()

        if not keys:
            return "(empty array)"

        return "\n".join(
            f"{index}. {json.dumps(key, ensure_ascii=False)}"
            for index, key in enumerate(keys, start=1)
        )

    if command == "CONFIG":
        _validate_args(args, 4)

        if args[1].upper() != "SET" or args[2].lower() != "maxmemory":
            raise ValueError("ERR syntax error")

        maxmemory = _parse_integer(args[3])
        return redis.config_set_maxmemory(maxmemory)

    if command == "INFO":
        _validate_args(args, 2)

        if args[1].lower() != "memory":
            raise ValueError("ERR syntax error")

        used, limit, evicted = redis.info_memory()

        return (
            f"used_memory:{used}\n"
            f"maxmemory:{limit}\n"
            f"evicted_keys:{evicted}"
        )

    if command == "EXPIRE":
        _validate_args(args, 3)
        seconds = _parse_integer(args[2])
        return f"(integer) {redis.expire(args[1], seconds)}"

    if command == "TTL":
        _validate_args(args, 2)
        return f"(integer) {redis.ttl(args[1])}"

    raise ValueError(f"ERR unknown command '{args[0]}'")


def main() -> None:
    """사용자 입력을 반복해서 처리하는 REPL을 실행한다."""
    redis = MiniRedis()

    while True:
        try:
            line = input("mini-redis> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break

        try:
            args = shlex.split(line)
        except ValueError:
            print("(error) ERR syntax error")
            continue

        if not args:
            continue

        try:
            if args[0].upper() in ("EXIT", "QUIT"):
                _validate_args(args, 1)
                break

            result = _execute_command(redis, args)
            print(result)

        except (ValueError, MemoryError) as error:
            print(f"(error) {error}")


if __name__ == "__main__":
    main()
