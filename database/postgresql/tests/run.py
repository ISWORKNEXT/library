"""Install the local package and run both build modes against a private PostgreSQL cluster."""

from contextlib import contextmanager
import os
from pathlib import Path
import pwd
import resource
import shutil
import subprocess
import sys
import tempfile

PACKAGE = Path(__file__).resolve().parents[1]
EXAMPLE = PACKAGE.parents[1] / "examples/postgres-migration"


def run(cwd, *argv, env=None):
    return subprocess.check_output(argv, cwd=cwd, env=env, timeout=45, text=True).strip()


def executable(name):
    path = shutil.which(name)
    if path is None and shutil.which("pg_config"):
        path = Path(run(PACKAGE, "pg_config", "--bindir")) / name
    if not path or not Path(path).is_file():
        raise SystemExit(f"Install PostgreSQL and put {name} on PATH")
    return path


@contextmanager
def cluster(root):
    # Ignore inherited libpq settings. The server creates a private Unix
    # socket and does not open a TCP listener.
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGUSER=pwd.getpwuid(os.geteuid()).pw_name, PGHOST=str(root),
               PGPORT="5432", PGDATABASE="postgres", PGCONNECT_TIMEOUT="3",
               PGOPTIONS="-c statement_timeout=3000")
    data = root / "data"
    run(root, executable("initdb"), "-D", data, "--auth-local=peer", "--auth-host=reject",
        "--no-sync", "--locale=C", "--encoding=UTF8", env=env)
    ctl = executable("pg_ctl")
    # A short path without shell quoting in pg_ctl's options.
    options = f"-h '' -k {root} -F -c max_connections=12 -c shared_buffers=8MB"
    run(root, ctl, "-D", data, "-l", root / "pg.log", "-o", options, "-w", "start", env=env)
    try:
        yield env
    finally:
        run(root, ctl, "-D", data, "-w", "stop", "-m", "fast", env=env)


def check(app, env, flags):
    def query(sql):
        return run(app, executable("psql"), "-XAt", "-v", "ON_ERROR_STOP=1", "-c", sql, env=env)

    result = run(app, "luma", "run", *flags, env=env)
    assert result == "PostgreSQL checks passed", result
    assert query("SELECT count(*) FROM messages") == "2"
    assert query("SELECT body FROM messages WHERE id < 0") == "O'Neil 🌙 สวัสดี; this is a value"
    assert query("SELECT count(*) FROM information_schema.columns WHERE table_name='messages' AND column_name='unwanted'") == "0"
    for _ in range(2):
        result = run(EXAMPLE, "luma", "run", *flags, env=env)
        assert result == "Label schema version 1 installed", result
    assert query("SELECT version FROM luma_migrations") == "1"
    assert query("SELECT id, label, notes IS NULL FROM luma_labels") == "1|Inbox|t"
    query("DROP TABLE messages, luma_migrations, luma_labels")
    print("PASS", flags or "debug", "transaction, rollback, typed rows, migration and repeated errors")


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run PostgreSQL as an unprivileged user")
    # Detect leaked connection descriptors in the client.
    with tempfile.TemporaryDirectory(prefix="luma-pg-", dir="/tmp") as tmp:
        root = Path(tmp)
        run(root, "luma", "new", "consumer")
        app = root / "consumer"
        shutil.copyfile(PACKAGE / "tests/consumer.lm", app / "src/main.lm")
        with (app / "luma.toml").open("a") as manifest:
            manifest.write('\n[dependencies.native]\nlibs = ["pq"]\n')
        if "--catalog" in sys.argv:
            run(app, "luma", "install", "postgresql@0.1.0")
            run(app, "luma", "install", "--locked", "--offline")
        else:
            run(app, "luma", "install", "--path", PACKAGE)
        run(app, "luma", "check")
        with cluster(root) as local:
            soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
            if soft > 32:
                resource.setrlimit(resource.RLIMIT_NOFILE, (32, hard))
            for mode in ([], ["--release"]):
                check(app, local, mode)
