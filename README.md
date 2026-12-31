<img alt="" src="custom_components/candy_casa/brand/icon.png" width="72" align="right">

# Candy Casa

**English** · [Português (Portugal)](README.pt-PT.md) · [Changes](CHANGELOG.md)

Track washing machine, tumble dryer and dishwasher cycles in Home Assistant without energy meters. Each appliance has two sensors, **State** and **Progress**.

**Home Assistant 2026.12 or later** · [Test build 0.1.5](https://github.com/nelsonamen/Candy-Casa/releases/tag/0.1.5)

## Installation

[![Open Candy Casa in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nelsonamen&repository=Candy-Casa&category=integration) [![Add Candy Casa to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=candy_casa)

1. Use the first button to install Candy Casa through HACS.
2. Restart Home Assistant.
3. Use the second button to add the integration.

<details>
<summary>Marketplace and manual installation</summary>

- **Marketplace** — Add `https://github.com/nelsonamen/Candy-Casa` as a custom repository in the **Integration** category and install Candy Casa.
- **Manual installation** — Extract the release ZIP and copy `custom_components/candy_casa` to `/config/custom_components/candy_casa`.

For either method, continue from step 2.

</details>

## Setup

- **Washing machine · Local Simply-Fi** — With the washer on, enter its local IPv4 address and 16-character pairing key. If you already have a compatible Simply-Fi entry at the same IP, you can choose to reuse its key.
- **Tumble dryer and dishwasher · hOn** — Sign in to your hOn account to discover your appliances.

If you use both connections, add Candy Casa once for each.

## Sensors

| State | Automation value | Progress |
| --- | --- | --- |
| Off | `off` | 0% |
| Ready | `ready` | 0% |
| Running | `running` | Estimated up to 99% |
| Paused | `paused` | Last available estimate |
| Finished | `finished` | 100% when confirmed |
| Error | `error` | Unknown |

When available, **Progress** also shows the minutes remaining (`remaining_minutes`) and estimated finish time (`estimated_end`, in UTC).

---

[Development guide](DEVELOPMENT.md) · [pyhon-revived](https://github.com/mmalolepszy/pyhon-revived)

Independent project with no affiliation to Candy or Haier.
