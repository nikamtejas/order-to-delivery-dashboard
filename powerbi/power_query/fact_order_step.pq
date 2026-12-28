let
    Source = _LoadCsv("fact_order_step.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"order_id", Int64.Type}, {"step_no", Int64.Type}, {"step_name", type text},
            {"planned_date", type date}, {"actual_date", type date}, {"status", type text},
            {"variance_days", Int64.Type}, {"snapshot_date", type date}
        },
        "en-US"
    )
in
    Typed
