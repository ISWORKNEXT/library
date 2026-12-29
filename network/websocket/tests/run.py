"""Exercise both peers and a local TLS server. No external services."""

import asyncio
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile

import websockets

ORIGIN = "http://luma.invalid"
TEXT = "สวัสดี 🌙"
PACKAGE = Path(__file__).resolve().parents[1]


def certificate(root):
    cert = root / "server.pem"
    key = root / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", key, "-out", cert], stderr=subprocess.PIPE, check=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    return tls, cert


async def exercise(binary, tls, cert):
    async def run(*args, expected):
        proc = await asyncio.create_subprocess_exec(binary, *args, stdout=subprocess.PIPE,
                                                    env=dict(os.environ, G_DEBUG="fatal-warnings"))
        try:
            output, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            assert proc.returncode == 0 and output.decode().strip() == expected, (args, output, proc.returncode)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()

    for origin, expected in ((ORIGIN, "echo ok"), ("http://other.invalid", "rejected")):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = str(sock.getsockname()[1])
        await run("local", port, f"ws://127.0.0.1:{port}/echo", origin, expected=expected)

    received = []

    async def peer(ws):
        received.append(await ws.recv())
        await ws.send(payload)
        await ws.wait_closed()

    for payload, expected in (([TEXT[:2], TEXT[2:]], "echo ok"), ("x\0y", "invalid"),
                              (b"binary", "invalid"), ("x" * 4097, "")):
        async with websockets.serve(peer, "127.0.0.1", 0, ssl=tls, compression=None) as server:
            port = str(server.sockets[0].getsockname()[1])
            args = ["remote", port, f"wss://127.0.0.1:{port}/echo", ORIGIN]
            if not received:
                await run(*args, expected="rejected")
                assert not received
            await run(*args, cert, expected=expected)
    assert received == [TEXT] * 4
    print("PASS", binary.parent.name, "loopback, origin, TLS trust, fragments and invalid payloads")


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "src").mkdir()
    shutil.copy(PACKAGE / "tests/echo.lm", root / "src/main.lm")
    (root / "luma.toml").write_text('''[package]
name = "echo"
version = "0.1.0"
edition = "2026"

[dependencies.native]
libs = ["soup-3.0", "gio-2.0", "gobject-2.0", "glib-2.0"]
''')
    if "--catalog" in sys.argv:
        subprocess.run(["luma", "install", "websocket@0.1.0"], cwd=root, check=True)
        subprocess.run(["luma", "install", "--locked", "--offline"], cwd=root, check=True)
    else:
        subprocess.run(["luma", "install", "--path", PACKAGE], cwd=root, check=True)
    tls, cert = certificate(root)
    for mode, flags in (("debug", []), ("release", ["--release"])):
        subprocess.run(["luma", "build", *flags], cwd=root, check=True)
        asyncio.run(exercise(root / "build" / mode / "echo", tls, cert))
