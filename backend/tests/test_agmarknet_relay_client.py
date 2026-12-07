"""Relay transport regressions. All HTTP traffic uses MockTransport and fixture secrets."""
import httpx
import pytest

from app.services import agmarknet_service as ag


RELAY_URL = "https://relay.example.test/api/agmarknet-relay"
TOKEN = "fixture-private-relay-token"


@pytest.fixture
def relay_settings(monkeypatch):
    monkeypatch.setattr(ag.settings, "AGMARKNET_RELAY_URL", RELAY_URL)
    monkeypatch.setattr(ag.settings, "AGMARKNET_RELAY_TOKEN", TOKEN)
    monkeypatch.setattr(ag.settings, "DATA_GOV_API_KEY", "fixture-unused-government-key")


def test_relay_pagination_keeps_credentials_out_of_query(relay_settings):
    requests = []

    def handle(request):
        requests.append(request)
        assert request.url.copy_with(query=None) == httpx.URL(RELAY_URL)
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        assert "api-key" not in request.url.params
        assert TOKEN not in str(request.url)
        assert request.url.params["filters[commodity]"] == "Onion"
        return httpx.Response(200, json={"records": [{"market": "APMC Pune"}], "total": 2})

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        result = ag.AgmarknetClient(http_client=http, page_limit=1).fetch_spot_records("Onion")
    assert result.pages_fetched == 2
    assert [r.url.params["offset"] for r in requests] == ["0", "1"]


@pytest.mark.parametrize("url,token", [
    ("http://relay.example.test/api/agmarknet-relay", TOKEN),
    ("https://user:password@relay.example.test/api/agmarknet-relay", TOKEN),
    (RELAY_URL + "?token=unsafe", TOKEN),
    (RELAY_URL + "#fragment", TOKEN),
    ("not a URL", TOKEN),
    (RELAY_URL, ""),
    ("", TOKEN),
])
def test_invalid_relay_configuration_fails_before_any_request(relay_settings, monkeypatch, url, token):
    monkeypatch.setattr(ag.settings, "AGMARKNET_RELAY_URL", url)
    monkeypatch.setattr(ag.settings, "AGMARKNET_RELAY_TOKEN", token)

    def forbidden(request):
        pytest.fail("Invalid relay configuration must not fall back to the government API")

    with httpx.Client(transport=httpx.MockTransport(forbidden)) as http:
        with pytest.raises(ag.AgmarknetConfigError):
            ag.AgmarknetClient(http_client=http).fetch_spot_records("Onion")


@pytest.mark.parametrize("status", [302, 401, 403, 500])
def test_relay_rejections_do_not_redirect_or_fall_back(relay_settings, status):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(status, headers={"Location": "https://other.example.test/"},
                              text=f"Internal response containing {TOKEN}")

    with httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True) as http:
        with pytest.raises(ag.AgmarknetFetchError) as exc:
            ag.AgmarknetClient(http_client=http, max_retries=0).fetch_spot_records("Onion")
    assert len(requests) == 1
    assert requests[0].url.host == "relay.example.test"
    assert TOKEN not in str(exc.value)
    assert "Internal response" not in str(exc.value)


def test_relay_transport_exception_redacts_token(relay_settings):
    def handle(request):
        raise httpx.ConnectError(f"Connection failed with {TOKEN}", request=request)

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with pytest.raises(ag.AgmarknetFetchError) as exc:
            ag.AgmarknetClient(http_client=http, max_retries=0).fetch_spot_records("Onion")
    assert TOKEN not in str(exc.value)
    assert "<REDACTED>" in str(exc.value)


def test_vercel_login_html_is_a_failure_not_an_empty_success(relay_settings):
    with httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, text="<html>Sign in to Vercel</html>")
    )) as http:
        with pytest.raises(ag.AgmarknetFetchError):
            ag.AgmarknetClient(http_client=http, max_retries=0).fetch_spot_records("Onion")
