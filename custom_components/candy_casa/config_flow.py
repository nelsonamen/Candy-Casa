"""Set up a washer on the LAN or one hOn account for TD and DW appliances."""

from dataclasses import asdict
from uuid import uuid4

import probatio as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession

from .const import CLOUD, DOMAIN, LOCAL
from .session import offer_session
from .sources import (
    CredentialsRejected,
    HonAccount,
    InvalidReading,
    RateLimited,
    Unreachable,
    Washer,
    check_hon_status,
    local_address,
    paired_key,
)

SECRET = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


class CandyCasaFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _editing: config_entries.ConfigEntry | None = None

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=[LOCAL, CLOUD])

    async def async_step_reconfigure(self, user_input=None):
        self._editing = self._get_reconfigure_entry()
        if self._editing.data["source"] == LOCAL:
            return await self.async_step_simplyfi()
        return await self.async_step_hon()

    async def async_step_reauth(self, entry_data):
        self._editing = self._get_reauth_entry()
        return await self.async_step_hon()

    def _existing_key(self, ip: str) -> str:
        # Only called after opt-in. Match just the existing local appliance.
        matches = [
            e
            for e in self.hass.config_entries.async_entries("candy")
            if e.data.get("ip_address") == ip and e.data.get("use_encryption", True)
        ]
        return matches[0].data.get("password", "") if len(matches) == 1 else ""

    async def async_step_simplyfi(self, user_input=None):
        errors = {}
        old = self._editing.data if self._editing else {}
        if user_input is not None:
            try:
                ip = local_address(user_input["ip_address"])
            except ValueError:
                errors["ip_address"] = "invalid_ip"
            else:
                opted_in = user_input.get("reuse_key", False)
                secret = user_input.get("password", "")
                if opted_in and secret:
                    errors["base"] = "choose_key"
                elif opted_in:
                    secret = self._existing_key(ip)
                    if not secret:
                        errors["base"] = "missing_key"
                elif not secret:
                    if old:
                        secret = old["password"]
                    elif self.hass.config_entries.async_entries("candy"):
                        errors["password"] = "key_or_reuse"
                    else:
                        errors["password"] = "key_required"
                name = user_input["name"].strip()
                if not name:
                    errors["name"] = "missing_name"
                if not errors:
                    try:
                        paired_key(secret)
                        washer = Washer(async_get_clientsession(self.hass), ip, secret)
                        await washer.read()
                    except ValueError:
                        errors["password"] = "invalid_key"
                    except InvalidReading:
                        errors["base"] = "invalid_response"
                    except Unreachable:
                        errors["base"] = "cannot_connect"
                    else:
                        uid = f"simplyfi-{ip}"
                        data = {"source": LOCAL, "ip_address": ip, "name": name, "password": secret}
                        if self._editing:
                            if any(
                                e.unique_id == uid and e.entry_id != self._editing.entry_id
                                for e in self._async_current_entries()
                            ):
                                return self.async_abort(reason="already_configured")
                            return self.async_update_reload_and_abort(
                                self._editing,
                                data=data,
                                unique_id=uid,
                                title=name,
                                reason="reconfigure_successful",
                            )
                        await self.async_set_unique_id(uid)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(title=name, data=data)

        pt = self.hass.config.language == "pt"
        default_name = "Máquina de lavar roupa" if pt else "Washing machine"
        current = user_input or old
        schema = {
            vol.Required("name", default=current.get("name", default_name)): str,
            vol.Required(
                "ip_address", description={"suggested_value": current.get("ip_address", "")}
            ): str,
            vol.Optional("password"): SECRET,
        }
        if self.hass.config_entries.async_entries("candy"):
            schema[vol.Optional("reuse_key", default=False)] = bool
        return self.async_show_form(
            step_id="simplyfi", data_schema=vol.Schema(schema), errors=errors
        )

    async def async_step_hon(self, user_input=None):
        old = self._editing.data if self._editing else {}
        if not self._editing:
            await self.async_set_unique_id("hon")
            self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            email = user_input["email"].strip().lower()
            password = user_input["password"]
            if not email or "@" not in email or not password:
                errors["base"] = "invalid_auth"
            elif old and old["email"] != email:
                errors["email"] = "wrong_account"
            else:
                mobile_id = old.get("mobile_id") or str(uuid4())
                session = async_create_clientsession(
                    self.hass, auto_cleanup=False, raise_for_status=check_hon_status
                )
                client = HonAccount(session, email, password, mobile_id)
                handed_off = False
                try:
                    units = await client.discover()
                except CredentialsRejected:
                    errors["base"] = "invalid_auth"
                except RateLimited:
                    errors["base"] = "rate_limited"
                except Unreachable:
                    errors["base"] = "cannot_connect"
                else:
                    if not units:
                        errors["base"] = "no_devices"
                    else:
                        data = {
                            "source": CLOUD,
                            "email": email,
                            "password": password,
                            "mobile_id": mobile_id,
                            "units": [asdict(a) for a in units],
                        }
                        offer_session(self.hass, mobile_id, client, session)
                        handed_off = True
                        if self._editing:
                            reason = (
                                "reauth_successful"
                                if self.source == config_entries.SOURCE_REAUTH
                                else "reconfigure_successful"
                            )
                            return self.async_update_reload_and_abort(
                                self._editing, data=data, reason=reason
                            )
                        return self.async_create_entry(title="hOn", data=data)
                finally:
                    if not handed_off:
                        await client.close()
                        session.detach()
        address = (user_input or old).get("email", "")
        return self.async_show_form(
            step_id="hon",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "email", description={"suggested_value": address}
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
                    ),
                    vol.Required("password"): SECRET,
                }
            ),
        )
