# Configuration

## Account and contract

- **Username** and **Password** are the credentials you use to sign in to EEM Online.
- **Contract number** is the numeric electricity contract number shown in your EEM
  Online account. Add a separate integration entry for each contract you want to monitor.

Select **Reconfigure** on the entry to replace credentials while keeping the same
contract and Energy history. Follow Home Assistant's reauthentication prompt if EEM
rejects your credentials.

## Data updates

Home Assistant fetches the EEM summary and meter readings at setup and every 12 hours.
The EEM dates use Madeira local time, including daylight saving time. Each poll checks
the last seven completed days of daily consumption for delayed data and corrections,
and the last 30 completed days for cumulative meter readings. Recorder stores the daily
consumption history and applies corrections to the same date without double counting.

A meter response with no valid recent reading keeps the latest reading seen since the
integration loaded. Use `reading_date` to check its age. If Home Assistant has just
started and EEM has no usable reading, the sensor shows **Unknown**. The daily sensor
shows **Unknown** when there are no usable days in the current seven-day window.

## Troubleshooting

- **Setup cannot connect.** Sign in to EEM Online in your browser and check that your
  account can open the selected electricity contract. Verify the contract number and
  credentials. If the setup form shows a connection error, submit it again when the
  connection is back. If a temporary connection error prevents an already configured
  contract from loading, Home Assistant retries automatically.
- **One sensor is unavailable.** EEM supplies daily consumption and cumulative readings
  separately. A failure from one source can leave the other sensor usable. Home Assistant
  retries the source on the next poll. Check **Settings > System > Logs** if it persists.
- **The Energy source is missing.** The source appears after the first valid daily value
  arrives and Home Assistant stores it. Check the latest daily consumption sensor and
  search the Energy dashboard sources for **EEM Online `<contract>` consumption**.
- **The Energy history has gaps or dates differ from the portal.** Confirm the day has
  a published nonzero total in EEM Online. Missing days can fill in while they are still
  in the seven-day window. For matching day boundaries, use the `Atlantic/Madeira` time
  zone in Home Assistant. The dashboard groups the imported timestamps by Home
  Assistant's configured time zone.
