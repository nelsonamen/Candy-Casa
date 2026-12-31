"""Boot real Home Assistant Core with a private temporary config and simulated sources."""

import logging
from pathlib import Path
from shutil import copytree
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiohttp.resolver import ThreadedResolver
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from homeassistant.setup import async_setup_component

from custom_components.candy_casa import coordinator
from custom_components.candy_casa.const import DOMAIN
from custom_components.candy_casa.cycle import Reading
from custom_components.candy_casa.sources import (
    Appliance,
    CredentialsRejected,
    HonAccount,
    InvalidReading,
    Unreachable,
    Washer,
)

TD = Appliance("TD", "02-00-00-00-00-01", "ROE H8A2TE-S", "Dryer", "Candy")
DW = Appliance("DW", "02-00-00-00-00-02", "CF 4B7F0X", "Dishwasher", "Candy")
OWNER = {"email": "test@example.invalid", "password": "simulation"}
LOCAL = {"name": "Washer", "ip_address": "192.168.10.201", "password": "0" * 16}


async def setup_form(hass, method):
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": "user"})
    assert menu["menu_options"] == ["simplyfi", "hon"]
    return await flow.async_configure(menu["flow_id"], {"next_step_id": method})


@pytest.fixture
async def home(tmp_path, monkeypatch):
    copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    # Keep the test isolated from multicast DNS and real endpoints.
    monkeypatch.setattr(
        "homeassistant.helpers.aiohttp_client._async_get_or_create_resolver",
        lambda hass: ThreadedResolver(),
    )
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    try:
        await loader.async_get_custom_components(hass)
        assert await bootstrap.async_load_base_functionality(hass)
        assert await async_setup_component(hass, "homeassistant", {})
        assert await async_setup_component(hass, "sensor", {})
        await hass.async_start()
        yield hass
    finally:
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state == config_entries.ConfigEntryState.LOADED:
                await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_stop(force=True)


async def test_two_connections_three_appliances_and_six_sensors(home, monkeypatch, caplog):
    read = AsyncMock(return_value=Reading("ready", 3600))
    monkeypatch.setattr(Washer, "read", read)
    discover = AsyncMock(return_value=[TD, DW])
    monkeypatch.setattr(HonAccount, "discover", discover)
    cloud_read = AsyncMock(
        side_effect=lambda unit: (
            Reading("ready", 9000) if unit.kind == "TD" else Reading("running", 3540)
        )
    )
    monkeypatch.setattr(HonAccount, "read", cloud_read)
    flow = home.config_entries.flow
    frm = await setup_form(home, "simplyfi")
    local = await flow.async_configure(frm["flow_id"], LOCAL)
    assert local["type"] == "create_entry"
    await home.async_block_till_done()
    frm = await setup_form(home, "hon")
    cloud = await flow.async_configure(frm["flow_id"], OWNER)
    assert cloud["type"] == "create_entry"
    await home.async_block_till_done()

    entries = home.config_entries.async_entries(DOMAIN)
    assert len(entries) == 2
    assert all(e.state == config_entries.ConfigEntryState.LOADED for e in entries)
    devices = [
        device
        for e in entries
        for device in dr.async_entries_for_config_entry(dr.async_get(home), e.entry_id)
    ]
    entities = [
        entity
        for e in entries
        for entity in er.async_entries_for_config_entry(er.async_get(home), e.entry_id)
    ]
    assert len(devices) == 3 and len(entities) == 6
    assert all(entity.domain == "sensor" for entity in entities)
    assert all(sum(x.device_id == dev.id for x in entities) == 2 for dev in devices)
    assert len({x.unique_id for x in entities}) == 6
    assert cloud_read.await_count == 2 and discover.await_count == 1
    assert home.states.get("sensor.dryer_state").state == "ready"
    assert home.states.get("sensor.dryer_progress").state == "0"
    assert home.states.get("sensor.dryer_progress").attributes["estimated_end"] is None
    assert home.states.get("sensor.dishwasher_state").state == "running"
    assert home.states.get("sensor.dishwasher_progress").attributes["remaining_minutes"] == 59
    assert "program" not in repr(home.states.async_all("sensor")).lower()

    # Each reader is shared between state and progress. Drive the clock manually.
    washer = local["result"].runtime_data[0]
    clock = SimpleNamespace(now=10000.0)
    monkeypatch.setattr(coordinator, "time", lambda: clock.now)
    read.reset_mock()
    read.return_value = Reading("running", 600)
    await washer.async_refresh()
    assert read.await_count == 1
    assert washer.update_interval.total_seconds() == 15
    clock.now += 300
    read.return_value = Reading("running", 300)
    await washer.async_refresh()
    assert home.states.get("sensor.washer_progress").state == "50"
    read.side_effect = Unreachable
    clock.now += 15
    await washer.async_refresh()
    assert home.states.get("sensor.washer_progress").attributes["stale"] is True
    assert home.states.get("sensor.washer_progress").attributes["estimated_end"] is None
    clock.now += 135
    await washer.async_refresh()
    assert home.states.get("sensor.washer_progress").state == "50"
    assert not washer.retry.warned
    with caplog.at_level(logging.WARNING):
        clock.now += 45
        await washer.async_refresh()
        assert home.states.get("sensor.washer_progress").state == "unavailable"
        assert home.states.get("sensor.washer_state").state == "unavailable"
        clock.now += 60
        await washer.async_refresh()
    assert sum("No valid status" in r.message for r in caplog.records) == 1
    assert home.states.get("sensor.dishwasher_state").state == "running"
    read.side_effect = None
    read.return_value = Reading("running", 45)
    await washer.async_refresh()
    assert home.states.get("sensor.washer_state").state == "running"
    read.return_value = Reading("finished")
    await washer.async_refresh()
    assert home.states.get("sensor.washer_progress").state == "100"
    assert home.states.get("sensor.washer_state").state == "finished"

    dup = await setup_form(home, "hon")
    assert dup["type"] == "abort" and dup["reason"] == "already_configured"
    frm = await setup_form(home, "simplyfi")
    dup = await flow.async_configure(frm["flow_id"], LOCAL)
    assert dup["reason"] == "already_configured"
    for entry in entries:
        assert await home.config_entries.async_unload(entry.entry_id)
    # HA keeps unavailable placeholders for registered entities until removal.
    assert all(s.state == "unavailable" for s in home.states.async_all("sensor"))
    for entry in entries:
        await home.config_entries.async_remove(entry.entry_id)
    await home.async_block_till_done()
    assert not home.states.async_all("sensor")


async def test_restart_mid_cycle_and_after_completion(home, monkeypatch):
    clock = SimpleNamespace(now=10000.0)
    monkeypatch.setattr(coordinator, "time", lambda: clock.now)
    reader = AsyncMock(return_value=Reading("running", 600))
    monkeypatch.setattr(Washer, "read", reader)
    frm = await setup_form(home, "simplyfi")
    result = await home.config_entries.flow.async_configure(frm["flow_id"], LOCAL)
    await home.async_block_till_done()
    entry = result["result"]
    clock.now += 300
    reader.return_value = Reading("running", 300)
    await entry.runtime_data[0].async_refresh()
    assert home.states.get("sensor.washer_progress").state == "50"
    clock.now += 30
    reader.return_value = Reading("running", 270)
    assert await home.config_entries.async_reload(entry.entry_id)
    await home.async_block_till_done()
    assert home.states.get("sensor.washer_progress").state == "55"
    clock.now += 270
    reader.return_value = Reading("finished")
    await entry.runtime_data[0].async_refresh()
    assert home.states.get("sensor.washer_progress").state == "100"
    assert await home.config_entries.async_reload(entry.entry_id)
    await home.async_block_till_done()
    assert home.states.get("sensor.washer_state").state == "off"
    assert home.states.get("sensor.washer_progress").state == "0"


@pytest.mark.parametrize("initial", ["off", "ready"])
async def test_idle_washer_is_quiet(home, monkeypatch, caplog, initial):
    clock = SimpleNamespace(now=10000.0)
    monkeypatch.setattr(coordinator, "time", lambda: clock.now)
    reader = AsyncMock(return_value=Reading(initial))
    monkeypatch.setattr(Washer, "read", reader)
    frm = await setup_form(home, "simplyfi")
    result = await home.config_entries.flow.async_configure(frm["flow_id"], LOCAL)
    await home.async_block_till_done()
    device = result["result"].runtime_data[0]
    reader.side_effect = Unreachable
    with caplog.at_level(logging.WARNING):
        for delta in (0, 10, 30, 59, 60, 75, 180, 720):
            clock.now = 10000 + delta
            await device.async_refresh()
            state = home.states.get("sensor.washer_state")
            estimated = initial == "ready" and delta >= 60
            assert state.state == ("off" if estimated else initial)
            assert state.attributes["estimated"] is estimated
            assert state.attributes["stale"] is True
            interval = 10 if state.state == "ready" else 15
            if delta >= 180:
                interval = 60 if delta >= 600 else 30
            assert device.update_interval.total_seconds() == interval
            assert device.cycle.last_state == initial
    assert not any("No valid status" in r.message for r in caplog.records)
    assert home.states.get("sensor.washer_progress").state == "0"
    for entity in ("sensor.washer_state", "sensor.washer_progress"):
        assert home.states.get(entity).attributes["stale"] is True
    assert device.update_interval.total_seconds() == 60
    reader.side_effect = None
    reader.return_value = Reading("ready", 3600)
    await device.async_refresh()
    assert home.states.get("sensor.washer_state").state == "ready"
    assert home.states.get("sensor.washer_state").attributes["stale"] is False
    assert home.states.get("sensor.washer_state").attributes["estimated"] is False
    assert device.update_interval.total_seconds() == 10


async def test_offline_start_without_cycle(home, monkeypatch):
    reader = AsyncMock(return_value=Reading("ready"))
    monkeypatch.setattr(Washer, "read", reader)
    frm = await setup_form(home, "simplyfi")
    result = await home.config_entries.flow.async_configure(frm["flow_id"], LOCAL)
    await home.async_block_till_done()
    entry = result["result"]
    reader.side_effect = Unreachable
    assert await home.config_entries.async_reload(entry.entry_id)
    await home.async_block_till_done()
    device = entry.runtime_data[0]
    state = home.states.get("sensor.washer_state")
    assert state.state == "off"
    assert state.attributes["estimated"] is True
    assert state.attributes["stale"] is True
    assert home.states.get("sensor.washer_progress").state == "0"
    assert device.update_interval.total_seconds() == 15
    assert device.cycle.last_state is None
    reader.side_effect = InvalidReading
    await device.async_refresh()
    assert home.states.get("sensor.washer_state").state == "unavailable"
    reader.side_effect = None
    reader.return_value = Reading("running", 600)
    await device.async_refresh()
    state = home.states.get("sensor.washer_state")
    assert state.state == "running"
    assert state.attributes["estimated"] is False
    assert state.attributes["stale"] is False


@pytest.mark.parametrize("gap", [240, 720])
async def test_old_checkpoint_stays_unavailable_until_live_reply(home, monkeypatch, gap):
    clock = SimpleNamespace(now=10000.0)
    monkeypatch.setattr(coordinator, "time", lambda: clock.now)
    reader = AsyncMock(return_value=Reading("running", 600))
    monkeypatch.setattr(Washer, "read", reader)
    frm = await setup_form(home, "simplyfi")
    result = await home.config_entries.flow.async_configure(frm["flow_id"], LOCAL)
    await home.async_block_till_done()
    entry = result["result"]
    clock.now += gap
    reader.side_effect = Unreachable
    assert await home.config_entries.async_reload(entry.entry_id)
    await home.async_block_till_done()
    assert home.states.get("sensor.washer_state").state == "unavailable"
    reader.side_effect = None
    reader.return_value = Reading("running", 360)
    await entry.runtime_data[0].async_refresh()
    assert home.states.get("sensor.washer_state").state == "running"
    expected = "40" if gap == 240 else "0"
    assert home.states.get("sensor.washer_progress").state == expected


async def test_form_errors_reuse_and_local_reconfigure(home, monkeypatch):
    entries = home.config_entries
    original = entries.async_entries
    old = SimpleNamespace(data={**LOCAL, "use_encryption": True})
    monkeypatch.setattr(
        entries,
        "async_entries",
        lambda domain=None, *a, **kw: [old] if domain == "candy" else original(domain, *a, **kw),
    )
    reader = AsyncMock(return_value=Reading("ready", 60))
    monkeypatch.setattr(Washer, "read", reader)
    flow = entries.flow
    result = await setup_form(home, "simplyfi")
    fid = result["flow_id"]
    pair = {"name": "Washer", "ip_address": LOCAL["ip_address"]}
    for inputs, expected in [
        ({**pair, "ip_address": "127.0.0.1"}, "invalid_ip"),
        (pair, "key_or_reuse"),
        ({**pair, "ip_address": "192.168.10.202", "reuse_key": True}, "missing_key"),
        ({**LOCAL, "reuse_key": True}, "choose_key"),
    ]:
        frm = await flow.async_configure(fid, inputs)
        assert expected in frm["errors"].values()
    assert reader.await_count == 0
    result = await flow.async_configure(fid, {**pair, "reuse_key": True})
    await home.async_block_till_done()
    created = result["result"]
    assert created.data["password"] == LOCAL["password"]
    initial_id = created.entry_id
    form = await flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": initial_id})
    result = await flow.async_configure(form["flow_id"], {**pair, "ip_address": "192.168.10.202"})
    await home.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert created.entry_id == initial_id
    assert created.data["ip_address"] == "192.168.10.202"
    assert old.data["ip_address"] == LOCAL["ip_address"]
    assert len(home.states.async_all("sensor")) == 2


async def test_hon_auth_and_languages(home, monkeypatch):
    search = AsyncMock(side_effect=[CredentialsRejected(), Unreachable(), []])
    monkeypatch.setattr(HonAccount, "discover", search)
    form = await setup_form(home, "hon")
    for error in ("invalid_auth", "cannot_connect", "no_devices"):
        r = await home.config_entries.flow.async_configure(form["flow_id"], OWNER)
        assert r["errors"]["base"] == error
    home.config_entries.flow.async_abort(form["flow_id"])
    for locale, word in [("pt", "A trabalhar"), ("en", "Running")]:
        strings = await translation.async_get_translations(home, locale, "entity", {DOMAIN})
        assert strings["component.candy_casa.entity.sensor.cycle_state.state.running"] == word


async def test_hon_shares_session_and_recovers_independently(home, monkeypatch):
    logins = []
    reads = []
    offline = {"TD"}

    async def discover(account):
        logins.append(account)
        return [TD, DW]

    async def read(account, appliance):
        reads.append(account)
        if appliance.kind in offline:
            raise Unreachable
        return Reading("running", 1200)

    monkeypatch.setattr(HonAccount, "discover", discover)
    monkeypatch.setattr(HonAccount, "read", read)
    form = await setup_form(home, "hon")
    result = await home.config_entries.flow.async_configure(form["flow_id"], OWNER)
    await home.async_block_till_done()
    assert len(logins) == 1 and reads == [logins[0], logins[0]]
    assert home.states.get("sensor.dryer_state").state == "unavailable"
    assert home.states.get("sensor.dishwasher_state").state == "running"
    entry = result["result"]
    original = entry.data["mobile_id"]
    offline.clear()
    await entry.runtime_data[0].async_refresh()
    assert home.states.get("sensor.dryer_state").state == "running"
    assert reads[-1] is logins[0]
    flow = home.config_entries.flow
    auth = await flow.async_init(
        DOMAIN, context={"source": "reauth", "entry_id": entry.entry_id}, data=entry.data
    )
    wrong = await flow.async_configure(auth["flow_id"], {**OWNER, "email": "other@example.invalid"})
    assert wrong["errors"]["email"] == "wrong_account"
    done = await flow.async_configure(auth["flow_id"], {**OWNER, "password": "simulated-change"})
    await home.async_block_till_done()
    assert done["reason"] == "reauth_successful"
    assert entry.data["mobile_id"] == original
    assert len(logins) == 2 and reads[-2:] == [logins[1], logins[1]]
    assert len(home.states.async_all("sensor")) == 4
    assert not any(str(k).startswith("candy_casa.setup.") for k in home.data)


async def test_finished_standby_reconnect_and_diagnostics(home, monkeypatch):
    from custom_components.candy_casa.diagnostics import async_get_config_entry_diagnostics

    clock = SimpleNamespace(now=10000.0)
    monkeypatch.setattr(coordinator, "time", lambda: clock.now)
    reader = AsyncMock(return_value=Reading("running", 600))
    monkeypatch.setattr(Washer, "read", reader)
    form = await setup_form(home, "simplyfi")
    flow = home.config_entries.flow
    no_key = await flow.async_configure(form["flow_id"], {**LOCAL, "password": ""})
    assert no_key["errors"]["password"] == "key_required"
    reader.assert_not_awaited()
    result = await flow.async_configure(form["flow_id"], LOCAL)
    await home.async_block_till_done()
    entry = result["result"]
    device = entry.runtime_data[0]
    clock.now += 300
    reader.return_value = Reading("finished")
    await device.async_refresh()
    assert device.data.state == "finished" and device.data.percent == 100
    reader.side_effect = Unreachable
    for delta, delay in [(0, 60), (59, 60), (60, 15), (180, 30), (600, 60)]:
        clock.now = 10360 + delta
        await device.async_refresh()
        assert device.data.stale
        assert device.data.estimated == (delta >= 60)
        assert device.update_interval.total_seconds() == delay
        assert home.states.get("sensor.washer_state").state == ("finished" if delta < 60 else "off")
        assert home.states.get("sensor.washer_progress").state == ("100" if delta < 60 else "0")

    before = reader.await_count
    report = await async_get_config_entry_diagnostics(home, entry)
    assert reader.await_count == before
    assert LOCAL["password"] not in repr(report) and LOCAL["ip_address"] not in repr(report)
    info = report["devices"][0]
    assert info["consecutive_failures"] == 5
    assert info["last_success_utc"] == "1970-01-01T02:51:40+00:00"
    assert 0 <= info["estimated_next_poll_in_seconds"] <= 60
    assert len(home.states.async_all("sensor")) == 2

    reader.side_effect = None
    for reading, expected in [
        (Reading("finished"), "off"),
        (Reading("ready"), "ready"),
        (Reading("running", 300), "running"),
        (Reading("finished"), "finished"),
    ]:
        clock.now += 60
        reader.return_value = reading
        await device.async_refresh()
        assert device.data.state == expected
        assert not device.data.estimated and not device.data.stale
        assert device.retry.attempts == 0
