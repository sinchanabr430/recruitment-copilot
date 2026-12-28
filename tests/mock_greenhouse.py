"""Tiny local stand-in for Greenhouse Harvest v3 (OAuth token + paginated list endpoints) used by the tests."""
import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

JOBS = [{"id": 101, "name": "Data Analyst", "status": "open", "offices": [{"name": "Bengaluru"}],
         "departments": [{"name": "Analytics"}], "description": "Need 2+ years experience with Python and SQL. Bachelor's degree."},
        {"id": 102, "name": "Old Role", "status": "closed"}]
CANDIDATES = [{"id": i, "first_name": f"First{i}", "last_name": f"LAST{i}",
               "email_addresses": [{"value": f"c{i}@example.com", "type": "personal"}],
               "phone_numbers": [{"value": f"+91 98000000{i:02d}"}], "tags": ["Python"], "updated_at": "2026-12-01T10:00:00Z"}
              for i in range(1, 6)] + [{"id": 6, "first_name": "", "last_name": "", "email_addresses": []}]
APPLICATIONS = [{"id": 900 + i, "candidate_id": i, "job_id": 101, "status": "active",
                 "current_stage": {"name": "Phone Screen"}, "applied_at": "2026-12-02T09:30:00Z"} for i in range(1, 4)]
APPLICATIONS.append({"id": 950, "candidate_id": 4, "job_id": 101, "status": "rejected"})
APPLICATIONS.append({"id": 951, "candidate_id": 5, "job_ids": None, "status": "active"})      # jobless prospect


class State:
    token_calls = 0
    flaky_once = True
    require_scope = True
    requests = []


def make_handler(state):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, headers=None):
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if self.path != "/token":
                return self._send(404, {})
            state.token_calls += 1
            want = "Basic " + base64.b64encode(b"cid:secret").decode()
            if self.headers.get("Authorization") != want:
                return self._send(401, {"error": "invalid_client"})
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self._send(200, {"access_token": f"tok{state.token_calls}", "expires_in": 3600, "token_type": "Bearer"})

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            state.requests.append((u.path, {k: v[0] for k, v in q.items()}))
            if not self.headers.get("Authorization", "").startswith("Bearer tok"):
                return self._send(401, {"message": "unauthorized"})
            if u.path == "/v3/applications" and not state.require_scope:
                return self._send(403, {"message": "forbidden"})
            if state.flaky_once and u.path == "/v3/jobs":
                state.flaky_once = False
                return self._send(429, {}, {"Retry-After": "0"})
            data = {"/v3/jobs": JOBS, "/v3/candidates": CANDIDATES, "/v3/applications": APPLICATIONS}.get(u.path)
            if data is None:
                return self._send(404, {})
            size, page = int(q.get("per_page", ["100"])[0]), int(q.get("page", ["1"])[0])
            chunk = data[(page - 1) * size: page * size]
            headers = {}
            if page * size < len(data):
                nxt = f"http://127.0.0.1:{self.server.server_port}{u.path}?per_page={size}&page={page + 1}"
                headers["Link"] = f'<{nxt}>; rel="next"'
            self._send(200, chunk, headers)
    return H


def start(page_size_hint=None):
    state = State()
    state.requests = []
    srv = HTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, state, f"http://127.0.0.1:{srv.server_port}"
