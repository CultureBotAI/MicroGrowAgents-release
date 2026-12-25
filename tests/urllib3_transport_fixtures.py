"""Synthetic wire responses and loopback-only HTTP/TLS fixtures for #1154."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
import gzip
from http.client import HTTPResponse as StdlibResponse
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
import socket
import ssl
import threading
from typing import Any
from urllib.parse import urlsplit

from urllib3.response import HTTPResponse

PAYLOAD = b"offline transport fixture\n" * 128


class _WireSocket:
    def __init__(self, wire: bytes) -> None:
        self.wire = wire

    def makefile(self, *_args: Any, **_kwargs: Any) -> BytesIO:
        return BytesIO(self.wire)


def chunked_wire(body: bytes) -> bytes:
    """Frame one complete HTTP chunk followed by the terminator."""
    return f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n"


def response_from_wire(body: bytes, encoding: str | None = None) -> HTTPResponse:
    """Parse a full wire response with the real stdlib HTTP parser."""
    headers = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n"
    if encoding is not None:
        headers += b"Content-Encoding: " + encoding.encode() + b"\r\n"
    original = StdlibResponse(_WireSocket(headers + b"\r\n" + body), method="GET")  # type: ignore[arg-type]
    original.begin()
    return HTTPResponse(
        body=original, original_response=original, headers=list(original.headers.items()),
        status=original.status, preload_content=False,
    )


@dataclass
class LoopbackState:
    url: str = ""
    requests: list[tuple[str, str | None]] = field(default_factory=list)


def encoded_body(mode: str) -> bytes:
    """Content-Encoding and gzip-file routes intentionally use identical wire bytes."""
    return gzip.compress(PAYLOAD, mtime=0) if mode in {"gzip", "gzip-file"} else PAYLOAD


@contextmanager
def loopback_server(tmp_path: Path, *, tls: bool = False) -> Iterator[LoopbackState]:
    """Serve fixed bytes locally; bound every accepted socket and join the worker."""
    state = LoopbackState()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, _format: str, *_args: Any) -> None:
            pass

        def do_GET(self) -> None:
            state.requests.append((self.path, self.headers.get("Authorization")))
            mode = urlsplit(self.path).path.lstrip("/")
            if mode not in {"plain", "chunked", "gzip", "gzip-file", "forwarded"}:
                self.send_error(404)
                return
            body = encoded_body(mode)
            self.send_response(200)
            self.send_header("Connection", "close")
            if mode == "gzip":
                self.send_header("Content-Encoding", "gzip")
            if mode == "chunked":
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if mode == "chunked":
                for offset in range(0, len(body), 257):
                    chunk = body[offset:offset + 257]
                    self.wfile.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
                self.wfile.write(b"0\r\n\r\n")
            else:
                self.wfile.write(body)
            self.close_connection = True

    context: ssl.SSLContext | None = None
    if tls:
        cert_file, key_file = tmp_path / "server.pem", tmp_path / "server-key.pem"
        cert_file.write_text(TEST_SERVER_PEM)
        key_file.write_text(TEST_KEY_PEM)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_file, key_file)

    class Server(HTTPServer):
        def get_request(self) -> tuple[socket.socket, Any]:
            connection, address = self.socket.accept()
            connection.settimeout(2)
            if context is not None:
                try:
                    connection = context.wrap_socket(connection, server_side=True)
                except (OSError, ssl.SSLError):
                    connection.close()
                    raise
            return connection, address

    server = Server(("127.0.0.1", 0), Handler)
    state.url = f"{'https' if tls else 'http'}://127.0.0.1:{server.server_port}"
    ready = threading.Event()

    def serve() -> None:
        ready.set()
        server.serve_forever(poll_interval=0.01)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        assert ready.wait(2), "Loopback server did not start"
        yield state
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()
        assert not thread.is_alive(), "Loopback server did not terminate"


def proxy_context(*, trusted: bool) -> ssl.SSLContext:
    """Return an explicitly verifying proxy context with only synthetic trust."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if trusted:
        context.load_verify_locations(cadata=TEST_CA_PEM)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    return context


# Public, synthetic test-only credentials. No real identity or service uses this key.
# Valid 2025..2045; the fixture copies PEMs only into pytest's disposable tmp_path.
TEST_CA_PEM = '-----BEGIN CERTIFICATE-----\nMIIBUzCB+6ADAgECAgEBMAoGCCqGSM49BAMCMCAxHjAcBgNVBAMMFU1HQSBzeW50\naGV0aWMgdGVzdCBDQTAeFw0yNTAxMDEwMDAwMDBaFw00NTAxMDEwMDAwMDBaMCAx\nHjAcBgNVBAMMFU1HQSBzeW50aGV0aWMgdGVzdCBDQTBZMBMGByqGSM49AgEGCCqG\nSM49AwEHA0IABEzwhhhBYaG5WeG1sBOqWKnmfOJVnfHPL90fqBLf1f9DuhgJ62YY\nSrgYLfvQwAA6CgRppu3Gus/dU2DhqX6JgnujJjAkMBIGA1UdEwEB/wQIMAYBAf8C\nAQAwDgYDVR0PAQH/BAQDAgEGMAoGCCqGSM49BAMCA0cAMEQCIHUMrANKB/4YOknM\npIqlSusmKR4JwhzKnRdJW9JIS1C/AiBT7ElP1oLLTTl06pfIri3lo6NhEYzw50Ax\nVDMEilwGdQ==\n-----END CERTIFICATE-----\n'
TEST_SERVER_PEM = '-----BEGIN CERTIFICATE-----\nMIIBWDCB/6ADAgECAgECMAoGCCqGSM49BAMCMCAxHjAcBgNVBAMMFU1HQSBzeW50\naGV0aWMgdGVzdCBDQTAeFw0yNTAxMDEwMDAwMDBaFw00NTAxMDEwMDAwMDBaMBQx\nEjAQBgNVBAMMCTEyNy4wLjAuMTBZMBMGByqGSM49AgEGCCqGSM49AwEHA0IABG8q\nJsx0RKhG/jdbc24pbMF5CFWeJw72wh/ByVs1n8A88tIJgMr0WqEuoARbyZ7laa+C\nL0WXBjW8wUTb3aiv9zqjNjA0MAwGA1UdEwEB/wQCMAAwDwYDVR0RBAgwBocEfwAA\nATATBgNVHSUEDDAKBggrBgEFBQcDATAKBggqhkjOPQQDAgNIADBFAiEAwFngCNa8\n9KTdMQOKEh9jvvtwg21BRVYppEW1T+fbGOoCIBx4iTf5UyYnBy1WKfZlnC7ZIccO\n8bZgfA1ZTZpwx730\n-----END CERTIFICATE-----\n'
TEST_KEY_PEM = '-----BEGIN PRIVATE KEY-----\nMIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgt/DFbhpoBf47dt/3\n7MLHgY7laE24N4KTtajuPQAqEJyhRANCAARvKibMdESoRv43W3NuKWzBeQhVnicO\n9sIfwclbNZ/APPLSCYDK9FqhLqAEW8me5Wmvgi9FlwY1vMFE292or/c6\n-----END PRIVATE KEY-----\n'
