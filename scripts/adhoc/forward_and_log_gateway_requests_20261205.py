"""Forward Claude Code's requests to the gateway from 127.0.0.1 and log what limits each one asked for.

Purpose: in the two canaries of 2026-12-05, three Sonnet 4.5 sessions each had one reply stopped at exactly 1,024
         output tokens with stop reason max_tokens, although Claude Code reports a 32,000-token limit for the model.
         The retained files cannot show what was sent. This forwarder sits between Claude Code and the gateway for
         one diagnostic trial and writes, per request, only: the path, the model, max_tokens, the thinking block,
         whether it streams, the counts of messages and tools, the beta header, and from the reply the status, the
         message id, the stop reason and the usage. It never writes an authorization header, a prompt or a reply.
         With --log-header NAME it also writes that request header's value, to show on the wire that a session
         sent a header its route declares (#1963, 2026-12-07); a header that carries a credential is refused.
Inputs:  MGA_GATEWAY_UPSTREAM_URL in the environment (the gateway's https address). --log FILE (outside the
         repository). --port-file FILE receives the port it listens on. --idle-seconds N: it exits after that long
         without a request (default 900).
Outputs: one JSON line per request in --log.
Serves:  issue #1962. Date: 2026-12-05.
Usage:   MGA_GATEWAY_UPSTREAM_URL=https://... uv run python scripts/adhoc/forward_and_log_gateway_requests_20261205.py \
             --log DIR/requests.jsonl --port-file DIR/port &
         then run the launcher with MGA_GATEWAY_BASE_URL=http://127.0.0.1:$(cat DIR/port)
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HOP = {"connection", "keep-alive", "transfer-encoding", "content-length", "host", "accept-encoding", "te", "upgrade"}
LOCK = threading.Lock()
STATE: dict[str, Any] = {"last": time.time(), "log": None, "upstream": None}
#: Header names --log-header never logs: anything that may carry a credential (#2002).
CREDENTIAL = re.compile(r"auth|cookie|key|token|secret|password|credential", re.IGNORECASE)


def reply_facts(body: bytes, content_type: str) -> dict[str, Any]:
    """The message id, stop reason and usage of a reply, streamed or not; nothing of its content."""
    facts: dict[str, Any] = {}
    if "text/event-stream" in content_type:
        for line in body.split(b"\n"):
            if not line.startswith(b"data:"):
                continue
            try:
                event = json.loads(line[5:].strip())
            except ValueError:
                continue
            if event.get("type") == "message_start":
                message = event.get("message") or {}
                facts["message_id"] = message.get("id")
                facts["usage_at_start"] = message.get("usage")
            elif event.get("type") == "message_delta":
                facts["stop_reason"] = (event.get("delta") or {}).get("stop_reason")
                facts["usage_at_end"] = event.get("usage")
            elif event.get("type") == "error":
                facts["error_type"] = (event.get("error") or {}).get("type")
    else:
        try:
            message = json.loads(body)
        except ValueError:
            return facts
        if isinstance(message, dict):
            facts["message_id"] = message.get("id")
            facts["stop_reason"] = message.get("stop_reason")
            facts["usage_at_end"] = message.get("usage")
            if isinstance(message.get("error"), dict):
                facts["error_type"] = message["error"].get("type")
    return facts


class Forwarder(BaseHTTPRequestHandler):
    """Relay one request unchanged and log its limits."""

    protocol_version = "HTTP/1.1"

    def log_message(self, *args: Any) -> None:  # noqa: D102 - silence the default access log
        return

    def relay(self) -> None:
        """Send the request upstream, stream the reply back, and write one log line."""
        STATE["last"] = time.time()
        upstream = STATE["upstream"]
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        row: dict[str, Any] = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "method": self.command,
                               "path": self.path.split("?")[0], "beta": self.headers.get("anthropic-beta"),
                               "version": self.headers.get("anthropic-version")}
        if STATE.get("logged_headers"):  # only the names asked for, never a credential
            row["headers"] = {name: self.headers.get(name) for name in STATE["logged_headers"]}
        try:
            sent = json.loads(body) if body else {}
        except ValueError:
            sent = {}
        if isinstance(sent, dict):
            row.update(model=sent.get("model"), max_tokens=sent.get("max_tokens"), thinking=sent.get("thinking"),
                       stream=sent.get("stream"), messages=len(sent.get("messages") or []),
                       tools=len(sent.get("tools") or []), output_config=sent.get("output_config"),
                       body_keys=sorted(sent))
        headers = {name: value for name, value in self.headers.items() if name.lower() not in HOP}
        headers["Accept-Encoding"] = "identity"
        connection = http.client.HTTPSConnection(upstream.netloc, timeout=1300)
        kept = b""
        try:
            connection.request(self.command, upstream.path.rstrip("/") + self.path, body=body or None, headers=headers)
            reply = connection.getresponse()
            self.send_response(reply.status)
            for name, value in reply.getheaders():
                if name.lower() not in HOP:
                    self.send_header(name, value)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            while True:
                chunk = reply.read1(65536)
                if not chunk:
                    break
                if len(kept) < 20_000_000:
                    kept += chunk
                self.wfile.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            row.update(status=reply.status, request_id=reply.getheader("request-id") or reply.getheader("x-request-id"),
                       **reply_facts(kept, reply.getheader("content-type") or ""))
        except (OSError, http.client.HTTPException) as error:
            row["forward_error"] = type(error).__name__
            self.close_connection = True
        finally:
            connection.close()
            STATE["last"] = time.time()
            with LOCK, STATE["log"].open("a") as stream:
                stream.write(json.dumps(row) + "\n")

    do_POST = relay  # noqa: N815
    do_GET = relay  # noqa: N815
    do_HEAD = relay  # noqa: N815


def main() -> int:
    """Listen on a free local port until idle."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--port-file", type=Path, required=True)
    parser.add_argument("--idle-seconds", type=int, default=900)
    parser.add_argument("--log-header", action="append", default=[], metavar="NAME",
                        help="also log this request header's value (repeatable); for a header the route declares")
    args = parser.parse_args()
    upstream = urllib.parse.urlsplit(os.environ.get("MGA_GATEWAY_UPSTREAM_URL", ""))
    if upstream.scheme != "https" or not upstream.netloc:
        raise SystemExit("MGA_GATEWAY_UPSTREAM_URL is not set to an https address")
    refused = [name for name in args.log_header if CREDENTIAL.search(name)]
    if refused:
        parser.error("a header that carries a credential is never logged: " + ", ".join(refused))
    STATE.update(log=args.log, upstream=upstream, logged_headers=[name.lower() for name in args.log_header])
    args.log.parent.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Forwarder)
    args.port_file.write_text(str(server.server_address[1]))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    while time.time() - STATE["last"] < args.idle_seconds:
        time.sleep(1)
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
