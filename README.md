# EEM Online for Home Assistant

> **Unofficial project.** This community integration is not affiliated with,
> endorsed by, or supported by Empresa de Electricidade da Madeira, S.A. (EEM).
> The EEM name and logo are used only to identify the service with which this
> integration interoperates.

[EEM Online](https://eemonline.eem.pt/) brings electricity consumption from
Empresa de Electricidade da Madeira into Home Assistant. Use it to compare daily
grid consumption in the Energy dashboard and check when EEM last published a
cumulative meter reading.

## Supported contracts

You need an EEM Online account with access to the electricity contract you want to monitor.
The integration reads published data from the portal, so it requires no direct connection
to the meter. Available readings depend on what the portal publishes for that contract.

## Supported functions

- **Latest daily consumption** shows completed daily consumption in kWh. The
  `consumption_date` attribute gives the EEM date in Madeira.
- **Meter reading** shows the latest cumulative reading in kWh. The `reading_date`
  attribute gives the EEM date in Madeira.
- **EEM Online `<contract>` consumption** imports daily history for the Energy
  dashboard. The statistic ID is `eem_online:<contract>_consumption`.

See [polling and troubleshooting](docs/user/CONFIGURATION.md) for what happens when
data is late or unavailable.

## Installation

EEM Online requires Home Assistant 2026.9.2 or newer and HACS 2.0.5 or newer.

### Install through HACS

[![Open your Home Assistant instance and open the EEM Online repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zewelor&repository=ha-eem-pt&category=integration)

1. Select the button above and open the link in your Home Assistant instance.
2. In HACS, select **Download**.
3. Restart Home Assistant.

If the button does not open the repository, add it manually:

1. Open HACS and select the three-dot menu in the top-right corner.
2. Select **Custom repositories**.
3. Enter `https://github.com/zewelor/ha-eem-pt` and select **Integration** as the
   category.
4. Select **Add**, open **EEM Online**, and select **Download**.
5. Restart Home Assistant.

### Add the integration

[![Open your Home Assistant instance and start setting up EEM Online](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eem_online)

Select the button above, or open **Settings > Devices & services > Add integration**
and search for **EEM Online**.

Enter your [EEM Online account and contract details](docs/user/CONFIGURATION.md). The
integration validates the credentials and checks the contract before creating the entry.

To monitor another contract from the same EEM Online account, add the integration again
with the same credentials and the other contract number. Home Assistant keeps each
contract as an independent integration entry with its own sensors and Energy statistic.

## Energy dashboard

Open **Settings > Dashboards > Energy**, add an electricity grid consumption source,
and select the statistic named **EEM Online `<contract>` consumption**. The dashboard
uses the imported historical statistic. Add it once per contract to avoid double
counting. See the [Energy dashboard and automation examples](docs/user/EXAMPLES.md).

## Known limitations

- The portal publishes readings with a delay. Use them for daily review and historical
  comparisons. Live usage requires another source.
- The integration interprets the sum of the three tariff periods as kWh for the date
  shown by EEM. It ignores zero totals because they may be placeholders. If a day
  already has a stored value, that value stays in the history. Otherwise, the day
  remains a gap.
- History comes from the rolling seven-day summary. Missing days older than this window
  remain gaps. Fifteen-minute data, individual meter registers, production, export,
  prices, and billing are outside the integration's scope.
- The portal has no supported public API. Portal changes may temporarily interrupt
  collection.

## Removal

1. In **Settings > Dashboards > Energy**, remove the EEM Online grid source for the
   contract if you no longer want it in the dashboard.
2. In **Settings > Devices & services**, open the EEM Online entry menu for that
   contract and select **Delete**. This removes its device and sensors. Imported
   statistics remain in Home Assistant's recorder.
3. If you have removed all EEM Online entries and want to uninstall the integration,
   remove EEM Online in HACS and restart Home Assistant.

To keep your past energy readings, leave the recorder statistics in place.
If you also want to **permanently delete** a contract's imported history, first
back up Home Assistant. After removing the entry, open **Developer tools > Statistics**
and search for `eem_online:<contract_number>_consumption` using your own contract
number. Enter selection mode, select only that statistic, check the contract
number again and confirm deletion. This last step is optional.

## Development

The project structure and development tooling are based on the
[HACS Integration Blueprint](https://github.com/jpawlowski/hacs.integration_blueprint).

```bash
script/setup/bootstrap
script/lint
script/type-check
script/hassfest
script/test
```
