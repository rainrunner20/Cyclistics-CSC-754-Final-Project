"""Loopback-only V3 dashboard server; no external API calls or credentials."""
from __future__ import annotations
import argparse
import json
import math
from http.server import HTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path
from .v3_lab import Job, compare
from .v3_research import run_study, replay_case
from tempfile import TemporaryDirectory


def run_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object")
    rate = payload.get("rate", 900)
    horizon = payload.get("horizon", 240)
    seed = payload.get("seed", 754)
    alpha = payload.get("alpha", .4)
    obs = payload.get("observations", [])
    jobs = payload.get("jobs")
    if (type(rate) not in (int, float) or not math.isfinite(rate)
            or not 0 <= rate <= 3600 or type(horizon) is not int
            or not 30 <= horizon <= 600 or type(seed) is not int
            or not 0 <= seed <= 999999 or type(alpha) not in (int, float)
            or not math.isfinite(alpha) or not 0 <= alpha <= 1):
        raise ValueError("Invalid numeric settings")
    if not isinstance(obs, list) or len(obs) > 600 or any(not isinstance(r, dict) for r in obs):
        raise ValueError("Invalid observation list")
    if jobs is not None:
        if not isinstance(jobs, list) or len(jobs) > 30 or any(not isinstance(j, dict) for j in jobs):
            raise ValueError("Invalid clearance job list")
        jobs = [Job(**j) for j in jobs]
    return compare(rate, horizon, seed, obs, alpha, jobs)


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path not in ("/api/run","/api/research","/api/replay"):
            self.send_error(404)
            return
        expected = f"127.0.0.1:{self.server.server_port}"
        if (self.headers.get("Host") != expected or
                self.headers.get("Origin") not in (None, f"http://{expected}") or
                self.headers.get_content_type() != "application/json"):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError("Invalid input length")
            payload=json.loads(self.rfile.read(length))
            if self.path == "/api/run":
                result=run_payload(payload)
            elif self.path == "/api/replay":
                result=replay_case(payload)
            else:
                if not isinstance(payload,dict):
                    raise ValueError("Expected JSON object")
                with TemporaryDirectory(prefix="cyclistics-research-") as tmp:
                    result=run_study(payload.get("seeds"),tmp)
            code = 200
        except (ValueError, TypeError, KeyError, OverflowError) as err:
            code, result = 400, {"error": str(err)}
        body = json.dumps(result, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--web", type=Path, default=Path("web"))
    a = p.parse_args()
    if not (a.web / "v3.html").is_file():
        p.error("Run from the repository root or specify --web")
    with HTTPServer(("127.0.0.1", a.port), partial(Handler, directory=str(a.web.resolve()))) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/v3.html", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
