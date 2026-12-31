<img alt="" src="custom_components/candy_casa/brand/icon.png" width="72" align="right">

# Candy Casa

**English** · [Português (Portugal)](README.pt-PT.md) · [Changes](CHANGELOG.md)

[![Open Candy Casa in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nelsonamen&repository=Candy-Casa&category=integration) [![Add Candy Casa to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=candy_casa)

Install Candy Casa through HACS, restart Home Assistant, then use the second button to add the integration.

Follow a washer, tumble dryer and dishwasher in Home Assistant. Each appliance gets just **State** and **Progress**. Candy Casa reads cycle data directly from the washer or through hOn. It has no energy meter dependency, appliance controls or program entity.

**0.1.5 · Test build** for Home Assistant 2026.12 or later. Tested on isolated Core 2026.12.4 with simulated appliance and account responses. Compatibility with each physical model still needs a full cycle test.

| Appliance | Connection | Normal polling |
| --- | --- | --- |
| Simply-Fi washer | Local network, private IPv4 address and pairing key | 10 s ready, 15 s off or running, 30 s paused, 60 s otherwise |
| Tumble dryer, type TD | Internet via hOn | 60 s |
| Dishwasher, type DW | Same hOn account over the Internet | 60 s |

The local connection can run on its own without an hOn account once the integration and its dependencies are installed. One appliance can go offline while the others keep updating. An hOn outage can affect both cloud devices.

## Get started

1. Extract the project. For a manual install, copy only `custom_components/candy_casa` to `/config/custom_components/candy_casa` on your Home Assistant system. Check that `manifest.json` is directly inside that directory.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → Candy Casa**.
3. Choose **Washing machine · Local Simply-Fi** while the washer is awake and reachable on the LAN. Enter its private IP and 16-character local pairing key. If a compatible Candy Simply-Fi entry already exists, you can leave the key field empty and check the reuse option. The key is copied only with your opt-in and exactly one compatible entry at the same IP.
4. Add **Candy Casa** again. Choose **Tumble dryer and dishwasher · hOn account**. Enter credentials directly in Home Assistant. The integration discovers TD and DW appliances on that account. A local washer, a dryer and a dishwasher give **three devices and six sensors**.

Use **Reconfigure** on the appropriate connection to change the washer IP or discover new account appliances. Home Assistant stores access details in its config entries. Keep backups private and credentials outside the project.

### Custom repository installation

Use `https://github.com/nelsonamen/Candy-Casa` in the Marketplace or HACS under **Integration**. Install Candy Casa with the manager, restart and continue from step 2. Choose a single installation method. See [repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).

## Read the sensors

| Display | Automation value | Progress |
| --- | --- | --- |
| Off | `off` | 0% |
| Ready | `ready` | 0%, even with a duration selected |
| Running | `running` | Estimated up to 99% when timing data is available |
| Paused | `paused` | Last available estimate |
| Finished | `finished` | 100% after confirmed completion of an observed cycle |
| Error | `error` | Unknown |

Progress divides observed running time by the sum of that time and the remaining time. It excludes detected pauses and never moves backwards during a cycle. If monitoring starts partway through a cycle, its start time is approximate. With no valid duration the sensor holds its last percentage or stays unknown.

Progress includes `remaining_minutes` and `estimated_end` attributes. The latter is a UTC timestamp calculated only from a fresh running state. A ready dryer with 150 minutes selected stays at 0% with no estimated end.

A short restart can recover an active cycle from a checkpoint up to ten minutes old. Candy Casa saves on activity changes and every five minutes during a cycle. A stale completion indication at startup does not trigger a new finish.

## Connection losses and notifications

- During a brief gap, both sensors retain their last available reading with `stale` set to true and the estimated end cleared.
- When starting without a saved cycle, an unreachable Simply-Fi washer shows Off and 0% with `estimated: true` on the state and `stale: true` on both sensors. A network outage can also cause this estimate.
- After 60 seconds without a response from the first failed poll in `ready`, the Simply-Fi washer shows `off` with `estimated: true` and `stale: true`. A Wi-Fi outage can also cause this indication.
- After confirmed completion, Simply-Fi keeps 100% for 60 seconds from the first missed reply, then shows Off (estimated) and 0%. A retained completion code on reconnection does not repeat the notification.
- While the washer shows Off and remains unreachable, retries slow from 15 to 30 seconds after three minutes and to 60 seconds after ten minutes. The first valid response restores normal polling.
- In other cases, once three minutes have passed, the next failed check marks both sensors unavailable. Retry intervals grow up to five minutes. Candy Casa stays quiet when an idle local appliance stops responding. During an active cycle it issues one warning per prolonged outage.
- Polling recovers automatically. A lost connection never confirms completion.
- Existing automations remain unchanged. Other active integrations continue polling and may still issue their own warnings.
## Diagnostics

Choose **Download diagnostics** from the Candy Casa entry menu. The report lists the last successful reading since entry startup (UTC), consecutive failures, state, estimated and stale flags, polling interval and estimated seconds until the next poll. It excludes credentials and IP addresses. It creates no sensors and sends no appliance requests.

## Check before switching over

1. Keep current notifications active while comparing each appliance panel to its new state before and during a full cycle.
2. Check that selecting a duration leaves progress at zero, pausing holds the percentage and completion produces `finished` and 100%. A machine that powers down before reporting completion may never confirm the finish.
3. For an end-of-cycle notification, use transitions from `running` or `paused` to `finished`. Ignore readings where `stale` is true. Entity IDs depend on language and device names.
4. Check dashboards, templates and notifications referencing old entities before disabling an existing integration. To stop the trial, disable only the Candy Casa entries.

## Development

Open the folder containing `hacs.json` in VS Code. See the [development guide](DEVELOPMENT.md) for testing and future release steps. The hOn connection uses [pyhon-revived](https://github.com/mmalolepszy/pyhon-revived). Candy Casa is an independent project with no affiliation to Candy or Haier.
