import logging
import socket
from unittest.mock import MagicMock

import httpx
from fastapi.testclient import TestClient

from app import main
from app.services import agmarknet_probe


def test_probe_logs_transport_and_http_without_api_key(monkeypatch, caplog):
    monkeypatch.setattr(agmarknet_probe.settings, "DATA_GOV_API_KEY", "unused-test-key")
    monkeypatch.setattr(
        socket, "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.1", 443))],
    )
    connection = MagicMock()
    connection.__enter__.return_value.connect.side_effect = ConnectionRefusedError(111, "test")
    monkeypatch.setattr(socket, "socket", lambda *args: connection)

    def handle(request):
        assert request.url.host == "api.data.gov.in"
        assert dict(request.url.params) == {"format": "json", "limit": "1"}
        assert "authorization" not in request.headers
        return httpx.Response(401, text="Authorization field missing")

    client = httpx.Client(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(agmarknet_probe.httpx, "Client", lambda **kwargs: client)
    with caplog.at_level(logging.INFO):
        agmarknet_probe.probe_agmarknet()

    assert "DNS families=AF_INET" in caplog.text
    assert "error=ConnectionRefusedError errno=111" in caplog.text
    assert "keyless HTTPS status=401" in caplog.text
    assert "unused-test-key" not in caplog.text
    assert "Authorization field missing" not in caplog.text


def test_startup_probe_is_opt_in_and_can_run_without_refresh(monkeypatch):
    import threading

    ran = threading.Event()
    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(main, "seed_database", lambda: None)
    monkeypatch.setattr(main, "probe_agmarknet", ran.set)
    monkeypatch.setattr(main.settings, "AGMARKNET_REFRESH_ON_STARTUP", False)
    monkeypatch.setattr(main.settings, "AGMARKNET_PROBE_ON_STARTUP", False)
    with TestClient(main.app):
        assert not ran.is_set()

    monkeypatch.setattr(main.settings, "AGMARKNET_PROBE_ON_STARTUP", True)
    with TestClient(main.app):
        assert ran.wait(timeout=2)
        assert main.app.state.startup_refresh_task is None
