"""Compare JSON strings and nested values with Python in a fresh Luma project."""
import argparse
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

PACKAGE = Path(__file__).resolve().parents[1]


def cases(exe):
    def run(*args):
        return subprocess.check_output([exe, *args], timeout=5)

    assert run() == b"json passed\n"
    for value in ["", " ", "{}", "[]", "0", "1", "-0", "1.2e+03", "[[]]", "false", "null"]:
        assert run(value).strip() == (b"true" if value.strip() else b"false"), value
    for bad in ["1.", ".1", "01", "-01", "+3", "-", "1e", "1e-", "NaN", "true1",
                "false null", "[", "[3,]", "[1 1]", "{1:0}", '{"a":}', '{"a":1,}',
                '"a\nb"', '"\\q"', '"\\u0000"', '"\\ud800"', '"\\uDE00"', '"\\udc00\\ud800"',
                '"\\udfff\\u0030"', '"\\u00gg"', '"\\u1"', b'"\xc0\x80"', b'"\xed\xa0\x80"',
                b'"\xf4\x90\x80\x80"', b'"\xe0\x80\xaf"', b'"\xff"', b'"\xf0\x90"']:
        assert run(bad) == b"false\n", bad
    for depth in [64, 65, 1024]:
        value = "[" * depth + "1" + "]" * depth
        assert run(value) == (b"true\n" if depth == 64 else b"false\n")
    randomizer = random.Random(42)
    alphabet = ''.join(chr(i) for i in range(1, 128)) + "ไทยé日本🌙🪐𐀀\U0010ffff"
    for size in [0, 1, 32, 257, 2048]:
        text = "".join(randomizer.choices(alphabet, k=size))
        assert json.loads(run(text, "quote")) == text
        for ascii_only in (True, False):
            encoded = json.dumps(text, ensure_ascii=ascii_only)
            assert run(encoded, "decode") == text.encode()
            data = json.dumps({text: [None, 1.25e-10, False, {text: text}]}, ensure_ascii=ascii_only)
            assert run(data) == b"true\n"
            assert run(data[:-1]) == b"false\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        app = root / "consumer"

        def luma(*params):
            subprocess.run(["luma", *params], cwd=app, check=True, timeout=30)

        subprocess.run(["luma", "new", "consumer"], cwd=root, check=True, timeout=20)
        shutil.copyfile(PACKAGE / "tests/consumer.lm", app / "src/main.lm")
        if args.catalog:
            import tomllib

            catalog = PACKAGE.parents[1] / "catalog/json.toml"
            releases = tomllib.loads(catalog.read_text())
            version = releases["latest"]
            luma("install", "json")
            lock = (app / "luma.lock").read_bytes()
            assert releases[version]["rev"].encode() in lock
            luma("install", f"json@{version}")
            assert (app / "luma.lock").read_bytes() == lock
            (app / ".luma").rename(root / "original-cache")
            luma("install", "--locked")
            luma("install", "--locked", "--offline")
        else:
            luma("install", "--path", str(PACKAGE))
        for profile in ("debug", "release"):
            luma("build", *(["--release"] if profile == "release" else []))
            cases(app / "build" / profile / "consumer")
            print(profile, "JSON passed")
        if not args.catalog or version != "0.1.0":
            shutil.copyfile(PACKAGE / "tests/buffers.lm", app / "src/main.lm")
            for flags in ([], ["--release"]):
                output = subprocess.check_output(["luma", "run", *flags], cwd=app, timeout=30)
                assert output.strip() == b"buffers passed"
            print("JSON byte buffers passed")


if __name__ == "__main__":
    main()
