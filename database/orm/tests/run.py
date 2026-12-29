"""Exercise generated records against PostgreSQL on a private Unix socket."""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PACKAGE = Path(__file__).resolve().parents[1]
EXAMPLE = PACKAGE.parents[1] / "examples/orm-tasks"
GENERATOR = PACKAGE / "generate.py"
TESTS = PACKAGE / "tests"
# Share the PostgreSQL driver's cluster setup and cleanup.
spec = importlib.util.spec_from_file_location("pg_tests", PACKAGE.parent / "postgresql/tests/run.py")
pg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pg)


def fails(cwd, *cmd, env=None):
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=45, text=True)
    assert result.returncode != 0, cmd
    return result.stdout + result.stderr


def prepare(root):
    pg.run(root, "luma", "new", "consumer")
    app = root / "consumer"
    with (app / "luma.toml").open("a") as manifest:
        manifest.write('\n[dependencies.native]\nlibs = ["pq"]\n')
    if "--catalog" in sys.argv:
        pg.run(app, "luma", "install", "orm@0.1.0")
        pg.run(app, "luma", "install", "--locked", "--offline")
    else:
        pg.run(app, "luma", "install", "--path", PACKAGE)
        pg.run(app, "luma", "install")
    pg.run(app, sys.executable, GENERATOR, TESTS / "models.toml", "src/models.lm")
    pg.run(EXAMPLE, sys.executable, GENERATOR, "models.toml", "src/models.lm", "--check")
    data = (TESTS / "models.toml").read_text()
    for token, replacement in [('type = "str"', 'type = "float"'), ('"number"', '"note"'),
                               ('"BillingEntry"', '"bad.name"'), ('"group"', '"invoice_id"'),
                               ('"group"', '"bad column"'), ('Invoice', 'badName'),
                               ('Label', 'Result'), ('title =', 'return =')]:
        assert token in data
        (app / "bad.toml").write_text(data.replace(token, replacement, 1))
        assert "error:" in fails(app, sys.executable, GENERATOR, "bad.toml", "src/models.lm")
    pg.run(app, sys.executable, GENERATOR, TESTS / "models.toml", "src/models.lm", "--check")
    assert "separate output" in fails(app, sys.executable, GENERATOR, "bad.toml", "bad.toml")
    # Wrong field types fail at compile time, before any database is opened.
    main = app / "src/main.lm"
    main.write_text('import * as models from "./models";\nfunction main() {\n'
                    '    let item = models.newInvoice(1);\n    item.amount = "not an integer";\n}\n')
    diagnostic = fails(app, "luma", "check")
    assert "E0401" in diagnostic, diagnostic
    shutil.copyfile(TESTS / "consumer.lm", main)
    pg.run(app, "luma", "check")
    pg.run(EXAMPLE, "luma", "install")
    pg.run(EXAMPLE, "luma", "check")
    print("PASS generated models, invalid mappings and compile-time type check")
    return app


def check(app, env, flags):
    def sql(command):
        return pg.run(app, pg.executable("psql"), "-XAt", "-v", "ON_ERROR_STOP=1", "-c", command, env=env)

    columns = ", ".join(f"c{i} bigint NOT NULL" for i in range(63))
    sql('CREATE TABLE "BillingEntry"(invoice_id bigint PRIMARY KEY, cents integer NOT NULL '
        'CHECK(cents >= 0), "group" text NOT NULL, owner varchar(80) NOT NULL);'
        'CREATE TABLE labels(id bigint PRIMARY KEY, title text NOT NULL);'
        'CREATE TABLE bad_data(id bigint, value text);'
        "INSERT INTO bad_data VALUES (1, NULL), (2, 'a'), (2, 'b');"
        f'CREATE TABLE wide(id bigint PRIMARY KEY, {columns})')
    assert pg.run(app, "luma", "run", *flags, env=env) == "ORM checks passed"
    assert sql('SELECT invoice_id, "group", cents, owner FROM "BillingEntry"') == (
        "-5000000000|O'Neil 🌙 สวัสดี; this is text|1800|Lin")
    assert sql("SELECT count(*) FROM labels") == "0"
    assert sql("SELECT id, c62 FROM wide") == "71|62"

    sql((EXAMPLE / "schema.sql").read_text())
    cmd = ["luma", "run", *flags, "--"]
    pg.run(EXAMPLE, *cmd, "add", "42", "Read the docs", "2", env=env)
    assert pg.run(EXAMPLE, *cmd, "get", "42", env=env) == "Read the docs\n2"
    pg.run(EXAMPLE, *cmd, "update", "42", "Edit O'Neil's notes 🌙", "4", env=env)
    assert sql("SELECT task_id, title, rank FROM luma_tasks") == "42|Edit O'Neil's notes 🌙|4"
    assert "Use add" in fails(EXAMPLE, *cmd, "update", "42", "bad rank", "6", env=env)
    pg.run(EXAMPLE, *cmd, "delete", "42", env=env)
    assert "Task not found" in fails(EXAMPLE, *cmd, "get", "42", env=env)
    assert sql("SELECT count(*) FROM luma_tasks") == "0"
    sql('DROP TABLE "BillingEntry", labels, bad_data, wide, luma_tasks')
    print("PASS", flags or "debug", "typed CRUD, bound values, row failures, limits and task CLI")


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run PostgreSQL as an unprivileged user")
    with tempfile.TemporaryDirectory(prefix="luma-orm-", dir="/tmp") as directory:
        root = Path(directory)
        app = prepare(root)
        with pg.cluster(root) as local:
            for mode in ([], ["--release"]):
                check(app, local, mode)
