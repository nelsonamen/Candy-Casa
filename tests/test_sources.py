"""No external calls. Synthetic messages and a loopback-only fake appliance."""

import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from pyhon.connection.handler.hon import HonConnectionHandler
from pyhon.exceptions import HonInvalidCredentialsError, HonRateLimitError

from custom_components.candy_casa.cycle import Reading
from custom_components.candy_casa.sources import (
    CredentialsRejected,
    HonAccount,
    InvalidReading,
    RateLimited,
    Unreachable,
    Washer,
    check_hon_status,
    decode_status,
    find_units,
    local_address,
    paired_key,
    parse_hon,
    parse_washer,
)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "169.254.1.1",
        "10.0.0.1:80",
        "8.8.8.8",
        "host.name",
        "http://192.168.10.1",
        "0.0.0.0",
        "224.0.0.1",
    ],
)
def test_washer_private_ipv4_only(ip):
    with pytest.raises(ValueError):
        local_address(ip)


def test_local_status_needs_correct_pairing():
    with pytest.raises(ValueError):
        paired_key("bad-key")
    with pytest.raises(InvalidReading):
        decode_status(b"not-a-frame", b"x" * 16)
    with pytest.raises(InvalidReading):
        decode_status(b"00" * 32769, b"x" * 16)
    with pytest.raises(InvalidReading):
        parse_washer({"differentDevice": {"MachMd": 2}})
    with pytest.raises(InvalidReading):
        parse_washer({"statusLavatrice": {"MachMd": 98}})


@pytest.mark.parametrize(
    ("code", "state"),
    [
        (0, "off"),
        (1, "ready"),
        (2, "running"),
        (3, "paused"),
        (4, "ready"),
        (5, "ready"),
        (6, "error"),
        (7, "finished"),
        (8, "finished"),
    ],
)
def test_washer_status_codes(code, state):
    payload = {
        "statusLavatrice": {"MachMd": str(code), "RemTime": "480", "Err": "0", "FillR": "75"}
    }
    assert parse_washer(payload) == Reading(state, 480)


def test_invalid_or_no_remaining_time():
    assert parse_washer({"statusLavatrice": {"MachMd": 2, "RemTime": 60000}}).seconds is None
    assert parse_washer({"statusLavatrice": {"MachMd": 2, "Err": "4"}}).state == "error"


@pytest.mark.parametrize(
    ("case", "expected"),
    [("running", "running"), ("bad_key", None), ("unavailable", None), ("redirect", None)],
)
async def test_real_http_reader(case, expected):
    secret = b"0000000000000000"
    hits = []

    async def status(request):
        hits.append((request.method, request.path_qs))
        if case == "unavailable":
            raise web.HTTPServiceUnavailable
        if case == "redirect":
            raise web.HTTPFound(location="/different")
        clear = json.dumps({"statusLavatrice": {"MachMd": "2", "RemTime": "480"}}).encode()
        wire = bytes(b ^ secret[i % 16] for i, b in enumerate(clear))
        return web.Response(text=wire.hex().upper())

    app = web.Application()
    app.router.add_get("/http-read.json", status)
    async with TestServer(app) as srv, ClientSession() as session:
        client = Washer(
            session, "192.168.10.201", "X" * 16 if case == "bad_key" else secret.decode()
        )
        assert client.url == "http://192.168.10.201/http-read.json?encrypted=1"
        client.url = str(srv.make_url("/http-read.json?encrypted=1"))
        if expected is not None:
            assert await client.read() == Reading(expected, 480)
        else:
            with pytest.raises(Unreachable):
                await client.read()
    assert hits == [("GET", "/http-read.json?encrypted=1")]


def test_cloud_read_format():
    p = {
        "machMode": {"parNewVal": "2"},
        "remainingTimeMM": {"parNewVal": "150"},
        "errors": {"parNewVal": "00"},
    }
    payload = {"shadow": {"parameters": p}}
    assert parse_hon(payload) == Reading("running", 9000)
    p["pause"] = "1"
    assert parse_hon(payload).state == "paused"
    p["errors"] = {"parNewVal": "E01"}
    assert parse_hon(payload).state == "error"
    p["errors"] = "00"
    payload["lastConnEvent"] = {"category": "DISCONNECTED"}
    with pytest.raises(Unreachable):
        parse_hon(payload)
    p["machMode"] = 7
    assert parse_hon(payload).state == "off"
    with pytest.raises(InvalidReading):
        parse_hon({})


@pytest.mark.parametrize("empty", [False, "0", "00000000", "0x0000", [0, "0"]])
def test_zero_codes_are_clear(empty):
    p = {"machMode": 2, "errors": empty, "remainingTimeMM": 19}
    assert parse_hon({"shadow": {"parameters": p}}) == Reading("running", 1140)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"machMode": "1", "remainingTimeMM": 59}, "ready"),
        ({"machMode": "3", "delayTime": 30}, "ready"),
        ({"machMode": "3", "delayTime": 0}, "paused"),
        ({"machMode": 7, "onOffStatus": 0}, "finished"),
        ({"machMode": 1, "onOffStatus": "0"}, "off"),
        ({"machMode": "6"}, "error"),
    ],
)
def test_cloud_modes(values, expected):
    assert parse_hon({"shadow": {"parameters": values}}).state == expected


def test_dishwasher_delayed_start_is_idle():
    params = {"machMode": 3, "remainingTimeMM": 59}
    payload = {"shadow": {"parameters": params}}
    assert parse_hon(payload, "DW").state == "ready"
    params["pause"] = "1"
    assert parse_hon(payload, "DW").state == "paused"


@pytest.mark.parametrize(
    ("status", "error"), [(429, RateLimited), (503, Unreachable), (408, Unreachable)]
)
async def test_temporary_status_codes(status, error):
    async def reply(request):
        return web.Response(status=status)

    app = web.Application()
    app.router.add_get("/status", reply)
    async with TestServer(app) as srv, ClientSession(raise_for_status=check_hon_status) as session:
        with pytest.raises(error):
            await session.get(srv.make_url("/status"))


async def test_cloud_listing_and_status_with_installed_sdk(monkeypatch):
    td = {"macAddress": "02-00-00-00-00-0A", "applianceTypeName": "TD", "modelName": "Test dryer"}
    dw = {"macAddress": "02-00-00-00-00-0B", "applianceTypeName": "DW", "nickName": "Dishwasher"}
    excluded = dict(td, applianceTypeName="WM")
    items = [td, dw, excluded, td, {}]
    assert len(find_units(items)) == 2
    calls = []

    @asynccontextmanager
    async def request(handler, method, url, *args, **kwargs):
        calls.append((method.__name__, url.split("?")[0].split("/")[-1]))
        resp = AsyncMock()
        if url.endswith("/appliance-list"):
            resp.json.return_value = {
                "modules": {"applianceList": {"payload": {"appliances": items}}}
            }
        else:
            assert kwargs["params"]["applianceType"] in {"TD", "DW"}
            assert kwargs["params"]["macAddress"] in (td["macAddress"], dw["macAddress"])
            resp.json.return_value = {
                "payload": {
                    "shadow": {
                        "parameters": {
                            "machMode": {"parNewVal": "2"},
                            "remainingTimeMM": {"parNewVal": "60"},
                        }
                    }
                }
            }
        yield resp

    monkeypatch.setattr(HonConnectionHandler, "_intercept", request)
    async with ClientSession() as session:
        c = HonAccount(session, "test@example.invalid", "test-only", "mobile")
        units = await c.discover()
        assert [x.kind for x in units] == ["TD", "DW"]
        for unit in units:
            assert await c.read(unit) == Reading("running", 3600)
        await c.close()
    assert calls == [("post", "appliance-list"), ("get", "context"), ("get", "context")]


async def test_hon_auth_and_quota():
    async with ClientSession() as session:
        c = HonAccount(session, "test@example.invalid", "test-only", "mobile")
        c.api.load_appliances = AsyncMock(side_effect=HonInvalidCredentialsError)
        with pytest.raises(CredentialsRejected):
            await c.discover()
        c.api.load_appliances = AsyncMock(side_effect=HonRateLimitError)
        for _ in range(2):
            with pytest.raises(RateLimited):
                await c.discover()
        assert c.api.load_appliances.await_count == 1
        await c.close()
