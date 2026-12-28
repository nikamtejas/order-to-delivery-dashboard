// Function: load one exported CSV (UTF-8, comma separated, header row)
(fileName as text) as table =>
let
    Source = Csv.Document(
        File.Contents(DataFolder & fileName),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
