# Typed records for PostgreSQL

The optional `orm` package maps Luma records to existing tables. Define
the fields once in TOML. [The generator](generate.py) writes a Luma
struct, a constructor and four functions per model. [The runtime](src/main.lm)
builds SQL from validated column names and binds values through
[postgresql 0.1.0](../postgresql/). The application can also use the
runtime directly to read or write selected fields.

Start with the [task CLI](../../examples/orm-tasks/). It uses the
checked-in [Task module](../../examples/orm-tasks/src/models.lm), so you
can build it without Python.

## Add a model

Use the full Luma compiler 0.10.11 or later on Linux x86-64 with Git,
a C linker and the libpq development files. Python 3.11 or newer is
needed only to regenerate modules or run the integration tests.

Install the package in a Luma project, then verify that the lockfile
and cached dependencies are enough to install it offline.

```sh
luma install orm@0.1.0
luma install --locked --offline
```

To work on the package from a sibling checkout named `library`, use

```sh
luma install --path ../library/database/orm
luma install
```

The first command records the local package. The second restores the
PostgreSQL driver at the commit pinned in [luma.toml](luma.toml).
Declare the native dependency in the application's `luma.toml`.

```toml
[dependencies.native]
libs = ["pq"]
```

Save this mapping as `models.toml`. The database already needs a table
with the columns shown in [schema.sql](../../examples/orm-tasks/schema.sql).

```toml
[Task]
table = "luma_tasks"
key = "id"

[Task.fields]
id = { type = "i64", column = "task_id" }
title = { type = "str" }
priority = { type = "i64", column = "rank" }
```

Generate a module and commit it alongside the mapping. Use `--check`
in CI to detect stale output.

```sh
python3 ../library/database/orm/generate.py models.toml src/models.lm
python3 ../library/database/orm/generate.py models.toml src/models.lm --check
luma check
```

The following function creates a task, reads it, changes its priority
and removes it. Each call commits separately. The empty connection
string uses libpq's normal environment settings.

```ts
import * as models from "./models";

function example(): Result<i64, i64> {
    let task = models.newTask(42);
    task.title = "Review the migration";
    task.priority = 2;
    const added = models.insertTask("", task)?;
    let saved = models.findTask("", 42)?;
    saved.priority = 4;
    const updated = models.updateTask("", saved)?;
    return models.deleteTask("", 42);
}
```

A constructor takes the key and initializes other fields to zero or
empty text. Set each field before inserting. A generated update sends
all non-key fields. For example, changing a title on a newly constructed
record and updating it would also send a priority of zero.

Use a separate top-level section for each record type. A model name
begins with an uppercase ASCII letter. Field names begin with lowercase
letters and must be valid Luma identifiers. Give a field a `column`
when the database uses another name. The [test mapping](tests/models.toml)
shows two models, a key declared after another field, a mixed-case
table and a column named `group`.

## Project selected fields

For a partial update, supply the key first and add only the columns
to change. The same mapping works for a lookup. A successful
`orm.find` replaces the values in the row. A failed lookup leaves
the row unchanged.

```ts
import * as orm from "orm";

function changePriority(id: i64, priority: i64): Result<i64, i64> {
    let row = orm.key("task_id", id);
    orm.integer(row, "rank", priority);
    const changed = orm.update("", "luma_tasks", row)?;
    const found = orm.find("", "luma_tasks", row)?;
    return ok(row[1].number);
}
```

Use `orm.text(row, column, value)` for a string and read the corresponding
`.text` field. The runtime also offers `orm.insert(options, table, row)`
and `orm.remove(options, table, keyColumn, id)`.

## Limits and errors

- Map one application-supplied integer primary key and 1–63 additional
  non-null fields. Use `i64` for PostgreSQL smallint, integer or bigint,
  and `str` for text or varchar. PostgreSQL enforces destination ranges.
- The table must enforce key uniqueness. Use table and column names from
  your application. The runtime accepts ASCII identifiers of 1–63 bytes,
  beginning with a letter or underscore, and quotes them exactly. Choose
  the schema with the connection's search path. Qualified names and SQL
  fragments are rejected.
- A write returning `ok(1)` means one statement committed. Updating or
  deleting a missing key can also return `ok(1)`. The driver has no
  affected-row count. Reads and writes use separate connections and
  can race with other writers. Use the PostgreSQL driver's transaction
  API for grouped writes.
- There is no schema migration, relationship loading, connection pool,
  generated key retrieval, nullable field support or change tracking.
  Each call blocks while libpq talks to the server.

| Code | Meaning |
| --- | --- |
| -10 | Invalid table, column, duplicate field or field count |
| -11 | The key was absent during a lookup |
| -1 through -8 | [Driver errors](../postgresql/README.md), including -3 for a type mismatch or NULL, -4 for a failed statement, -5 for an unconfirmed commit and -7 for multiple matches |

## Test the package

Install PostgreSQL server and client tools, then run the following
as an unprivileged user from the library checkout.

```sh
python3 database/orm/tests/run.py
```

The tests start a temporary PostgreSQL cluster on a private Unix socket.
Debug and release builds cover generated records, wrong field types,
bound UTF-8 values, a failed constraint, missing keys, partial updates,
duplicate results and the 64-parameter limit. The suite runs the task
CLI and uses psql to check the resulting tables independently.
