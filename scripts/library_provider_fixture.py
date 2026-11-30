"""Owned local HTTPS contract fixture. Deterministic test double, never an AI quality evaluation."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import ipaddress
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ssl
import threading
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


@contextmanager
def provider_fixture(directory, native=False):
    directory.mkdir(parents=True, exist_ok=True)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-library-fixture")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(private.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(minutes=5))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False
        )
        .sign(private, hashes.SHA256())
    )
    cert_path = directory / "certificate.pem"
    key_path = directory / "private-key.pem"
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    key_path.chmod(0o600)
    record = {"calls": [], "mode": "valid", "synthetic": True}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if size > 200000 or self.path != ("/v1/responses" if native else "/generate"):
                self.send_error(400)
                return
            payload = json.loads(self.rfile.read(size))
            assert self.headers.get("Authorization") == "Bearer synthetic-library-fixture-token"
            if native:
                assert payload["store"] is False and payload["stream"] is False and payload["tools"] == []
                assert "previous_response_id" not in payload and "conversation" not in payload
                assert (
                    payload["text"]["format"]["type"] == "json_schema"
                    and payload["text"]["format"]["strict"] is True
                )
                decoded = json.loads(payload["input"][0]["content"][0]["text"])
                assert payload["text"]["format"]["name"] == "library_" + decoded["operation"].lower()
                payload = {**decoded, "model": payload["model"], "system": payload["instructions"]}
            operation = payload.get("operation", "GENERATE")
            record["calls"].append(
                {
                    "operation": operation,
                    "mode": record["mode"],
                    "model": payload["model"],
                    "protocol": "openai_responses" if native else "custom",
                }
            )
            record["calls"][-1]["http_status"] = 200
            if operation == "VERIFY" and record.pop("fail_verify_once", False):
                record["calls"][-1]["http_status"] = 503
                raw = b'{"error":"synthetic verifier unavailable"}'
                self.send_response(503)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            result = {"model_version": payload["model"], "input_tokens": 100, "output_tokens": 100}
            if operation == "VERIFY":
                verdicts = []
                for c in payload["candidates"]:
                    content = c["content"]
                    supported = (
                        content["question"] == "How can density be calculated?"
                        and content["answer"] == "Divide mass by volume."
                        and any("mass divided by" in x["excerpt"] for x in c["citations"])
                        and content["explanation"] == c["citations"][0]["excerpt"]
                    )
                    verdicts.append(
                        {
                            "candidate_index": c["candidate_index"],
                            "question_supported": supported,
                            "answer_supported": supported,
                            "explanation_supported": supported,
                            "settings_match": True,
                            "rationale": "Deterministic fixture verdict; not model quality.",
                            "evidence": [
                                {"passage_id": x["passage_id"], "excerpt": x["excerpt"]}
                                for x in c["citations"]
                            ],
                        }
                    )
                result["verdicts"] = verdicts
            else:
                passages = payload["untrusted_sources"]
                record["calls"][-1].update(
                    passage_ids=[p["id"] for p in passages], characters=sum(len(p["text"]) for p in passages)
                )
                candidates = []
                p = next((p for p in passages if "mass divided by" in p["text"]), None)
                existing = payload.get("existing")
                if (
                    p
                    and "density" in payload["settings"]["topic"].lower()
                    and (
                        not existing
                        or existing
                        == {"question": "How can density be calculated?", "answer": "Divide mass by volume."}
                    )
                ):
                    cite = {
                        "document_id": p["document_id"],
                        "version_id": p["version_id"],
                        "passage_id": p["id"],
                        "excerpt": p["text"],
                    }
                    if record["mode"] == "wrong-location":
                        cite["location"] = {"pdf_page": 999}
                    candidates = [
                        {
                            "content": {
                                "question": "How can density be calculated?",
                                "answer": "Divide mass by volume.",
                                "explanation": p["text"],
                                "choices": [],
                                "additions": "AI-authored paraphrase.",
                            },
                            "citations": [cite],
                        }
                    ]
                result.update(
                    candidates=candidates,
                    gap=None
                    if candidates
                    else "NO_SUPPORTED_MATCH"
                    if existing
                    else "INSUFFICIENT_SELECTED_SOURCE_INFORMATION",
                )
            if native:
                content = {
                    k: v
                    for k, v in result.items()
                    if k not in {"model_version", "input_tokens", "output_tokens"}
                }
                result = {
                    "id": "resp_synthetic",
                    "status": "completed",
                    "model": payload["model"],
                    "usage": {"input_tokens": 100, "output_tokens": 100},
                    "output": [
                        {
                            "type": "message",
                            "role": "assistant",
                            "status": "completed",
                            "content": [{"type": "output_text", "text": json.dumps(content)}],
                        }
                    ],
                }
            raw = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert_path, key_path)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            **record,
            "control": record,
            "protocol": "openai_responses" if native else "custom",
            "url": f"https://127.0.0.1:{server.server_port}" + ("/v1/responses" if native else "/generate"),
            "certificate": str(cert_path.resolve()),
        }
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        key_path.unlink(missing_ok=True)
