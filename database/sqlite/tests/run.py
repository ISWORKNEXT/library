"""Install the SQLite package in a fresh app and test against a real database."""
import argparse
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import tempfile

PACKAGE = Path(__file__).resolve().parents[1]
EXAMPLE = PACKAGE.parents[1] / "examples" / "player-count"


def luma(cwd, *args):
    return subprocess.check_output(["luma", *args], cwd=cwd, text=True, timeout=30).strip()


def writes(app, root):
    shutil.copyfile(PACKAGE / "tests/write.lm", app / "src/main.lm")
    luma(app, "check")
    for mode in ([], ["--release"]):
        db = root / ("release.db" if mode else "debug.db")
        with sqlite3.connect(db) as blocking:
            blocking.execute("BEGIN EXCLUSIVE")
            assert luma(app, "run", *mode, "--", db, "busy") == ""
        blocking.close()
        assert luma(app, "run", *mode, "--", db) == "sqlite writes passed"
        with sqlite3.connect(db) as conn:
            assert conn.execute("SELECT * FROM entries").fetchall() == [
                (-4999999999, "O'Neil 🌙 สวัสดี; DROP TABLE entries;", None)
            ]
            assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        conn.close()
        print("transaction", "release" if mode else "debug", "passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--catalog", action="store_true", help="install by name and exact version")
    mode.add_argument("--git", action="store_true", help="install from HEAD and verify the lock")
    args = parser.parse_args()
    # Repeated queries should close their database handles even on error.
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft > 64:
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, hard))

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = root / "test scores.db"
        missing = root / "missing.db"
        conn = sqlite3.connect(db)
        try:
            conn.executescript("""
                CREATE TABLE roster(score INTEGER, name TEXT, optional TEXT);
                INSERT INTO roster VALUES (0, 'สวัสดี 🌙', NULL), (42, 'O''Neil', 'ok'),
                                          (7000000000, '', NULL);
                CREATE TABLE players(score INTEGER);
                INSERT INTO players VALUES (999), (1000), (1500);
            """)
        finally:
            conn.close()
        before = db.read_bytes()

        luma(root, "new", "consumer")
        app = root / "consumer"
        shutil.copyfile(PACKAGE / "tests/query.lm", app / "src/main.lm")
        with (app / "luma.toml").open("a") as manifest:
            manifest.write('\n[dependencies.native]\nlibs = ["sqlite3"]\n')
        if args.catalog:
            import tomllib

            catalog = PACKAGE.parents[1] / "catalog/sqlite.toml"
            releases = tomllib.loads(catalog.read_text())
            version = releases["latest"]
            luma(app, "install", "sqlite")
            pins = (app / "luma.lock").read_bytes()
            assert releases[version]["rev"].encode() in pins
            luma(app, "install", f"sqlite@{version}")
            assert pins == (app / "luma.lock").read_bytes()
        elif args.git:
            repo = PACKAGE.parents[1]
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            luma(app, "install", "--git", repo.as_uri(), "--rev", commit,
                 "--subdir", PACKAGE.relative_to(repo).as_posix())
            assert commit in (app / "luma.lock").read_text()
        else:
            luma(app, "install", "--path", str(PACKAGE))
        if args.git or args.catalog:
            (app / ".luma").rename(root / "original-cache")
            luma(app, "install", "--locked")
            luma(app, "install", "--locked", "--offline")
        luma(app, "check")
        for mode in ([], ["--release"]):
            out = luma(app, "run", *mode, "--", db, missing)
            assert out == "sqlite checks passed", out
            count = luma(EXAMPLE, "run", *mode, "--", db)
            assert count == "2", count
            assert not missing.exists() and db.read_bytes() == before
            print("release" if mode else "debug", "passed")
        # The catalog points at the previous release until publication.
        if not args.catalog or version != "0.1.0":
            writes(app, root)
        if not args.catalog or version == "0.3.0":
            shutil.copyfile(PACKAGE / "tests/rows.lm", app / "src/main.lm")
            for flags in ([], ["--release"]):
                assert luma(app, "run", *flags, "--", db) == "typed rows passed"
                assert db.read_bytes() == before
                print("typed rows", flags or "debug", "passed")


if __name__ == "__main__":
    main()
