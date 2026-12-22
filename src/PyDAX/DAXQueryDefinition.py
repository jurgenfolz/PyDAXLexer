from antlr4 import Token

from .DAXToken import DAXToken


class DAXQueryDefinition:
    """A name that a DAX query defines itself, in its DEFINE section.

    A query can define a measure, a column, a table, a variable and a function:

        DEFINE
            MEASURE Sales[Total] = SUM(Sales[Amount])
            COLUMN Sales[Margin] = Sales[Amount] - Sales[Cost]
            TABLE Big = FILTER(Sales, Sales[Amount] > 100)
            VAR Limit = 100
            FUNCTION Twice = (x : INT64) => x * 2
        EVALUATE ...

    Such a name belongs to the query and not to the model. A query measure named like a measure of the model
    replaces it for the whole query.

    'kind' is one of the five constants below. 'table_name' is the table of a measure or a column, and empty
    for the three other kinds.
    """

    MEASURE = "MEASURE"
    COLUMN = "COLUMN"
    TABLE = "TABLE"
    VAR = "VAR"
    FUNCTION = "FUNCTION"

    def __init__(self, kind: str, name: str, keyword_token: Token, name_token: Token, table_name: str = "", table_token: Token | None = None) -> None:
        self.kind: str = kind
        self.table_name: str = table_name
        self.name: str = name
        self.keyword_token: DAXToken = DAXToken(keyword_token)
        self.table_token: DAXToken | None = DAXToken(table_token) if table_token else None
        self.name_token: DAXToken = DAXToken(name_token)

    def __str__(self) -> str:
        if self.table_name:
            return f"{self.kind} '{self.table_name}'[{self.name}]"
        return f"{self.kind} {self.name}"

    def __eq__(self, value: object) -> bool:
        if isinstance(value, DAXQueryDefinition):
            return self.kind == value.kind and self.table_name == value.table_name and self.name == value.name
        return False

    def __hash__(self) -> int:
        return hash((self.kind, self.table_name, self.name))
