# SQLite for Luma

This experimental package reads one integer from an existing SQLite database. The wrapper is written in Luma and calls the system SQLite library through its C API. It runs on Linux x86-64 with the full Luma compiler, version 0.10.7 or later.

## Installation

Install a C linker and SQLite development files. On Ubuntu, the packages are `build-essential` and `libsqlite3-dev`. With Git and the full Luma 0.10.9 compiler, run this in your application directory.

```sh
luma install sqlite
```

To select this exact release, use `luma install sqlite@0.1.0`. Commit `luma.toml` and `luma.lock` so teammates can restore it with `luma install --locked`.

With Luma 0.10.8, use the full commit ID instead.

```sh
luma install --git https://github.com/luma-lang/library.git --rev 4b167561fbef10313610298bd8af7e87c1a8d232 --subdir database/sqlite
```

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

The statement must return one row with one SQLite INTEGER column. The package rejects extra statements and allows only whitespace after the terminating semicolon. It has no connection pool, write API or object mapping.

## Errors

`queryInt(path: str, sql: str, value: i64)` returns `Result<i64, i64>`. Positive errors are [SQLite result codes](https://www.sqlite.org/rescode.html). The wrapper uses four negative codes.

| Code | Meaning |
| --- | --- |
| `-1` | Expected a single read-only statement with one parameter slot |
| `-2` | The query returned no rows |
| `-3` | The row did not contain exactly one integer |
| `-4` | The query returned more than one row |

See the [player count application](../../examples/player-count/) for a complete project.
