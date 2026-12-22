from antlr4 import Token
from .DAXToken import DAXToken
class DAXArtifactReference:
    def __init__(self, table_name: str, artifact_name: str, artifact_token: Token, table_token: Token = None):
        self.table_name = table_name
        self.artifact_name = artifact_name
        self.table_token: DAXToken | None = DAXToken(table_token) if table_token else None #Can be empty for measures without a table reference
        self.artifact_token: DAXToken = DAXToken(artifact_token)

    def __str__(self):
        return f"'{self.table_name}'[{self.artifact_name}]"


    def __eq__(self, value):
        if isinstance(value, DAXArtifactReference):
            return self.table_name == value.table_name and self.artifact_name == value.artifact_name
        return False
    
    def __hash__(self):
        return hash((self.table_name, self.artifact_name))
    
    
class DAXReference:
    def __init__(self, name: str, token: Token):
        self.name: str = name
        self.token: DAXToken = DAXToken(token)

    def __str__(self):
        return self.name


    def __eq__(self, value):
        if isinstance(value, DAXReference):
            return self.name == value.name
        return False
    
    def __hash__(self):
        return hash(self.name)
    

class DAXTableReference(DAXReference):
    def __init__(self, name: str, token: Token):
        super().__init__(name, token)

class DAXVariableReference(DAXReference):
    def __init__(self, name: str, token: Token):
        super().__init__(name, token)
   
    
class DAXFunctionReference(DAXReference):
    def __init__(self, name: str, token: Token):
        super().__init__(name, token)

class DAXUnknownReference(DAXReference):
    def __init__(self, name: str, token: Token):
        super().__init__(name, token)


class DAXUnqualifiedReference(DAXReference):
    """A column or a measure written without its table: [Total Sales].

    DAX reads such a name as a measure, or as a column of a table whose rows are being iterated (a row context).
    'row_context_tables' names those tables, the nearest one first:

        FILTER(Product, [Color] = "Red")                  -> Product
        SUMX(Sales, SUMX(RELATEDTABLE(Returns), [Qty]))   -> Returns, then Sales

    It is empty when the expression names no such table. The name is then a measure, a column that the expression
    made itself (ADDCOLUMNS, SELECTCOLUMNS), or a column of a table only the caller knows, such as the table of a
    calculated column.
    """

    def __init__(self, name: str, token: Token, row_context_tables: list[str]):
        super().__init__(name, token)
        self.row_context_tables: list[str] = row_context_tables

    def __eq__(self, value):
        if isinstance(value, DAXUnqualifiedReference):
            return self.name == value.name and self.row_context_tables == value.row_context_tables
        return False

    def __hash__(self):
        return hash((self.name, tuple(self.row_context_tables)))


class DAXRelationshipReference:
    def __init__(self, token_userelationship: Token, token_table1: Token, token_column1: Token, token_table2: Token, token_column2: Token):

        self.token_userelationship: DAXToken = DAXToken(token_userelationship)
        self.token_table1: DAXToken = DAXToken(token_table1)
        self.token_column1: DAXToken = DAXToken(token_column1)
        self.token_table2: DAXToken = DAXToken(token_table2)
        self.token_column2: DAXToken = DAXToken(token_column2)

        self.table1: str = token_table1.text
        self.column1: str = token_column1.text
        self.table2: str = token_table2.text
        self.column2: str = token_column2.text
        

    def __str__(self):
        return f"{self.table1}[{self.column1}] -> {self.table2}[{self.column2}]"


    def __eq__(self, value):
        if isinstance(value, DAXRelationshipReference):
            return (self.token_userelationship == value.token_userelationship and self.token_table1 == value.token_table1 and
                    self.token_column1 == value.token_column1 and self.token_table2 == value.token_table2 and self.token_column2 == value.token_column2)
        return False
    
    def __hash__(self):
        return hash((self.token_userelationship, self.token_table1, self.token_column1, self.token_table2, self.token_column2))