let
    Source = _LoadCsv("fact_order.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"order_id", Int64.Type}, {"po_number", type text}, {"project_code", type text},
            {"vendor", type text}, {"country", type text}, {"shipment_mode", type text},
            {"fulfill_via", type text}, {"product_group", type text}, {"sub_classification", type text},
            {"item_description", type text}, {"quantity", Int64.Type}, {"value_usd", type number},
            {"scheduled_date", type date}, {"order_start_date", type date},
            {"start_date_estimated", type logical}, {"quote_date", type date}, {"po_date", type date},
            {"delivered_date", type date}, {"recorded_date", type date}, {"is_open", type logical},
            {"days_to_scheduled", Int64.Type}, {"delay_days", Int64.Type}, {"delivered_late", type logical},
            {"current_step_no", Int64.Type}, {"current_step", type text}, {"current_step_status", type text},
            {"risk_level", type text}, {"risk_score", Int64.Type}, {"risk_reasons", type text},
            {"lane_late_rate_12m", type number}, {"country_late_rate_12m", type number},
            {"rule_lane_history", type logical}, {"rule_country_history", type logical},
            {"flag_po_late", type logical}, {"snapshot_date", type date}
        },
        "en-US"
    )
in
    Typed
