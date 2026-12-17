"""Expressions of the Switzerland demo model, with what PyDAX must read in each of them.

They were compared with the uses that the engine of Power BI reports for the same expressions (DISCOVER_CALC_DEPENDENCY).
Some of them are shortened here. PyDAX only reads the text, so there are three differences:
- The engine also reports the table of each column.
- It names the table of a [Measure] or [Column] that is written without one.
- For a date hierarchy it reports the hidden date table instead of the date column.
"""
import pytest

from .dax_example import Example, expected, parameters, read

EXAMPLES = [
    Example(
        name="unused variables and two filters",
        dax="""
            VAR UnusedVar1 = 123
            VAR SalesPerCustomer = SUM(factCopy[temp_c]) / COUNTROWS(VALUES(dimCities[Kanton]))
            VAR UnusedVar2 = IFERROR(SUM(factWeather[temp_c]), 0)
            RETURN
            CALCULATE(
                [Measure displayed charts],
                FILTER('factWeather',factWeather[temp_c] > 10), // column filter (violation)
                FILTER(factWeather, [Average Temperature (℃)] > 20) // table + measure filter (violation)
            )
        """,
        columns=[
            "factCopy[temp_c]", "dimCities[Kanton]", "factWeather[temp_c]",
            "[Measure displayed charts]", "[Average Temperature (℃)]",
        ],
        tables=["factWeather"],
        rules=[
            "UNUSED_VARIABLES", "USE_THE_DIVIDE_FUNCTION_FOR_DIVISION", "AVOID_USING_THE_IFERROR_FUNCTION",
            "FILTER_COLUMN_VALUES", "FILTER_MEASURE_VALUES_BY_COLUMNS",
        ],
    ),
    Example(
        name="lowercase var and return after uppercase ones",
        dax="""
            VAR selected_date = SELECTEDVALUE(factWeather[Datetime])
            VAR max_date_all=CALCULATE(MAX(factWeather[Datetime]),ALL(factWeather))
            VAR max_date=MAX(factWeather[Datetime])
            VAR min_date= MIN(factWeather[Datetime])
            VAR actual_datetime = CALCULATE(MIN(factWeather[Datetime]),ALL(factWeather),factWeather[Forecast]="Aktuell")

            var _datetime =
                IF(
                    NOT ISBLANK(selected_date),
                    selected_date,
                    IF(
                        max_date=max_date_all
                         &&min_date=max_date,
                        actual_datetime,min_date&" - "&max_date))
            return _datetime
        """,
        columns=["factWeather[Datetime]", "factWeather[Forecast]"],
        tables=["factWeather"],
        variables=["selected_date", "max_date_all", "max_date", "min_date", "actual_datetime", "_datetime"],
    ),
    Example(
        name="user-defined function with a bare measure",
        dax="Celcius_to_Fahrenheit([Actual Temperature (℃)])",
        columns=["[Actual Temperature (℃)]"],
        functions=["Celcius_to_Fahrenheit"],
    ),
    Example(
        name="text of a user-defined function with a measure",
        dax="(Temperature_c : numeric) =>  Temperature_c*9/5 + [FahrenheitConstant]",
        columns=["[FahrenheitConstant]"],
        rules=["USE_THE_DIVIDE_FUNCTION_FOR_DIVISION"],
    ),
    Example(
        name="user-defined function in a calculation item",
        dax="gato_obelix_function(CONVERT(SELECTEDMEASURE(), TEXT))",
        functions=["gato_obelix_function"],
    ),
    Example(
        name="measure, column and function that are all named year",
        dax="""
            CALCULATE(
                SUM(factPopulation[Population (historical estimates and future projections)]),
                FILTER(factPopulation,factPopulation[Year]<=YEAR(TODAY())&&factPopulation[Year]>[Year Value])
            )
        """,
        columns=[
            "factPopulation[Population (historical estimates and future projections)]", "factPopulation[Year]", "[Year Value]",
        ],
        tables=["factPopulation"],
        rules=["FILTER_COLUMN_VALUES"],
    ),
    Example(
        name="field parameter",
        dax="""
            {
                ("another_unused", NAMEOF('_Measures'[another_unused]), 0),
                ("Bevölkerung", NAMEOF('_Measures'[Bevölkerung]), 1),
                ("child_used_by_unused", NAMEOF('_Measures'[child_used_by_unused]), 2)
            }
        """,
        columns=["_Measures[another_unused]", "_Measures[Bevölkerung]", "_Measures[child_used_by_unused]"],
    ),
    Example(
        name="division by a power",
        dax="ROUNDUP([Exports]/10^9,0)",
        columns=["[Exports]"],
        rules=["USE_THE_DIVIDE_FUNCTION_FOR_DIVISION"],
    ),
    Example(
        name="calculated table that activates a relationship",
        dax="CALCULATETABLE(Decades,USERELATIONSHIP(factAgeGroups[Age Group],dimAgeGroups[Age Group]))",
        columns=["factAgeGroups[Age Group]", "dimAgeGroups[Age Group]"],
        tables=["Decades"],
        relationships=["factAgeGroups[Age Group] -> dimAgeGroups[Age Group]"],
    ),
    Example(
        name="TRUE as a function",
        dax="""
            CALCULATE(
                FIRSTNONBLANK(dimCompassDir[Arrow64],TRUE()),
                factWeather[Datetime]=MIN(factWeather[Datetime])
            )
        """,
        columns=["dimCompassDir[Arrow64]", "factWeather[Datetime]"],
    ),
    Example(
        name="variable declared with two spaces",
        dax="""
            VAR  wind_normalized =
                DIVIDE(
                    ([Average wind speed (km/h)]-[Min wind speed]),
                    ([Max wind speed]-[Min wind speed]))*20+7
            RETURN

            SWITCH([Selected metric],
                "Condition",45,
                "Wind direction",15,
                "Wind speed",wind_normalized)
        """,
        columns=["[Average wind speed (km/h)]", "[Min wind speed]", "[Max wind speed]", "[Selected metric]"],
        variables=["wind_normalized"],
    ),
    Example(
        name="lowercase function and nothing else",
        dax="rand()",
    ),
    Example(
        name="STRING as a data type",
        dax='IF(factWeather[Forecast]="Forecast",CONVERT(factWeather[Datetime],STRING),"Now")',
        columns=["factWeather[Forecast]", "factWeather[Datetime]"],
    ),
    Example(
        name="date hierarchy",
        dax="""
            CALCULATE(
                SUM(factPopulation[Population (historical estimates and future projections)]),
                factPopulation[Date].[Year] = 2021)
        """,
        columns=["factPopulation[Population (historical estimates and future projections)]", "factPopulation[Date]"],
    ),
    Example(
        name="lowercase if after uppercase functions",
        dax="""
            VAR tr_metric = SELECTEDVALUE(trMetrics_size[Metric])
            VAR diameter =
                SWITCH([Selected Language],
                    "Deutsch","Grösse der Punkte",
                    "Français","Taille des pointes")&" "&UNICHAR(8960)&": "

            RETURN if([Size axis metric]="Default",BLANK(),diameter&tr_metric)
        """,
        columns=["trMetrics_size[Metric]", "[Selected Language]", "[Size axis metric]"],
        variables=["tr_metric", "diameter"],
    ),
]


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_references_and_rules(example):
    assert read(example.dax) == expected(example)
