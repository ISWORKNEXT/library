# Luma libraries

Each directory with a library manifest is a separate package. Install the package you need from a local checkout with the [full Luma compiler](https://luma.mindhas403.dev/learn/get-started/).

| Package | What it does | Requirements |
| --- | --- | --- |
| [sqlite](database/sqlite/) | Reads one integer from a parameterized SQLite query | Experimental. Linux x86-64, Luma 0.10.7, a C linker and SQLite 3 |

## Try the SQLite example

On Ubuntu, install `build-essential`, `libsqlite3-dev` and `sqlite3`. With `luma` on your PATH, run these commands in a new directory.

```sh
git clone https://github.com/luma-lang/library.git
cd library/examples/player-count
sqlite3 players.db 'CREATE TABLE players(score INTEGER); INSERT INTO players VALUES (950), (1000), (1200);'
luma run -- players.db
```

The example prints `2`, the number of players with a score of at least 1,000. See [the source](examples/player-count/src/main.lm) and [its manifest](examples/player-count/luma.toml).

## Use a package in your project

With `library` and your project next to each other, run this from the project directory.

```sh
luma install --path ../library/database/sqlite
```

The installer records a path in your application's `luma.toml`. Changes in the checkout are visible on the next build. For SQLite, also [declare the native dependency](database/sqlite/#installation) in the application manifest.

## Contributing a package

Choose a directory such as `database/sqlite`. Give the package its own `luma.toml`, version, source, usage example and tests. State which platforms you tested and list any native dependencies. Keep native calls inside the package so callers can use ordinary Luma types.

To test the SQLite package on Linux x86-64, run `python3 database/sqlite/tests/run.py` from this directory. It installs the package into a temporary project, creates a database and checks debug and release builds.

[Package guide](https://luma.mindhas403.dev/learn/libraries/) · [Compiler](https://github.com/luma-lang/luma) · [MIT license](LICENSE)
