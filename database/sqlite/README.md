# SQLite for Luma

Read typed rows, query a single integer or commit a batch of parameterized statements in one transaction. The wrapper is written in Luma and calls the system SQLite library through its C API. It runs on Linux x86-64 with the full Luma compiler, version 0.10.7 or later.

## Installation

Install a C linker and SQLite development files. On Ubuntu, the packages are `build-essential` and `libsqlite3-dev`. With Git and the full Luma 0.10.9 compiler, run this in your application directory.

```sh
luma install sqlite
```

To select this exact release, use `luma install sqlite@0.3.0`. Commit `luma.toml` and `luma.lock` so teammates can restore it with `luma install --locked`.

With Luma 0.10.8, take the full commit ID for your release from the [catalog](../../catalog/sqlite.toml) and use `luma install --git https://github.com/luma-lang/library.git --rev COMMIT --subdir database/sqlite`.

For an editable install or Luma 0.10.7, use a local `library` checkout next to your application instead.

```sh
luma install --path ../library/database/sqlite
```

Add SQLite to your application's `luma.toml`. If the table already exists, add `"sqlite3"` to its library list.

```toml
[dependencies.native]
libs = ["sqlite3"]
```

## Query an integer

```ts
import { queryInt } from "sqlite";

const result = queryInt("players.db", "SELECT count(*) FROM players WHERE score >= ?1", 1000);
switch (result) {
    case ok(count): println(count);
    case err(code): println(`Query failed (${code})`);
}
```

Each call opens the database read-only, prepares one statement, binds a signed 64-bit integer, reads the result and closes the connection. Use SQL written by the application and bind the value with `?1`. Keep the database path and SQL under application control. SQLite can still run functions and access other files on a read-only connection.

The statement must return one row with one SQLite INTEGER column. The package rejects extra statements and allows only whitespace after the terminating semicolon.

## Write a transaction

Build the batch in execution order. Add each statement followed by its
values. Run the example in a directory where you can create `notes.db`.

```ts
import { batch, statement, bindInt, bindText, bindNull, transaction } from "sqlite";

let writes = batch();
statement(writes, "CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT)");
statement(writes, "INSERT INTO notes VALUES(?1, ?2, ?3)");
bindInt(writes, 7);
bindText(writes, "Lin's book");
bindNull(writes);
switch (transaction("notes.db", writes)) {
    case ok(n): println(n);
    case err(code): println(code);
}
```

The first run prints `2`, the number of committed statements. The next
run reports a primary key conflict. Use application-defined SQL and bind
external values. Parameter slots start at 1 in each statement. A repeated
`?1` shares one slot. SQLite copies text on bind. Use `writes.clear()`
before reusing the vector for different operations.

The wrapper opens or creates the database, obtains the write lock with
`BEGIN IMMEDIATE`, then prepares, binds and finalizes one statement at a
time. It commits once. A failure closes the connection and discards the
uncommitted changes. A busy database can return code 5 immediately.
Statements returning rows, including `RETURNING`, are unsupported.
The wrapper reserves transaction control, savepoints, `PRAGMA`,
`ATTACH` and `DETACH`. Use a database and SQL that you trust.

## Read typed rows

Build a batch with one read-only statement and its parameters. Pass a row
limit and a reusable result vector. Row and column indices start at zero.

```ts
import * as sql from "sqlite";

function names(path: str): Result<i64, i64> {
    let q = sql.batch();
    sql.statement(q, "SELECT name, score FROM players WHERE score >= ?1 ORDER BY score DESC LIMIT 10");
    sql.bindInt(q, 1000);
    let results = sql.rows();
    const count = sql.queryRows(path, q, 10, results)?;
    for (const i of 0..count) {
        const name = sql.textAt(results, i, 0)?;
        const score = sql.intAt(results, i, 1)?;
        println(name + " " + score.toString());
    }
    return ok(count);
}
```

Use `isNull(results, row, column)` before reading a nullable column.
The wrapper copies text before advancing the SQLite cursor. An empty
result returns `ok(0)`. Each call clears the previous rows and leaves
no partial rows after an error. Use SQL `LIMIT` to choose a page size.
Exceeding the caller's limit, 100,000 cells or 4 MiB of text fails the query.
The wrapper supports SQLite INTEGER, TEXT without embedded NULs and NULL.
Use trusted SQL and bind external values just as you would for writes.

## Errors

`queryInt(path: str, sql: str, value: i64)` returns `Result<i64, i64>`. Positive errors are [SQLite result codes](https://www.sqlite.org/rescode.html). The wrapper also reports the following negative codes.

| Code | Meaning |
| --- | --- |
| `-1` | Expected one SQL statement or a read-only scalar query with one parameter slot |
| `-2` | The query returned no rows |
| `-3` | Unexpected SQLite type, embedded NUL or invalid scalar result |
| `-4` | The query returned more than one row |
| `-5` | A transaction statement returns columns |
| `-6` | Empty batch or missing, misplaced or extra parameters |
| `-7` | Invalid row limit or result too large |
| `-8` | Missing row or column |

See the [player count application](../../examples/player-count/) for a complete project.
