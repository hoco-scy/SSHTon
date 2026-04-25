from __future__ import annotations

from sshton.app import run


def main() -> None:
    code = run()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
