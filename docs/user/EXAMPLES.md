# Compare daily electricity consumption

1. In **Settings > Dashboards > Energy**, add an electricity grid consumption source.
2. Select **EEM Online `<contract>` consumption** and save.
3. Open the **Energy** dashboard and use its date picker to compare completed days in
   kWh. For example, compare two weekends to see how much electricity you used after
   changing when you run a large appliance.

For a quick status view, add **Latest daily consumption** or **Meter reading** to an
Entities card on another dashboard. Open the sensor details to see the date represented
by its value. Use the imported statistic for historical consumption.

## Notify when a completed day exceeds a target

Replace the example sensor ID with yours and choose a threshold in kWh. The
automation checks the latest daily consumption when the sensor's `consumption_date`
changes. It can notify you on consecutive days above the threshold. If several
days arrive together, the sensor shows only the latest one. Filling an older gap
or correcting a value without changing the sensor's date won't trigger an alert.

```yaml
alias: Check daily grid consumption
triggers:
  - trigger: state
    entity_id: sensor.eem_online_123456_latest_daily_consumption
    attribute: consumption_date
conditions:
  - condition: numeric_state
    entity_id: sensor.eem_online_123456_latest_daily_consumption
    above: 15
actions:
  - action: persistent_notification.create
    data:
      title: Daily grid consumption
      message: >-
        EEM reported {{ trigger.to_state.state }} kWh for
        {{ trigger.to_state.attributes.consumption_date }}.
```

## Check a prolonged meter connection failure

Replace the sensor ID with yours. A missing reading with a working connection
leaves the sensor unknown or shows its last reading date. This example only
reacts to a failure that leaves the meter sensor unavailable for 12 hours.

```yaml
alias: Check the EEM meter connection
triggers:
  - trigger: state
    entity_id: sensor.eem_online_123456_meter_reading
    to: unavailable
    for: "12:00:00"
actions:
  - action: persistent_notification.create
    data:
      title: Meter connection unavailable
      message: Check EEM Online and the integration status under Devices & services.
```
