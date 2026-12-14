#!/usr/bin/env python3
"""Record proxied vLLM requests and serve the local dashboard on port 8001."""

import datetime
import http.client
import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlsplit

ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(
    0,
    str(ROOT),
)
from src import Config, Server

server: Server = Config().server
DB: Path = ROOT / "traffic.sqlite3"

PAGE: str = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>vLLM API traffic</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body {
    font:16px system-ui; background:#10151e; color:#e5eaf3; margin:0; padding:28px
}
h1 { margin:0 0 8px }
p { color:#aebad0 }
code { color:#a4cffb }
main {
    display:grid; grid-template-columns:minmax(260px,1fr) minmax(0,2fr);
    gap:24px; margin-top:24px
}
button {
    display:block; width:100%; text-align:left; background:#1c2635;
    color:inherit; border:1px solid #35455c; border-radius:8px;
    padding:14px; margin-bottom:8px; cursor:pointer
}
button:hover { border-color:#83bfff }
pre {
    white-space:pre-wrap; overflow-wrap:anywhere; background:#182130;
    padding:18px; border-radius:8px; font-size:13px
}
h2 { font-size:18px }
#status { color:#9dc8ab }
@media(max-width:750px) { main { grid-template-columns:1fr } }
</style>
<h1>vLLM API traffic</h1>
<p>Requests sent through <code>http://localhost:8001/v1</code> appear here.
Direct requests to vLLM bypass this recorder.</p>
<p id="status">Connecting…</p>
<main>
    <section id="list"></section>
    <section>
        <h2 id="title">Select a request</h2>
        <h2>Request body</h2>
        <pre id="request">No request selected.</pre>
        <h2>Response body</h2>
        <pre id="response">No response selected.</pre>
    </section>
</main>
<script>
let selected = null;
function pretty(s) {
    try { return JSON.stringify(JSON.parse(s), null, 2) }
    catch { return s || '(empty)' }
}
async function detail(id) {
    selected = id;
    const r = await fetch('/_traffic/' + id);
    if (!r.ok) throw Error('Cannot load request');
    const v = await r.json();
    document.getElementById('title').textContent =
        '#' + v.id + ' · ' + v.method + ' ' + v.path + ' · ' +
        (v.status || 'pending') + ' · ' + v.state + ' · ' +
        (v.elapsed || 0).toFixed(2) + 's';
    document.getElementById('request').textContent = pretty(v.request);
    document.getElementById('response').textContent = pretty(v.response)
}
async function refresh() {
    try {
        const r = await fetch('/_traffic');
        if (!r.ok) throw Error('Cannot load traffic');
        const rows = await r.json();
        document.getElementById('status').textContent =
            'Live · latest ' + rows.length + ' requests · refreshes every second';
        const list = document.getElementById('list');
        list.replaceChildren();
        for (const v of rows) {
            const b = document.createElement('button');
            b.textContent = '#' + v.id + ' · ' + (v.status || 'pending') +
                ' · ' + v.method + ' ' + v.path + '\n' + v.started + ' · ' + v.state;
            b.onclick = () => detail(v.id).catch(showError);
            list.append(b)
        }
        if (selected !== null) await detail(selected);
        else if (rows.length) await detail(rows[0].id)
    } catch (e) {
        showError(e)
    } finally {
        setTimeout(refresh, 1000)
    }
}
function showError(e) {
    document.getElementById('status').textContent = 'Connection error: ' + e.message
}
refresh();
</script>
</html>"""

HOP_HEADERS: set[str] = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "content-length",
}


def query(
    sql: str,
    args: tuple[object, ...] = (),
    one: bool = False,
) -> list[dict[str, object]] | dict[str, object] | int | None:
    """Execute a statement against the traffic database.

    Parameters
    ----------
    sql : str
        SQL statement with placeholders for bound values.
    args : tuple of object
        Values to bind to the statement.
    one : bool
        Return only the first matching row for a read.

    Returns
    -------
    list of dict, dict, int or None
        Matching rows, a single row or None for a missing record, or the
        last inserted row ID for a write.
    """
    with sqlite3.connect(
        DB,
        timeout=10,
    ) as db:
        db.row_factory = sqlite3.Row
        cur = db.execute(
            sql,
            args,
        )
        if cur.description:
            rows = [dict(row) for row in cur.fetchall()]
            return (rows[0] if rows else None) if one else rows
        return cur.lastrowid


class Handler(BaseHTTPRequestHandler):
    """Serve dashboard views and forward API calls to the configured server."""

    protocol_version: str = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        """Suppress the default HTTP server access log.

        Parameters
        ----------
        format : str
            Unused message template supplied by the HTTP server.
        *args : object
            Unused values for the template.
        """

    def send_body(
        self, status: int, body: bytes, kind: str = "application/json"
    ) -> None:
        """Send a response with a known length and disable caching.

        Parameters
        ----------
        status : int
            HTTP status code.
        body : bytes
            Encoded response body.
        kind : str
            HTTP content type.
        """
        self.send_response(status)
        self.send_header(
            "Content-Type",
            kind,
        )
        self.send_header(
            "Content-Length",
            str(len(body)),
        )
        self.send_header(
            "Cache-Control",
            "no-store",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self) -> None:
        """Serve the dashboard or a traffic record, or forward an API request."""
        path = urlsplit(self.path).path
        if path == "/":
            return self.send_body(
                200,
                PAGE.encode(),
                "text/html; charset=utf-8",
            )
        if path == "/_traffic":
            rows = query(
                "SELECT id,started,method,path,status,elapsed,state "
                "FROM traffic ORDER BY id DESC LIMIT 100"
            )
            return self.send_body(
                200,
                json.dumps(rows).encode(),
            )
        if path.startswith("/_traffic/"):
            try:
                record_id = int(path.split("/")[-1])
                row = query(
                    "SELECT * FROM traffic WHERE id=?",
                    (record_id,),
                    one=True,
                )
            except ValueError:
                row = None
            return self.send_body(
                200 if row else 404,
                json.dumps(row).encode(),
            )
        self.proxy()

    def forward_headers(self, upstream: http.client.HTTPResponse) -> None:
        """Forward the response headers and select chunked transfer encoding.

        Parameters
        ----------
        upstream : HTTPResponse
            Response received from the vLLM server.
        """
        self.send_response(upstream.status)
        connection = upstream.getheader("Connection") or ""
        blocked = HOP_HEADERS | {name.strip().lower() for name in connection.split(",")}
        for name, value in upstream.getheaders():
            if name.lower() not in blocked:
                self.send_header(
                    name,
                    value,
                )
        self.send_header(
            "Transfer-Encoding",
            "chunked",
        )
        self.end_headers()

    def proxy(self) -> None:
        """Forward a request and record the response even if the stream ends early."""
        if not urlsplit(self.path).path.startswith("/v1/"):
            return self.send_body(
                404,
                b'{"error":"Use / for the dashboard or /v1/ for the API"}',
            )
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self.send_body(
                411,
                b'{"error":"Content-Length required"}',
            )
        try:
            length = int(
                self.headers.get(
                    "Content-Length",
                    "0",
                )
            )
            if length < 0:
                raise ValueError()
        except ValueError:
            self.close_connection = True
            return self.send_body(
                400,
                b'{"error":"Invalid Content-Length"}',
            )
        body = self.rfile.read(length)
        start = time.monotonic()
        record_id = query(
            "INSERT INTO traffic(started,method,path,request,response,state) "
            "VALUES(?,?,?,?,?,?)",
            (
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
                self.command,
                self.path,
                body.decode(
                    "utf-8",
                    "replace",
                ),
                "",
                "running",
            ),
        )
        if not isinstance(
            record_id,
            int,
        ):
            raise RuntimeError("The traffic insert did not return a record ID.")
        conn = http.client.HTTPConnection(
            server.client_host,
            server.port,
            timeout=600,
        )
        parts: list[bytes] = []
        status = None
        sent_headers = False
        state = "interrupted"
        try:
            connection = self.headers.get("Connection") or ""
            blocked = (
                HOP_HEADERS
                | {"host"}
                | {name.strip().lower() for name in connection.split(",")}
            )
            headers = {
                name: value
                for name, value in self.headers.items()
                if name.lower() not in blocked
            }
            conn.request(
                self.command,
                self.path,
                body=body,
                headers=headers,
            )
            upstream = conn.getresponse()
            status = upstream.status
            query(
                "UPDATE traffic SET status=? WHERE id=?",
                (status, record_id),
            )
            self.forward_headers(upstream)
            sent_headers = True
            self.stream_response(
                upstream,
                record_id,
                start,
                parts,
            )
            state = "complete"
        except (OSError, http.client.HTTPException) as exc:
            state = "error: " + str(exc)
            self.close_connection = True
            if not sent_headers:
                status = 502
                payload = json.dumps({"error": str(exc)}).encode()
                parts.append(payload)
                try:
                    self.send_body(
                        status,
                        payload,
                    )
                except OSError:
                    pass
        finally:
            conn.close()
            query(
                "UPDATE traffic SET status=?,response=?,elapsed=?,state=? "
                "WHERE id=?",
                (
                    status,
                    b"".join(parts).decode(
                        "utf-8",
                        "replace",
                    ),
                    time.monotonic() - start,
                    state,
                    record_id,
                ),
            )

    def stream_response(
        self,
        upstream: http.client.HTTPResponse,
        record_id: int,
        start: float,
        parts: list[bytes],
    ) -> None:
        """Relay chunks as they arrive and periodically save partial output.

        Parameters
        ----------
        upstream : HTTPResponse
            Open response from vLLM.
        record_id : int
            Identifier of the request in SQLite.
        start : float
            Request start time in monotonic seconds.
        parts : list of bytes
            Buffer that retains received chunks if the client disconnects.
        """
        last_save = start
        while True:
            chunk = upstream.read1(65536)
            if not chunk:
                break
            parts.append(chunk)
            self.wfile.write(("%x\r\n" % len(chunk)).encode() + chunk + b"\r\n")
            self.wfile.flush()
            if time.monotonic() - last_save >= 0.5:
                query(
                    "UPDATE traffic SET response=?,elapsed=? WHERE id=?",
                    (
                        b"".join(parts).decode(
                            "utf-8",
                            "replace",
                        ),
                        time.monotonic() - start,
                        record_id,
                    ),
                )
                last_save = time.monotonic()
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    do_POST: ClassVar[Callable[["Handler"], None]] = proxy
    do_PUT: ClassVar[Callable[["Handler"], None]] = proxy
    do_DELETE: ClassVar[Callable[["Handler"], None]] = proxy
    do_PATCH: ClassVar[Callable[["Handler"], None]] = proxy


def main() -> None:
    """Initialise the traffic database and serve the loopback dashboard."""
    if server.port == 8001:
        raise SystemExit(
            "The traffic viewer needs port 8001. Choose another vLLM port."
        )
    os.umask(0o077)
    with sqlite3.connect(DB) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""
            CREATE TABLE IF NOT EXISTS traffic (
                id INTEGER PRIMARY KEY,
                started TEXT,
                method TEXT,
                path TEXT,
                request TEXT,
                status INTEGER,
                response TEXT,
                elapsed REAL,
                state TEXT
            )
            """)
    query("UPDATE traffic SET state='interrupted by restart' WHERE state='running'")
    print(
        "Traffic dashboard and API proxy: http://127.0.0.1:8001",
        flush=True,
    )
    ThreadingHTTPServer(
        ("127.0.0.1", 8001),
        Handler,
    ).serve_forever()


if __name__ == "__main__":
    main()
