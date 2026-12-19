"""Điểm vào gọi được từ mọi thư mục. Không cần cd và không cần PYTHONPATH."""

from personal_harness.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
