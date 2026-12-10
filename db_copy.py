"""Create a verified SQLite copy without overwriting an existing database."""
import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def copy_database(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination)
    if not source.is_file():
        raise ValueError("Nguồn phải là tệp SQLite.")
    if destination.exists():
        raise FileExistsError("Đích đã tồn tại.")
    with tempfile.TemporaryDirectory(prefix=".bwd-copy-", dir=destination.parent) as work:
        pending = Path(work) / "snapshot.sqlite"
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader:
            with closing(sqlite3.connect(pending)) as writer:
                reader.backup(writer)
                if writer.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Bản sao SQLite không vượt qua integrity_check.")
                if writer.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise ValueError("Bản sao SQLite có tham chiếu không hợp lệ.")
        os.link(pending, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        copy_database(args.source, args.destination)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(str(error))
    print(f"Đã kiểm tra bản sao: {args.destination}")


if __name__ == "__main__":
    main()
