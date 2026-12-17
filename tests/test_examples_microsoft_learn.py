"""Examples from the DAX reference of Microsoft Learn, with what PyDAX must read in each of them.

The name of an example starts with its page: https://learn.microsoft.com/dax/<page>
"""
import pytest

from .dax_example import Example, expected, parameters, read

EXAMPLES = [
    # region Functions with option words

    Example(
        name="window-function-dax: average price of 3 days",
        dax="""
            AVERAGEX (
                WINDOW (
                    -2,
                    REL,
                    0,
                    REL,
                    SUMMARIZE ( ALLSELECTED ( 'Sales' ), 'Date'[Date], 'Product'[Product] ),
                    ORDERBY ( 'Date'[Date] ),
                    KEEP,
                    PARTITIONBY ( 'Product'[Product] )
                ),
                CALCULATE ( AVERAGE ( Sales[Unit Price] ) )
            )
        """,
        columns=["Date[Date]", "Product[Product]", "Sales[Unit Price]"],
        tables=["Sales"],
    ),
    Example(
        name="window-function-dax: running sum",
        dax="""
            SUMX (
                WINDOW (
                    1,
                    ABS,
                    0,
                    REL,
                    ALLSELECTED ( 'Date'[Fiscal Year], 'Date'[Month Number Of Year] ),
                    PARTITIONBY ( 'Date'[Fiscal Year] )
                ),
                [Total Sales]
            )
        """,
        columns=["Date[Fiscal Year]", "Date[Month Number Of Year]", "[Total Sales]"],
    ),
    Example(
        name="rank-function-dax: rank of the cities",
        dax="""
            EVALUATE
            ADDCOLUMNS(
                'DimGeography',
                "Rank",
                RANK(
                    DENSE,
                    'DimGeography',
                    ORDERBY(
                        'DimGeography'[StateProvinceName], desc,
                        'DimGeography'[City], asc),
                    LAST,
                    PARTITIONBY(
                        'DimGeography'[EnglishCountryRegionName])))
            ORDER BY [EnglishCountryRegionName] asc, [StateProvinceName] desc, [City] asc
        """,
        columns=[
            "DimGeography[StateProvinceName]", "DimGeography[City]", "DimGeography[EnglishCountryRegionName]",
            "[EnglishCountryRegionName]", "[StateProvinceName]", "[City]",
        ],
        tables=["DimGeography"],
    ),
    Example(
        name="rank-function-dax: visual calculation",
        dax="RANK(DENSE, ORDERBY([SalesAmount], DESC), PARTITIONBY([CalendarYear]))",
        columns=["[SalesAmount]", "[CalendarYear]"],
    ),
    Example(
        name="rownumber-function-dax: visual calculation",
        dax="ROWNUMBER(ORDERBY([SalesAmount], DESC), PARTITIONBY([CalendarYear]))",
        columns=["[SalesAmount]", "[CalendarYear]"],
    ),
    Example(
        name="offset-function-dax: previous year",
        dax="""
            DEFINE
            VAR vRelation = SUMMARIZECOLUMNS (
                                DimProductCategory[EnglishProductCategoryName],
                                DimDate[CalendarYear],
                                "CurrentYearSales", SUM(FactInternetSales[SalesAmount])
                              )
            EVALUATE
            ADDCOLUMNS (
                vRelation,
                "PreviousYearSales",
                SELECTCOLUMNS(
                    OFFSET (
                            -1,
                            vRelation,
                            ORDERBY([CalendarYear]),
                            PARTITIONBY([EnglishProductCategoryName])
                    ),
                    [CurrentYearSales]
                )
            )
        """,
        columns=[
            "DimProductCategory[EnglishProductCategoryName]", "DimDate[CalendarYear]", "FactInternetSales[SalesAmount]",
            "[CalendarYear]", "[EnglishProductCategoryName]", "[CurrentYearSales]",
        ],
        variables=["vRelation"],
    ),
    Example(
        name="dateadd-function-dax: one year back",
        dax="DATEADD ( DateTime[DateKey], -1, YEAR )",
        columns=["DateTime[DateKey]"],
    ),
    Example(
        name="datesinperiod-function-dax: a calendar instead of a column",
        dax="""
            CALCULATE (
                SUM ( Sales[Sales Amount] ),
                DATESINPERIOD ( FiscalCalendar, MAX ( 'Date'[DateKey] ), -1, YEAR )
            )
        """,
        columns=["Sales[Sales Amount]", "Date[DateKey]"],
        tables=["FiscalCalendar"],
    ),
    Example(
        name="externalmeasure-function-dax: remote measure",
        dax="""
            EXTERNALMEASURE (
                "Total Sales",
                CURRENCY,
                "DirectQuery to AS - Adventure Works DW 2020"
            )
        """,
    ),
    Example(
        name="crossfilter-function: both directions",
        dax="CALCULATE([Distinct Count of ProductKey], CROSSFILTER(FactInternetSales[ProductKey], DimProduct[ProductKey] , Both))",
        columns=["[Distinct Count of ProductKey]", "FactInternetSales[ProductKey]", "DimProduct[ProductKey]"],
    ),
    Example(
        name="datatable-function: names and types",
        dax="""
            DataTable("Name", STRING,
                           "Region", STRING
                           ,{
                                    {" User1","East"},
                                    {" User2","East"},
                                    {" User4","West"}
                            }
                       )
        """,
    ),
    Example(
        name="isafter-function-dax: bare sort directions",
        dax="""
            FILTER (
                Info,
                ISAFTER (
                    Info[Country], "IND", ASC,
                    Info[State], "MH", ASC )
            )
        """,
        columns=["Info[Country]", "Info[State]"],
        tables=["Info"],
    ),
    Example(
        name="iscurrency-function-dax: CURRENCY as a function",
        dax="""
            EVALUATE
            {
                IF ( ISCURRENCY ( 3.1E-1 ), "Is currency", "Is not currency" ), // RETURNS: Is not currency
                IF ( ISCURRENCY ( CURRENCY ( 4.2421 ) ), "Is currency", "Is not currency" ) // RETURNS: Is currency
            }
        """,
    ),

    # endregion

    # region Relationships and filters

    Example(
        name="userelationship-function-dax: ship date",
        dax="CALCULATE(SUM(InternetSales[SalesAmount]), USERELATIONSHIP(InternetSales[ShippingDate], DateTime[Date]))",
        columns=["InternetSales[SalesAmount]", "InternetSales[ShippingDate]", "DateTime[Date]"],
        relationships=["InternetSales[ShippingDate] -> DateTime[Date]"],
    ),
    Example(
        name="treatas-function: filter from another table",
        dax="""
            CALCULATE(
                SUM(Sales[Amount]),
                TREATAS(
                    VALUES(DimProduct1[ProductCategory]),
                    DimProduct2[ProductCategory]
                )
            )
        """,
        columns=["Sales[Amount]", "DimProduct1[ProductCategory]", "DimProduct2[ProductCategory]"],
    ),
    Example(
        name="calculate-function-dax: all except one column",
        dax="""
            IF (
                CALCULATE (
                    SUM ( Sales[Sales Amount] ),
                    ALLEXCEPT ( Customer, Customer[CustomerKey] )
                ) < 2500,
                "Low",
                "High"
            )
        """,
        columns=["Sales[Sales Amount]", "Customer[CustomerKey]"],
        tables=["Customer"],
    ),
    Example(
        name="lookupvalue-function-dax: search values without a table",
        dax="""
            LOOKUPVALUE (
                'Currency Rate'[Average Rate],
                'Currency Rate'[CurrencyKey], [CurrencyKey],
                'Currency Rate'[DateKey], [OrderDateKey]
            )
        """,
        columns=[
            "Currency Rate[Average Rate]", "Currency Rate[CurrencyKey]", "Currency Rate[DateKey]",
            "[CurrencyKey]", "[OrderDateKey]",
        ],
    ),
    Example(
        name="pathitem-function-dax: level of a hierarchy",
        dax="PATHITEM(PATH(Employee[EmployeeKey], Employee[ParentEmployeeKey]), 3, 1)",
        columns=["Employee[EmployeeKey]", "Employee[ParentEmployeeKey]"],
    ),
    Example(
        name="selectedmeasure-function-dax: format string with commas, dots and slashes",
        dax="""
            SWITCH(
            TRUE(),
            SELECTEDMEASURE() < 1000,"$#,##0",            //Values less than 1000 have no text after them
            SELECTEDMEASURE() < 1000000, "$#,##0,.0 K",   //Values between 1000 and 1000000 are formatted as #.## K
            "$#,##0,,.0 M"                                //Values greater than 1000000 are formatted as #.## M
            )
        """,
    ),

    # endregion

    # region Queries

    Example(
        name="allcrossfiltered-function-dax: DEFINE MEASURE",
        dax="""
            DEFINE
            MEASURE FactInternetSales[TotalQuantity1] =
                CALCULATE(SUM(FactInternetSales[OrderQuantity]), ALLCROSSFILTERED(FactInternetSales))
            MEASURE FactInternetSales[TotalQuantity2] =
                CALCULATE(SUM(FactInternetSales[OrderQuantity]), ALL(FactInternetSales))
            EVALUATE
                SUMMARIZECOLUMNS(DimSalesReason[SalesReasonName],
                    "TotalQuantity1", [TotalQuantity1],
                    "TotalQuantity2", [TotalQuantity2])
                ORDER BY DimSalesReason[SalesReasonName]
        """,
        columns=[
            "FactInternetSales[TotalQuantity1]", "FactInternetSales[TotalQuantity2]", "FactInternetSales[OrderQuantity]",
            "DimSalesReason[SalesReasonName]", "[TotalQuantity1]", "[TotalQuantity2]",
        ],
        tables=["FactInternetSales"],
    ),
    Example(
        name="summarizecolumns-function-dax: variables in DEFINE",
        dax="""
            DEFINE
            VAR vCategoryFilter =
              TREATAS({"Accessories", "Clothing"}, Product[Category])
            VAR vSubcategoryFilter =
              TREATAS({"Bike Racks", "Mountain Bikes"}, Product[Subcategory])
            EVALUATE
              SUMMARIZECOLUMNS
              (
                ROLLUPADDISSUBTOTAL
                (
                  Product[Category], "IsCategorySubtotal", vCategoryFilter,
                  Product[Subcategory], "IsSubcategorySubtotal", vSubcategoryFilter
                ),
                "Total Qty", SUM(Sales[Qty])
              )
              ORDER BY
              [IsCategorySubtotal] DESC, [Category],
              [IsSubcategorySubtotal] DESC, [Subcategory]
        """,
        columns=[
            "Product[Category]", "Product[Subcategory]", "Sales[Qty]",
            "[IsCategorySubtotal]", "[Category]", "[IsSubcategorySubtotal]", "[Subcategory]",
        ],
        variables=["vCategoryFilter", "vSubcategoryFilter"],
    ),
    Example(
        name="evaluateandlog-function-dax: lowercase evaluate",
        dax="""
            evaluate
            SUMMARIZE(
                EVALUATEANDLOG(FILTER(Sales, [ProductKey] = 528)),
                Sales[SalesTerritoryKey],
                "sum",
                sum(Sales[Sales Amount])
            )
        """,
        columns=["[ProductKey]", "Sales[SalesTerritoryKey]", "Sales[Sales Amount]"],
        tables=["Sales"],
        rules=["EVALUATEANDLOG_SHOULD_NOT_BE_USED_IN_PRODUCTION_MODELS"],
    ),
    Example(
        name="tojson-function-dax: table in a table constructor",
        dax="EVALUATE {TOJSON(DimSalesTerritory)}",
        tables=["DimSalesTerritory"],
    ),

    # endregion

    # region Functions with dots and newer functions

    Example(
        name="info-view-tables-function-dax: measures table",
        dax="""
            ADDCOLUMNS(
                SELECTCOLUMNS(
                    INFO.VIEW.TABLES(),
                    "Table", [Name],
                    "Storage mode", [StorageMode],
                    "Calc group precedence", [CalculationGroupPrecedence],
                    [DataCategory]
                ),
                "Table type", SWITCH(
                    TRUE(),
                    NOT (ISBLANK([Calc group precedence])), "Calculation group",
                    [DataCategory] = "Time", "Date table",
                    [DataCategory]
                )
            )
        """,
        columns=["[Name]", "[StorageMode]", "[CalculationGroupPrecedence]", "[DataCategory]", "[Calc group precedence]"],
    ),
    Example(
        name="nameof-function-dax: measure of the query",
        dax="""
            DEFINE
                MEASURE Sales[Projected Sales] =
                    SUM ( 'Sales'[Sales Amount] ) * 1.06

            EVALUATE
            { NAMEOF ( [Projected Sales] ) }
        """,
        columns=["Sales[Projected Sales]", "Sales[Sales Amount]", "[Projected Sales]"],
    ),
    Example(
        name="detailrows-function-dax: bare measure as the only argument",
        dax="DETAILROWS([Measure])",
        columns=["[Measure]"],
    ),
    Example(
        name="info-functions-dax: calendars",
        dax="EVALUATE INFO.CALENDARS()",
    ),

    # endregion

    # region User-defined functions (best-practices/dax-user-defined-functions)

    Example(
        name="dax-user-defined-functions: call with a number",
        dax="""
            DEFINE
                /// AddTax takes in amount and returns amount including tax
                /// @param {NUMERIC} amount - The pre-tax value to which tax will be applied
                FUNCTION AddTax =
                    ( amount : NUMERIC, taxRate : NUMERIC = 0.1 ) =>
                        amount * ( 1 + taxRate )

            EVALUATE
            { AddTax ( 10 ) }
            // Returns 11
        """,
        functions=["AddTax"],
    ),
    Example(
        name="dax-user-defined-functions: call with a measure",
        dax="AddTax ( [Total Sales] )",
        columns=["[Total Sales]"],
        functions=["AddTax"],
    ),
    Example(
        name="dax-user-defined-functions: call with a column",
        dax="CONVERT ( AddTax ( 'Sales'[Sales Amount] ), CURRENCY )",
        columns=["Sales[Sales Amount]"],
        functions=["AddTax"],
    ),
    Example(
        name="dax-user-defined-functions: a function that calls another one",
        dax="""
            DEFINE
                FUNCTION AddTax =
                    ( amount : NUMERIC ) =>
                        amount * 1.1

                FUNCTION AddTaxAndDiscount =
                    (
                        amount : NUMERIC,
                        discount : NUMERIC
                    ) =>
                        AddTax ( amount - discount )

            EVALUATE
            { AddTaxAndDiscount ( 10, 2 ) }
        """,
        functions=["AddTax", "AddTaxAndDiscount"],
    ),
    Example(
        name="dax-user-defined-functions: three words for the type",
        dax="""
            DEFINE
                FUNCTION CastToInt = (
                        x : SCALAR INT64 VAL
                    ) =>
                    x

            EVALUATE
            { CastToInt ( 3.4 ), CastToInt ( 3.5 ), CastToInt ( "5" ) }
        """,
        functions=["CastToInt"],
    ),
    Example(
        name="dax-user-defined-functions: table parameter",
        dax="""
            DEFINE
                FUNCTION CountRowsLater = (
                        t : TABLE EXPR
                    ) =>
                    COUNTROWS ( CALCULATETABLE ( t, ALL ( 'Date' ) ) )

            EVALUATE
            {
                CALCULATE ( CountRowsLater ( 'Sales' ), 'Date'[Fiscal Year] = "FY2020" )
            }
        """,
        columns=["Date[Fiscal Year]"],
        tables=["Date", "Sales"],
        functions=["CountRowsLater"],
    ),
    Example(
        name="dax-user-defined-functions: a parameter named like a data type",
        dax="""
            DEFINE
                FUNCTION GetCurrencyNameByCode = (
                        code : STRING
                    ) =>
                    LOOKUPVALUE ( 'Currency'[Currency], 'Currency'[Code], code )

                FUNCTION GetCurrencyName = (
                        currency
                    ) =>
                    IF (
                        ISINT64 ( currency ),
                        BLANK (),
                        GetCurrencyNameByCode ( currency )
                    )

            EVALUATE
            { GetCurrencyName ( "USD" ) }
        """,
        columns=["Currency[Currency]", "Currency[Code]"],
        functions=["GetCurrencyNameByCode", "GetCurrencyName"],
    ),
    Example(
        name="dax-user-defined-functions: variables inside the function",
        dax="""
            DEFINE
                FUNCTION MODEX = (
                        e : ANYREF
                    ) =>
                    VAR newTable =
                        ADDCOLUMNS ( TABLEOF ( e ), "expr", e )
                    VAR freqTable =
                        GROUPBY ( newTable, [expr], "count", SUMX ( CURRENTGROUP (), 1 ) )
                    VAR maxCount =
                        MAXX ( freqTable, [count] )
                    VAR topResults =
                        FILTER ( freqTable, [count] = maxCount )
                    RETURN
                        SELECTCOLUMNS ( topResults, "expr", [expr] )

            EVALUATE
            MODEX ( [Total Sales] )
        """,
        columns=["[expr]", "[count]", "[Total Sales]"],
        functions=["MODEX"],
        variables=["newTable", "freqTable", "maxCount", "topResults"],
    ),

    # endregion
]


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_references_and_rules(example):
    assert read(example.dax) == expected(example)
