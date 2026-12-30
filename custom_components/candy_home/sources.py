"""Read-only clients for a paired Simply-Fi washer and hOn TD/DW units."""

import asyncio
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from aiohttp import ClientError, ClientResponse, ClientSession, ClientTimeout
from pyhon.appliance import HonAppliance
from pyhon.connection.api import HonAPI
from pyhon.exceptions import (
    ApiError,
    HonAuthenticationError,
    HonConnectionError,
    HonInvalidCredentialsError,
    HonRateLimitError,
    NoAuthenticationException,
)

from .cycle import Reading

_NETWORKS = tuple(
    IPv4Network(subnet) for subnet in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
_MODES = {
    0: "off",
    1: "ready",
    2: "running",
    3: "paused",
    4: "ready",
    5: "ready",
    6: "error",
    7: "finished",
    8: "finished",
}
_MAX_BYTES = 65536


class Unreachable(Exception):
    """Network or service temporarily unavailable."""


class InvalidReading(Unreachable):
    """No usable reading or an incompatible response."""


class CredentialsRejected(Exception):
    """An explicit authentication failure."""


class RateLimited(Unreachable):
    """Hon service requested a cooldown."""


async def check_hon_status(response: ClientResponse) -> None:
    """Keep transient HTTP failures separate from account problems in the SDK."""
    if response.status == 429:
        response.release()
        raise RateLimited
    if response.status >= 500 or response.status == 408:
        response.release()
        raise Unreachable


def local_address(value: str) -> str:
    ip = IPv4Address(value.strip())
    if not any(ip in block for block in _NETWORKS):
        raise ValueError("private_ipv4")
    return str(ip)


def paired_key(value: str) -> bytes:
    if not isinstance(value, str) or not re.fullmatch(r"[ -~]{16}", value):
        raise ValueError("invalid_key")
    return value.encode("ascii")


def _number(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,6}(?:[.]0+)?", raw):
        return None
    return int(raw.split(".")[0])


def _fault(value: object) -> bool:
    if isinstance(value, (tuple, list)):
        return any(_fault(item) for item in value)
    if value is None:
        return False
    raw = str(value).strip().lower()
    if raw in ("", "none", "null", "false", "[]", "-"):
        return False
    return re.fullmatch(r"(?:0x)?0+(?:[.]0+)?", raw) is None


def _mode(value: object) -> str:
    mode = _MODES.get(_number(value))
    if mode is None:
        raise InvalidReading
    return mode


def parse_washer(data: object) -> Reading:
    p = data.get("statusLavatrice") if isinstance(data, dict) else None
    if not isinstance(p, dict):
        raise InvalidReading
    if _fault(p.get("Err")):
        return Reading("error")
    time = _number(p.get("RemTime"))
    return Reading(_mode(p.get("MachMd")), time if time is not None and time < 60000 else None)


def decode_status(body: bytes, key: bytes) -> Reading:
    """Decode a normal Simply-Fi reply with the owner's existing pairing key."""
    if len(key) != 16 or len(body) > _MAX_BYTES:
        raise InvalidReading
    try:
        wire = bytes.fromhex(body.decode("ascii").strip())
        clear = bytes(octet ^ key[i % 16] for i, octet in enumerate(wire))
        data = json.loads(clear.decode("utf-8").strip("\x00 \n\r\t"))
    except ValueError, RecursionError:
        raise InvalidReading from None
    return parse_washer(data)


class Washer:
    def __init__(self, session: ClientSession, ip: str, secret: str) -> None:
        self.session = session
        self.url = f"http://{local_address(ip)}/http-read.json?encrypted=1"
        self.key = paired_key(secret)

    async def read(self) -> Reading:
        try:
            async with self.session.get(
                self.url,
                timeout=ClientTimeout(total=7),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    raise Unreachable
                body = bytearray()
                async for chunk in response.content.iter_chunked(4096):
                    if len(body) + len(chunk) > _MAX_BYTES:
                        raise InvalidReading
                    body.extend(chunk)
                return decode_status(bytes(body), self.key)
        except ClientError, TimeoutError, OSError:
            raise Unreachable from None


@dataclass(frozen=True)
class Appliance:
    kind: str
    mac: str
    model: str
    name: str
    brand: str

    @property
    def device_key(self) -> str:
        compact = self.mac.lower().replace(":", "").replace("-", "")
        return uuid5(NAMESPACE_URL, f"candy_home:{self.kind}:{compact}").hex


def find_units(data: list[dict[str, Any]]) -> list[Appliance]:
    result = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("applianceTypeName") or "").upper()
        mac = str(item.get("macAddress") or "").strip()
        if kind not in {"TD", "DW"} or not re.fullmatch(
            r"(?:[\da-fA-F]{2}[:-]?){5}[\da-fA-F]{2}", mac
        ):
            continue
        model = str(item.get("modelName") or kind).strip()
        name = str(item.get("nickName") or model).strip() or model
        unit = Appliance(kind, mac, model, name, str(item.get("brand") or "Candy"))
        result[unit.device_key] = unit
    return list(result.values())


def parse_hon(payload: object, kind: str | None = None) -> Reading:
    if not isinstance(payload, Mapping):
        raise InvalidReading
    shadow = payload.get("shadow")
    params = shadow.get("parameters") if isinstance(shadow, Mapping) else None
    if not isinstance(params, Mapping):
        raise InvalidReading

    def value(key: str):
        obj = params.get(key)
        if isinstance(obj, Mapping):
            return obj.get("parNewVal", obj.get("parValue", obj.get("value")))
        return obj

    conn = payload.get("lastConnEvent")
    offline = isinstance(conn, Mapping) and conn.get("category") == "DISCONNECTED"
    mode = _mode(value("machMode"))
    if offline:
        if mode in ("running", "paused"):
            raise Unreachable
        return Reading("off")
    if _fault(value("errors")) or _fault(value("error")):
        return Reading("error")
    if mode == "finished":
        return Reading(mode)
    if _number(value("onOffStatus")) == 0:
        return Reading("off")
    pause = _number(value("pause")) == 1
    if mode == "paused" and (
        (_number(value("delayTime")) or 0) > 0 or (kind == "DW" and not pause)
    ):
        return Reading("ready")
    if mode == "running" and pause:
        mode = "paused"
    minutes = _number(value("remainingTimeMM"))
    if minutes is not None and minutes >= 1440:
        minutes = None
    return Reading(mode, minutes * 60 if minutes is not None else None)


class HonAccount:
    """One authenticated account, no command, statistics or MQTT clients."""

    def __init__(self, session: ClientSession, email: str, password: str, mobile_id: str) -> None:
        self.api = HonAPI(email=email, password=password, mobile_id=mobile_id, session=session)
        self.lock = asyncio.Lock()
        self.started = False
        self.cooldown = 0.0

    async def close(self) -> None:
        await self.api.close()

    async def _fetch(self, unit: Appliance | None = None):
        async with self.lock:
            loop = asyncio.get_running_loop()
            if loop.time() < self.cooldown:
                raise RateLimited
            try:
                async with asyncio.timeout(30):
                    if not self.started:
                        await self.api.create()
                        self.started = True
                    if unit is None:
                        return await self.api.load_appliances()
                    target = HonAppliance(
                        self.api, {"applianceTypeName": unit.kind, "macAddress": unit.mac}
                    )
                    return await self.api.load_attributes(target)
            except HonInvalidCredentialsError:
                raise CredentialsRejected from None
            except HonRateLimitError, RateLimited:
                self.cooldown = loop.time() + 300
                raise RateLimited from None
            except HonConnectionError:
                raise Unreachable from None
            except HonAuthenticationError, NoAuthenticationException:
                raise CredentialsRejected from None
            except (
                ApiError,
                ClientError,
                OSError,
                TimeoutError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
            ):
                raise Unreachable from None

    async def discover(self) -> list[Appliance]:
        items = await self._fetch()
        if not isinstance(items, list):
            raise InvalidReading
        return find_units(items)

    async def read(self, unit: Appliance) -> Reading:
        return parse_hon(await self._fetch(unit), unit.kind)
