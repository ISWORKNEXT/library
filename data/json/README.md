# JSON for Luma

Read JSON values and quote UTF-8 strings with Luma 0.10.11 or later.
The package has no native dependencies. Tests run on Linux x86-64.
The consumer example also runs on Linux ARM64 under QEMU.

```sh
luma install json@0.2.0
```

## Read a message

```ts
import * as json from "json";

function message(doc: str): Result<str, i64> {
    const raw = json.get(doc, "text")?;
    return json.asString(raw);
}

const doc = "{\"text\":" + json.quote("Hello, \"world\" 🌙") + "}";
switch (message(doc)) {
    case ok(text): println(text);
    case err(code): println(code);
}
```

This prints `Hello, "world" 🌙`. Use `quote` for both keys and string values
when assembling JSON from trusted punctuation and external text.

| Function | Result |
| --- | --- |
| `valid(doc)` | True for one complete value in the supported subset |
| `get(doc, key)` | Raw value at a decoded object key |
| `at(doc, index)` | Raw value at a zero-based array position |
| `asString(raw)` | Decoded text, including Unicode surrogate pairs |
| `asInt(raw)` | Signed 64-bit integer |
| `asBool(raw)` | Boolean |
| `quote(text)` | Quoted and escaped JSON string |

The accessors return a Luma `Result`. Code `-1` means invalid input,
a type mismatch or a number outside the integer range. Code `-2` means
missing key or index. Code `-3` means more than one key matched, including
equivalent escaped spellings. A JSON null comes back as the raw token
`"null"`. Fractions and exponents also stay available as raw tokens.

For frequent native callbacks, use `readString(doc, key, bytes)` with a
mutable `Vec<u8>`. It clears the vector, decodes a string member into it
and returns `ok(byteCount)` or an error with an empty vector. The bytes
have no trailing NUL. Use `appendQuoted(bytes, text)` to append a quoted
value to a vector without clearing its existing contents. These two
functions avoid creating a new Luma string for each field.

Each lookup checks the entire input and scans for the requested value.
Use this API for small documents and bound the input size in your application.
The parser accepts up to 64 nested containers. It rejects malformed UTF-8,
unpaired surrogates and `\u0000` because Luma uses NUL-terminated strings.

Run `python3 data/json/tests/run.py` at the repository root to compare the
debug and release builds with Python's JSON implementation.
