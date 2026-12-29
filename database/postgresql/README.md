# PostgreSQL for Luma

Version 0.1.0 calls libpq through Luma's C interface. It supports
parameterized reads, transactional writes and schema changes on Linux
x86-64. Use the full Luma compiler 0.10.11 or later, a C linker and
the libpq development files (`build-essential libpq-dev` on Ubuntu).

## Run the example

Pick an empty development database that you control. Set the PostgreSQL
connection settings in your environment. The following example uses a
local Unix socket. Adjust the directory for your installation.

```sh
export PGHOST=/var/run/postgresql
export PGDATABASE=luma_demo
export PGCONNECT_TIMEOUT=3
export PGOPTIONS='-c statement_timeout=3000'
cd examples/postgres-migration
luma run
```

The [migration](../../examples/postgres-migration/src/main.lm) creates
two tables, adds a column, seeds the first label and records version 1
in one transaction. Running it again preserves the existing label.
The example demonstrates a repeatable migration. It does not coordinate
multiple concurrent migration runners.

## Use the package

From your project run `luma install postgresql@0.1.0`. To test a local
checkout use `luma install --path ../library/database/postgresql`. Add the native
library to the application's `luma.toml`.

```toml
[dependencies.native]
libs = ["pq"]
```

The empty options string in this example uses libpq's normal connection
settings. Keep credentials out of source files and command lines.

```ts
import * as pg from "postgresql";

function lookup(id: i64): Result<str, i64> {
    let q = pg.batch();
    pg.statement(q, "SELECT label FROM luma_labels WHERE id = $1");
    pg.bindInt(q, id);
    let data = pg.rows();
    const count = pg.queryRows("", q, 1, data)?;
    if (count == 0) { return ok(""); }
    return pg.textAt(data, 0, 0);
}
```

Supply application-owned SQL. Bind data with `bindInt`, `bindText` and
`bindNull` in placeholder order. Empty text and SQL NULL remain distinct.
Each statement starts at `$1` and accepts up to 64 parameters. libpq sends
text values and PostgreSQL infers parameter types. Use explicit casts such
as `$1::bigint` where the type would be ambiguous.

- `transaction(options, batch)` commits the complete batch and returns
  its statement count. Use one SQL command per `statement` call, starting
  with CREATE, ALTER, DROP, TRUNCATE, INSERT, UPDATE or DELETE. Skip
  leading whitespace and comments. A failed statement or a result set
  from RETURNING aborts the transaction.
- `queryRows(options, batch, limit, rows)` runs one SELECT in a read-only
  transaction. Access cells by zero-based row and column using `intAt`
  for smallint, integer or bigint, `textAt` for text or varchar and
  `isNull` for SQL NULL. Result strings are copied before libpq releases
  each row. A failed query leaves the output vector empty.

One operation opens and closes one connection. Calls block while waiting
for the server. Use appropriate connection and statement timeouts.
The driver reads one row at a time and accepts up to the caller's row
limit, 100,000 cells and 4 MiB of non-NULL field data. A single large row
can still occupy more memory in libpq. Bound column sizes and row counts
in SQL when handling large datasets.

| Error | Meaning |
| --- | --- |
| -1 | Connection or UTF-8 setup failed |
| -2 | Unsupported SQL command |
| -3 | Unsupported field type, NULL in a typed access or invalid integer |
| -4 | Query failed, unexpected result or connection interrupted |
| -5 | Commit could not be confirmed. Check the database before retrying. |
| -6 | Malformed batch or too many parameters |
| -7 | Invalid limit or result too large |
| -8 | Cell outside the result |

## Integration tests

Install PostgreSQL server and client tools. From the repository root,
run `python3 database/postgresql/tests/run.py` as an unprivileged user.
The runner creates a temporary cluster with a private Unix socket,
ignores inherited PostgreSQL settings and disables TCP listeners. Both
debug and release builds exercise rollback, typed values, malformed
batches, limits and repeated migrations. An independent psql connection
checks the committed data and schema.
