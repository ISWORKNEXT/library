# Task list in PostgreSQL

This CLI stores tasks in a PostgreSQL table using the optional
[ORM package](../../database/orm/). The [mapping](models.toml) gives
the Luma fields `id` and `priority` the database names `task_id` and
`rank`. The [CLI](src/main.lm) uses typed records from
[the generated module](src/models.lm).

Use Linux x86-64, full Luma 0.10.11 or later, Git, a C linker, libpq
development files and psql. Choose an empty development database you
control. Adjust the socket directory and database name for your own
PostgreSQL installation. From the library checkout, run

```sh
cd examples/orm-tasks
export PGHOST=/var/run/postgresql
export PGDATABASE=luma_demo
export PGCONNECT_TIMEOUT=3
export PGOPTIONS='-c statement_timeout=3000'
luma install
psql -X -v ON_ERROR_STOP=1 -f schema.sql
luma run -- add 42 "Read the docs" 2
luma run -- get 42
luma run -- update 42 "Check the new example" 4
luma run -- get 42
luma run -- delete 42
```

Create the table once. Priorities run from 1 to 5. A lookup prints
the title and priority on separate lines. A missing ID prints
`Task not found` and exits with status 1. Update and delete commit
a statement even when the ID is absent.

After editing `models.toml`, use Python 3.11 or later to regenerate the
Luma module. Update the database schema separately.

```sh
python3 ../../database/orm/generate.py models.toml src/models.lm
luma check
```
