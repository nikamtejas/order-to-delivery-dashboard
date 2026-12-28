// One query per dimension table; create each as its own query in Power BI.

// dim_date
let
    Source = _LoadCsv("dim_date.csv"),
    Typed = Table.TransformColumnTypes(Source, {
        {"date", type date}, {"date_key", Int64.Type}, {"year", Int64.Type}, {"quarter", type text},
        {"month_no", Int64.Type}, {"month", type text}, {"year_month", type text}, {"iso_week", Int64.Type}
    }, "en-US")
in
    Typed

// dim_vendor
let
    Source = _LoadCsv("dim_vendor.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"vendor", type text}, {"orders_in_scope", Int64.Type}}, "en-US")
in
    Typed

// dim_country
let
    Source = _LoadCsv("dim_country.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"country", type text}}, "en-US")
in
    Typed

// dim_step
let
    Source = _LoadCsv("dim_step.csv"),
    Typed = Table.TransformColumnTypes(Source, {{"step_no", Int64.Type}, {"step_name", type text}}, "en-US")
in
    Typed

// dim_status
let
    Source = _LoadCsv("dim_status.csv"),
    Typed = Table.TransformColumnTypes(Source, {
        {"status", type text}, {"status_sort", Int64.Type}, {"status_group", type text}, {"color", type text}
    }, "en-US")
in
    Typed

// dim_risk_level
let
    Source = _LoadCsv("dim_risk_level.csv"),
    Typed = Table.TransformColumnTypes(Source, {
        {"risk_level", type text}, {"risk_sort", Int64.Type}, {"color", type text}, {"meaning", type text}
    }, "en-US")
in
    Typed

// rule_backtest
let
    Source = _LoadCsv("rule_backtest.csv"),
    Typed = Table.TransformColumnTypes(Source, {
        {"risk_level", type text}, {"orders", Int64.Type}, {"late", Int64.Type},
        {"late_rate", type number}, {"lift", type number}, {"period", type text}
    }, "en-US")
in
    Typed
