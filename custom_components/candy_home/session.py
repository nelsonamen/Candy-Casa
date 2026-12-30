"""Hand the just-authenticated hOn session to setup once, without storing tokens."""

from collections.abc import Callable

from aiohttp import ClientSession
from homeassistant.const import EVENT_HOMEASSISTANT_CLOSE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .sources import HonAccount

type Connection = tuple[HonAccount, ClientSession]
type Claim = Callable[[], Connection]


def _key(mobile_id: str) -> HassKey[Claim]:
    return HassKey(f"{DOMAIN}.setup.{mobile_id}")


@callback
def claim_session(hass: HomeAssistant, mobile_id: str) -> Connection | None:
    claim = hass.data.pop(_key(mobile_id), None)
    return claim() if claim else None


@callback
def offer_session(
    hass: HomeAssistant, mobile_id: str, account: HonAccount, session: ClientSession
) -> None:
    """Keep one candidate for at most a minute if entry setup is cancelled."""
    if previous := claim_session(hass, mobile_id):
        previous[1].detach()
        hass.async_create_task(previous[0].close())

    @callback
    def claim() -> Connection:
        cancel_timer()
        cancel_close()
        return account, session

    @callback
    def expire(_event) -> None:
        if hass.data.get(_key(mobile_id)) is claim:
            claim_session(hass, mobile_id)
            session.detach()
            hass.async_create_task(account.close())

    cancel_timer = async_call_later(hass, 60, expire)
    cancel_close = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, expire)
    hass.data[_key(mobile_id)] = claim
