let
    Source = _LoadCsv("fact_snapshot_trend.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"risk_level", type text}, {"current_step", type text}, {"open_orders", Int64.Type},
            {"open_value_usd", type number}, {"snapshot_date", type date}
        },
        "en-US"
    )
in
    Typed
