import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="twiggy-test-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp / 'test.db'}")
os.environ["FRONTEND_DIST"] = str(_tmp / "no-frontend")
os.environ["WEATHER_ENABLED"] = "false"
os.environ["GROQ_API_KEY"] = ""
os.environ["SIM_TICK_SECONDS"] = "0.2"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    def _make(diet="veg", allergens=(), city="Bengaluru", budget=500):
        r = client.post(
            "/api/eval/token", json={"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}
        )
        assert r.status_code == 200, r.text
        token = r.json()["token"]
        return {"token": token, "headers": {"Authorization": f"Bearer {token}"}, "user_id": r.json()["user_id"]}

    return _make


class MCP:
    """Minimal MCP client over the Streamable HTTP endpoint (JSON responses)."""

    def __init__(self, client: TestClient, token: str | None):
        self.client = client
        self.headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self._id = 0
        self.protocol = None

    def rpc(self, method: str, params: dict | None = None):
        self._id += 1
        headers = dict(self.headers)
        if self.protocol:
            headers["MCP-Protocol-Version"] = self.protocol
        r = self.client.post(
            "/mcp", json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}, headers=headers
        )
        return r

    def initialize(self):
        r = self.rpc(
            "initialize",
            {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1"}},
        )
        assert r.status_code == 200, r.text
        self.protocol = r.json()["result"]["protocolVersion"]
        self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers={**self.headers, "MCP-Protocol-Version": self.protocol},
        )
        return r.json()["result"]

    def call(self, name: str, args: dict | None = None) -> tuple[bool, object]:
        r = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        assert r.status_code == 200, r.text
        body = r.json()
        if "error" in body:
            return False, body["error"]["message"]
        result = body["result"]
        if result.get("isError"):
            return False, " ".join(c.get("text", "") for c in result["content"])
        return True, result.get("structuredContent")


@pytest.fixture
def mcp_for(client):
    def _make(token):
        m = MCP(client, token)
        m.initialize()
        return m

    return _make
