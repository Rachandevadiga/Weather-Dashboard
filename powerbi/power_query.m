// ============================================================================
// Phase 3 - Step 1: Power Query (M) Scripts for Power BI Desktop
// Data Source: R:\Whether-Dashboard\data\cleaned\weather_clean.csv
// ============================================================================

// ----------------------------------------------------------------------------
// 1. Fact Table: weather
//    In Power BI Desktop: Home -> Get Data -> Text/CSV -> select weather_clean.csv
//    -> Transform Data -> Rename query to "weather" -> Advanced Editor
// ----------------------------------------------------------------------------
let
    Source = Csv.Document(
        File.Contents("R:\Whether-Dashboard\data\cleaned\weather_clean.csv"),
        [Delimiter=",", Columns=20, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"city", type text},
        {"date", type date},
        {"latitude", type number},
        {"longitude", type number},
        {"elevation", type number},
        {"temperature_max", type number},
        {"temperature_min", type number},
        {"precipitation", type number},
        {"wind_speed_max", type number},
        {"year", Int64.Type},
        {"month", Int64.Type},
        {"day", Int64.Type},
        {"day_name", type text},
        {"temp_range", type number},
        {"temperature_mean", type number},
        {"feels_like_category", type text},
        {"is_rainy_day", type logical},
        {"rolling_7d_avg_temp", type number},
        {"season", type text},
        {"heatwave_flag", type logical}
    })
in
    ChangedTypes


// ----------------------------------------------------------------------------
// 2. Dimension Table: cities (Star Schema)
//    In Power Query: Right-click "weather" query -> Reference -> Rename to "cities"
//    -> Open Advanced Editor and paste below:
// ----------------------------------------------------------------------------
let
    Source = weather,
    SelectedColumns = Table.SelectColumns(Source, {"city", "latitude", "longitude", "elevation"}),
    DistinctCities = Table.Distinct(SelectedColumns, {"city"})
in
    DistinctCities


// ----------------------------------------------------------------------------
// 3. Dimension Table: calendar (Time Dimension for proper Month sorting)
//    In Power Query: Home -> New Source -> Blank Query -> Rename to "calendar"
//    -> Open Advanced Editor and paste below:
// ----------------------------------------------------------------------------
let
    StartDate = #date(2024, 1, 1),
    EndDate = #date(2024, 12, 31),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    DateTable = Table.FromList(DateList, Splitter.SplitByNothing(), {"date"}, null, ExtraValues.Error),
    ChangedType = Table.TransformColumnTypes(DateTable, {{"date", type date}}),
    AddYear = Table.AddColumn(ChangedType, "year", each Date.Year([date]), Int64.Type),
    AddMonthNum = Table.AddColumn(AddYear, "month_num", each Date.Month([date]), Int64.Type),
    AddMonthName = Table.AddColumn(AddMonthNum, "month_name", each Date.ToText([date], "MMM"), type text),
    AddQuarter = Table.AddColumn(AddMonthName, "quarter", each "Q" & Number.ToText(Date.QuarterOfYear([date])), type text)
in
    AddQuarter
