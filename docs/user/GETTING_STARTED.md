# Getting started

> **Unofficial project.** This community integration is not affiliated with,
> endorsed by, or supported by Empresa de Electricidade da Madeira, S.A. (EEM).
> The EEM name and logo are used only to identify the service with which this
> integration interoperates.

Follow the [HACS installation steps](../../README.md#installation), then add **EEM Online**
from **Settings > Devices & services**. The setup form asks for the EEM Online username,
password, and numeric contract number.

After setup, the integration creates one service device with two sensors:

- **Latest daily consumption**, whose `consumption_date` attribute identifies the
  operator day represented by the value;
- **Meter reading**, whose `reading_date` attribute identifies the date of the latest
  cumulative EEM reading.

After EEM returns a completed day with usable consumption data, the integration creates
the external statistic `eem_online:<contract>_consumption`. Select that statistic as grid
consumption in the [Energy dashboard](EXAMPLES.md).
