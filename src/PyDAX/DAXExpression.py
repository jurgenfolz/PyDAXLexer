from antlr4 import *
from typing import  Any
import html
import warnings

from .PyDAXLexer import PyDAXLexer
from .DAXReference import *
from .DAXQueryDefinition import DAXQueryDefinition
from .DAXVariable import DAXVariable
from .query_analysis import find_query_definitions, find_unqualified_references
from .utils import check_contains_function, code_tokens
from .best_practices_rules import *

class DAXExpression:
    
    def __init__(self, dax_expression: str, verify_best_practices: bool = True) -> None:
        
        dax_expression = "" if not isinstance(dax_expression, str) else dax_expression
        self.dax_expression: str = dax_expression
        
        #Lazy initialization of lexer and input stream
        self._input_stream: InputStream = InputStream(dax_expression)
        self._lexer: PyDAXLexer = PyDAXLexer(self._input_stream)
        self._lexer.removeErrorListeners()
        
        self.dax_expression_no_comments: str = self.remove_comments()
        
        #*Variables
        self.variables: list[DAXVariable] = []
        
        #*References - Expression uses columns, measures, udfs, tables, etc
        self.table_column_references: list[DAXArtifactReference] = []
        
        self.table_references: list[DAXTableReference] = [] #register standalone table references
        self.variable_references: list[DAXVariableReference] = [] #register standalone variable references
        self.function_references: list[DAXFunctionReference] = [] #register standalone function references
        self.relationship_references: list[DAXRelationshipReference] = [] #register standalone relationship references
        self.unknown_references: list[DAXUnknownReference] = [] #register unknown references, basically a fallback for the others
        
        self.extract_references() #Populkate references
        
        self.comments: list[str] = self.extract_comments()
        self.clean_dax_expression: str = self.clean_expression()
        
        # Initialize best practice rules
        self.best_practice_attributes_initialized: bool = False
        self.init_best_practices_rules()

        if verify_best_practices:
            self.verify_best_practices()
            
    def __str__(self) -> str:
        return self.dax_expression
    
    def __getstate__(self):
        state = self.__dict__.copy()
        # Handle attributes that can't be pickled
        state["_input_stream"] = None 
        state["_lexer"] = None
        
        return state

    def __setstate__(self, state):
        #* This fucking thing here is used to handle unpickling of previous versions of the class
        verify_rules = False
        extract_references = False
        
        if not "_input_stream" in state:
            state["_input_stream"] = None
        
        if not "_lexer" in state:
            state["_lexer"] = None
        
        if 'variables' not in state:
            state['variables'] = []
        
        if 'table_references' not in state:
            state['table_references'] = []
        
        if 'variable_references' not in state:
            state['variable_references'] = []
        
        if 'function_references' not in state:
            state['function_references'] = []
            
        if 'relationship_references' not in state:
            state['relationship_references'] = []
            
        if 'unknown_references' not in state:
            state['unknown_references'] = []
        
        
        #Handles the change from tuples to DAXrefrence objects from past versions
        if "table_column_references" in state:
            if isinstance(state["table_column_references"], list): #! Old version had a list of tuples, now a list of DAXArtifactReference objects
                if len(state["table_column_references"]) > 0: #* only if there are items
                    if all(isinstance(item, tuple) and len(item) == 2 for item in state["table_column_references"]):
                        state["table_column_references"] = []
                        state['variables'] = []
                        state['table_references'] = []
                        state['variable_references'] = []
                        state['function_references'] = []
                        state['relationship_references'] = []
                        state['unknown_references'] = []
                        extract_references = True
        
        if not 'best_practice_attributes_initialized' in state:
            state['best_practice_attributes_initialized'] = False
            state['use_divide_function_for_division'] = UseDivide()
            state['avoid_using_iferror_function'] = AvoidIfError()
            state['use_the_treatas_function_instead_of_intersect'] = UseTreatasInsteadOfIntersect()
            state['filter_column_values'] = FilterColumnValues()
            state['filter_measure_values_by_columns'] = FilterMeasureValuesByColumns()
            state['unused_variables'] = UnusedVariables()
            state['avoid_using_1_x_y_syntax'] = AvoidOneMinusDivision()
            state['evaluateandlog_should_not_be_used_in_production_models'] = EvaluateAndLogShouldNotBeUsedInProductionModels()
            verify_rules = True
        
        if 'avoid_using_calendarauto_function' not in state:
            state['avoid_using_calendarauto_function'] = AvoidCalendarAuto()
            verify_rules = True



        self.__dict__.update(state)
                
        if verify_rules:
            self.verify_best_practices()
            
        if extract_references:
            self.extract_references()
    
    @property
    def best_practice_rules(self) -> list[BestPracticeRule]:
        """Returns a list of all available best practice rules"""
        return [
            self.use_divide_function_for_division,
            self.avoid_using_iferror_function,
            self.use_the_treatas_function_instead_of_intersect,
            self.filter_column_values,
            self.filter_measure_values_by_columns,
            self.unused_variables,
            self.avoid_using_1_x_y_syntax,
            self.evaluateandlog_should_not_be_used_in_production_models,
            self.avoid_using_calendarauto_function,
        ]
    
    @property
    def contains_div(self) -> bool:
        warnings.warn(
            "DAXExpression.contains_div is deprecated and will be removed in a future release. "
            "Use DAXExpression.use_divide_function_for_division directly.",
            DeprecationWarning,
            stacklevel=2,
        )
        return check_contains_function(lexer=self.lexer, function=PyDAXLexer.DIV)

    @property
    def number_of_violations(self) -> int:
        """Returns the total number of best practice violations found in the DAX expression"""
        violations = 0
        for rule in self.best_practice_rules:
            if rule.violated:
                violations += rule.number_of_violations
        
        return violations
    
    @property
    def input_stream(self) -> InputStream:
        if not isinstance(self._input_stream, InputStream):
            self._input_stream = InputStream(self.dax_expression)
        return self._input_stream

    @property
    def lexer(self) -> PyDAXLexer:
        if not isinstance(self._lexer, PyDAXLexer):
            self._lexer = PyDAXLexer(self.input_stream)
            self._lexer.removeErrorListeners()
        return self._lexer
    
    @property
    def dark_mode(self) -> dict[str, str]:
        return {
            'text_color': '#D4D4D4',
            'function': '#B469FF',
            'operator': '#D4D4D4',
            'table': '#1E90FF',
            'column': '#4EC9B0',
            'number': '#B5CEA8',
            'comment': '#6A9955',
            'string': '#D69D85',
        }
        
    @property
    def light_mode(self) -> dict[str, str]:
        return {
            'text_color': '#000000',
            'function': '#7959C1',
            'operator': '#333333',
            'table': '#0063B1',
            'column': '#00796B',
            'number': '#008000',
            'comment': '#008000',
            'string': '#D9534F',
        }
    
    # region #? Best Practices Rules
    
    def init_best_practices_rules(self) -> None:
        """Initializes best practice rules for the DAX expression"""
        self.use_divide_function_for_division: UseDivide = UseDivide()
        self.avoid_using_iferror_function: AvoidIfError = AvoidIfError()
        self.use_the_treatas_function_instead_of_intersect: UseTreatasInsteadOfIntersect = UseTreatasInsteadOfIntersect()
        self.filter_column_values: FilterColumnValues = FilterColumnValues()
        self.filter_measure_values_by_columns: FilterMeasureValuesByColumns = FilterMeasureValuesByColumns()
        self.unused_variables: UnusedVariables = UnusedVariables()
        self.avoid_using_1_x_y_syntax: AvoidOneMinusDivision = AvoidOneMinusDivision()
        self.evaluateandlog_should_not_be_used_in_production_models: EvaluateAndLogShouldNotBeUsedInProductionModels = EvaluateAndLogShouldNotBeUsedInProductionModels()
        self.avoid_using_calendarauto_function: AvoidCalendarAuto = AvoidCalendarAuto()
        self.best_practice_attributes_initialized = True
        
    def verify_best_practices(self) -> None:
        for rule in self.best_practice_rules:
            rule.verify_violation(lexer=self.lexer)
    
    def print_best_practices_violations(self) -> None:
        """Prints violations of best practice rules"""
        for rule in self.best_practice_rules:
            if rule.violated:
                print(f"Rule Violated: {rule.name} (Severity: {rule.severity})")
                for token in rule.violators_tokens:
                    print(f" - Token: '{token.text}' at line {token.line}, column {token.column}")
    
    
    # endregion #? Best Practices Rules
    
    # region #* DAX Expression Analysis Methods

    def detect_variables(self, tokens: list[Token]) -> set[int]:
        """Detect VAR declarations and populate self.variables.
        """
        self.variables = []
        name_indexes: set[int] = set()

        i = 0
        n = len(tokens)
        while i < n:
            tok = tokens[i]
            # The lexer is case-insensitive: 'VAR', 'var' and 'Var' are all VAR tokens
            if tok.type == PyDAXLexer.VAR:
                var_keyword_token = tok
                # Find the variable name token: scan ahead to the first identifier-like token
                name_token: Token | None = None
                name_index: int | None = None
                p = i + 1
                while p < n and tokens[p].type not in (PyDAXLexer.ASSIGNMENT, PyDAXLexer.VAR, PyDAXLexer.RETURN):
                    if tokens[p].type in (PyDAXLexer.TABLE_OR_VARIABLE, PyDAXLexer.TABLE):
                        name_token = tokens[p]
                        name_index = p
                        break
                    p += 1
                # Begin scanning expression after name (if found), else after VAR
                j = (name_index + 1) if name_index is not None else (i + 1)
                # Skip '=' if present
                if j < n and tokens[j].type == PyDAXLexer.ASSIGNMENT:
                    j += 1
                # Walk forward to next VAR, RETURN, or EOF to mark last token of expression
                # In a query the next definition or EVALUATE ends it too: DEFINE VAR x = ... EVALUATE x
                last_expr_token: Token | None = None
                k = j
                while k < n:
                    tk = tokens[k]
                    if tk.type in (PyDAXLexer.VAR, PyDAXLexer.RETURN, PyDAXLexer.EVALUATE,
                                   PyDAXLexer.MEASURE, PyDAXLexer.TABLE_KEYWORD, PyDAXLexer.COLUMN):
                        break
                    last_expr_token = tk
                    k += 1
                if name_token is not None:
                    var_name = name_token.text
                    self.variables.append(
                        DAXVariable(
                            name=var_name,
                            token=name_token,
                            var_keyword_token=var_keyword_token,
                            last_expression_token=last_expr_token,
                        )
                    )
                    name_indexes.add(name_index)
                i = k
                continue
            i += 1

        return name_indexes
    
    def print_tokens(self) -> None:
        """Prints all tokens in the DAX expression for debugging purposes"""
        self.lexer.reset()  # Reset the lexer to start from the beginning
        token: Token = self.lexer.nextToken()
        while token.type != Token.EOF:
            print(f"Token Type: {self.lexer.symbolicNames[token.type]}, Text: '{token.text}', Channel: {token.channel}")
            token = self.lexer.nextToken()
    
    def clean_expression(self) -> str:
        """Cleans the DAX expression by removing whitespaces, tabs, newlines, and carriage returns

        Returns:
            str: The cleaned DAX expression
        """
        return self.dax_expression_no_comments.replace(" ", "").replace("\n", "").replace("\r", "").replace("\t", "")

    def extract_comments(self) -> list[str]:
        """Extracts comments from the DAX expression

        Returns:
            list[str]: List of comments in the DAX expression
        """
        self.lexer.reset()  # Reset the lexer to start from the beginning
        comments: list[str] = []
        token: Token = self.lexer.nextToken()
        
        while token.type != Token.EOF:
            if token.channel == PyDAXLexer.COMMENTS_CHANNEL:
                comments.append(token.text)
            token = self.lexer.nextToken()
        
        return comments
        
    def remove_comments(self) -> str:
        """Removes comments from the DAX expression

        Returns:
            str: DAX expression without comments
        """
        self.lexer.reset()  # Reset the lexer to start from the beginning
        token:Token = self.lexer.nextToken()
        result: list = []

        while token.type != Token.EOF:
            if token.channel != PyDAXLexer.COMMENTS_CHANNEL:
                # The lexer takes the brackets off a column or measure. A name can have brackets of its own: [Sales [EUR]]]
                if token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                    result.append(f'[{token.text}]')
                else:
                    result.append(token.text)
            token = self.lexer.nextToken()
        
        return ''.join(result)
    
    def extract_references(self) -> None:
        """Extracts table and column references from the DAX expression

        Returns:
            list[tuple[str]]: List of table and column references in the DAX expression
        """
        self.lexer.reset()
        # First, collect tokens from the default and keyword channels (to include VAR/RETURN)
        tokens: list[Token] = []
        token: Token = self.lexer.nextToken()
        while token.type != Token.EOF:
            if token.channel in (Token.DEFAULT_CHANNEL, PyDAXLexer.KEYWORD_CHANNEL):
                tokens.append(token)
            token = self.lexer.nextToken()


        # Detect variables: pattern VAR <name> = <expr> ... until next VAR/RETURN or EOF
        variable_name_token_indexes: set[int] = self.detect_variables(tokens)

        # Detect the parameters of user-defined functions: (x : INT64, t : ANYREF) => ...
        parameter_names, parameter_token_indexes = self._detect_parameters(tokens)

        used_column_indexes: set[int] = set()  # columns already paired with a table
        used_table_or_variable_indexes: set[int] = set()  # TABLE_OR_VARIABLE tokens already paired with a column
        used_table_indexes: set[int] = set()  # TABLE tokens already paired with a column

        i = 0
        n = len(tokens)
        while i < n:
            token: Token = tokens[i]
            # Record the USERELATIONSHIP reference. The loop goes on with its arguments, so its two columns
            # are also paired with their tables like any other column
            if token.type == PyDAXLexer.USERELATIONSHIP:
                self._extract_relationships(tokens, i)
            # The good one: TABLE or TABLE_OR_VARIABLE followed by COLUMN_OR_MEASURE
            # A '(' between them makes it the call of a function: MyFunction([Sales])
            if token.type in (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE):
                table_name: str = token.text
                j = i + 1
                # If next is a column/meaure, pair them
                if j < n and tokens[j].type == PyDAXLexer.COLUMN_OR_MEASURE:
                    # The lexer already took the brackets and the quotes off both names
                    artifact_name: str = tokens[j].text
                    self.table_column_references.append(DAXArtifactReference(table_name=table_name, artifact_name=artifact_name,table_token=token, artifact_token=tokens[j]))
                    used_column_indexes.add(j)
                    # mark table_or_variable as used if it was a TABLE_OR_VARIABLE token
                    if token.type == PyDAXLexer.TABLE_OR_VARIABLE:
                        used_table_or_variable_indexes.add(i)
                    if token.type == PyDAXLexer.TABLE:
                        used_table_indexes.add(i)
            i += 1

        # Add standalone columns/measures that were not paired with a table
        for idx, token in enumerate(tokens):
            if idx > 0 and tokens[idx - 1].type == PyDAXLexer.DOT:
                # The level of a date hierarchy is neither a column nor a measure: Sales[Date].[Year]
                continue
            if token.type == PyDAXLexer.COLUMN_OR_MEASURE and idx not in used_column_indexes:
                artifact_name: str = token.text
                #! In this case we omit the table name and token
                self.table_column_references.append(DAXArtifactReference(table_name='', artifact_name=artifact_name, artifact_token=token))

        #Classify TABLE_OR_VARIABLE and TABLE tokens that are not part of table[column] pairs
        # DAX names are case-insensitive: 'VAR Total = ... RETURN total' refers to the same variable
        # A variable only exists after its own expression: in 'VAR Sales = FILTER(Sales, ...)' the second Sales is the table
        variable_starts: dict[str, int] = {}
        for var in self.variables:
            variable_starts.setdefault(var.name.lower(), (var.last_expression_token or var.token).stop)
        for idx, tok in enumerate(tokens):
            # Skip variable declaration name occurrences, and the parameters of a function with their types
            if idx in variable_name_token_indexes or idx in parameter_token_indexes:
                continue
            if tok.type == PyDAXLexer.TABLE_OR_VARIABLE:
                if idx in used_table_or_variable_indexes:
                    # was used as table in a qualified column reference, not a standalone ref
                    continue
                name = tok.text
                # Check if this token refers to a declared variable
                if name.lower() in variable_starts and tok.start > variable_starts[name.lower()]:
                    self.variable_references.append(DAXVariableReference(name=name,token=tok))
                    continue
                # If followed by '(', consider it a (user-defined) function reference
                if idx + 1 < n and tokens[idx + 1].type == PyDAXLexer.OPEN_PARENS:
                    self.function_references.append(DAXFunctionReference(name=name, token=tok))
                    continue
                if name.lower() in parameter_names:
                    continue
                # Otherwise, consider it a standalone table reference
                self.table_references.append(DAXTableReference(name=name, token=tok))
            elif tok.type == PyDAXLexer.TABLE:
                if idx in used_table_indexes:
                    continue
                name = tok.text
                self.table_references.append(DAXTableReference(name=name, token=tok))

    @property
    def query_definitions(self) -> list[DAXQueryDefinition]:
        """The names this expression defines as a DAX query: DEFINE MEASURE, COLUMN, TABLE, VAR and FUNCTION.

        Such a name is no object of the model. 'table_column_references' and 'table_references' still hold it,
        where it is defined and where it is used: compare them with this list to leave it out.
        Empty for an expression that is no query. It is read from the tokens on each access.
        """
        return find_query_definitions(code_tokens(self.lexer))

    @property
    def unqualified_references(self) -> list[DAXUnqualifiedReference]:
        """The columns and measures written without a table, each with the tables of its row context.

        They are the entries of 'table_column_references' with an empty table name, in the same order.
        See DAXUnqualifiedReference for the row context. It is read from the tokens on each access.
        """
        tokens = code_tokens(self.lexer)
        return find_unqualified_references(tokens, self.table_column_references, self.table_references, find_query_definitions(tokens))

    # endregion #* DAX Expression Analysis Methods

    @staticmethod
    def _detect_parameters(tokens: list[Token]) -> tuple[set[str], set[int]]:
        """Find the parameters of the user-defined functions: (x : INT64, t : ANYREF) => ...

        Returns the lowercase names of the parameters, and the indexes of the tokens that name a parameter or its type.
        """
        names: set[str] = set()
        indexes: set[int] = set()
        for arrow, token in enumerate(tokens):
            if token.type != PyDAXLexer.LAMBDA or tokens[arrow - 1].type != PyDAXLexer.CLOSE_PARENS:
                continue
            # Walk back over the parameters, to the '(' that opens them
            depth = 1
            start = arrow - 2
            while start >= 0:
                if tokens[start].type == PyDAXLexer.CLOSE_PARENS:
                    depth += 1
                elif tokens[start].type == PyDAXLexer.OPEN_PARENS:
                    depth -= 1
                    if depth == 0:
                        break
                start -= 1
            # In a query the function has its name before the parameters: DEFINE FUNCTION MyFunction = (x) => ...
            if start >= 3 and tokens[start - 1].type == PyDAXLexer.ASSIGNMENT:
                indexes.update((start - 3, start - 2))
            in_default_value = False
            for i in range(max(start, 0) + 1, arrow - 1):
                if tokens[i].type == PyDAXLexer.OPEN_PARENS:
                    depth += 1
                elif tokens[i].type == PyDAXLexer.CLOSE_PARENS:
                    depth -= 1
                elif depth == 0 and tokens[i].type == PyDAXLexer.COMMA:
                    in_default_value = False
                elif depth == 0 and tokens[i].type == PyDAXLexer.ASSIGNMENT:
                    in_default_value = True
                elif not in_default_value and tokens[i].type == PyDAXLexer.TABLE_OR_VARIABLE:
                    if tokens[i - 1].type in (PyDAXLexer.OPEN_PARENS, PyDAXLexer.COMMA):
                        names.add(tokens[i].text.lower())
                    indexes.add(i)
        return names, indexes

    def _extract_relationships(self, tokens: list[Token], start_idx: int) -> None:
        """Scan tokens starting at USERELATIONSHIP and capture its two fully-qualified column arguments.

        Nothing is recorded when the call does not have two fully-qualified columns.
        """
        i = start_idx
        n = len(tokens)
        # USERELATIONSHIP at i
        if i >= n or tokens[i].type != PyDAXLexer.USERELATIONSHIP:
            return

        # Find next opening parenthesis
        j = i + 1
        while j < n and tokens[j].type != PyDAXLexer.OPEN_PARENS:
            j += 1
        if j >= n:
            return

        # Get the first argument: table and column
        p = j + 1
        if p >= n or tokens[p].type not in (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE):
            return
        token_table1 = tokens[p]
        p += 1
        # tolerate for an opening parens - weird Lexer thing
        if p < n and tokens[p].type == PyDAXLexer.OPEN_PARENS:
            p += 1
        if p >= n or tokens[p].type != PyDAXLexer.COLUMN_OR_MEASURE:
            return
        token_column1 = tokens[p]
        p += 1

        # then a comma separator
        if p >= n or tokens[p].type != PyDAXLexer.COMMA:
            return
        p += 1

        # Parse second argument: table 2 and column 2
        if p >= n or tokens[p].type not in (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE):
            return
        token_table2 = tokens[p]
        p += 1
        if p < n and tokens[p].type == PyDAXLexer.OPEN_PARENS:
            p += 1
        if p >= n or tokens[p].type != PyDAXLexer.COLUMN_OR_MEASURE:
            return
        token_column2 = tokens[p]
        p += 1

        # Get tokens until closing parenthesis
        while p < n and tokens[p].type != PyDAXLexer.CLOSE_PARENS:
            p += 1
        if p >= n:
            return

        # Create object and register relationship reference
        try:
            self.relationship_references.append(
                DAXRelationshipReference(
                    token_userelationship=tokens[i],
                    token_table1=token_table1,
                    token_column1=token_column1,
                    token_table2=token_table2,
                    token_column2=token_column2,
                )
            )
        except Exception:
            # Be resilient and do not break extraction if something goes wrong
            pass
    
    # region #! DAX Expression HTML Generation Methods
    
    def generate_html(self, name: str = "", light: bool = True) -> str:
        """Generates an HTML string with colorized DAX elements in light or dark mode"""
        # Define colors for both modes
        
        # Choose the color set based on the mode
        colors = self.dark_mode if not light else self.light_mode
        
        # HTML template
        prefix = f"{name} = " if name else ""
        #* No background: the block shows the background of the widget or page that displays it.
        html_output = [f'<pre style="font-family: Consolas, monospace; color: {colors["text_color"]}; padding: 10px;">{prefix}']
        
        self.lexer.reset()
        token: Token = self.lexer.nextToken()
        while token.type != Token.EOF:
            # Prepare display text and escape only HTML control chars
            display_text = self._get_original_token_text(token)
            # DAX shows measures/columns in brackets
            if token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                if not (display_text.startswith('[') and display_text.endswith(']')):
                    display_text = f'[{display_text}]'
            # DAX uses double quotes for string literals; lexer may strip them
            elif token.type == PyDAXLexer.STRING_LITERAL:
                if not (display_text.startswith('"') and display_text.endswith('"')):
                    display_text = f'"{display_text}"'

            safe_text = html.escape(display_text, quote=False)
            if token.type in range(PyDAXLexer.ABS, PyDAXLexer.REL):
                html_output.append(f'<span style="color: {colors["function"]};">{safe_text}</span>')
            elif token.type in [PyDAXLexer.PLUS, PyDAXLexer.MINUS, PyDAXLexer.STAR, PyDAXLexer.DIV, PyDAXLexer.CARET, PyDAXLexer.OP_GE, PyDAXLexer.OP_AND, PyDAXLexer.OP_LE, PyDAXLexer.OP_NE, PyDAXLexer.OP_OR, PyDAXLexer.AND, PyDAXLexer.OR, PyDAXLexer.NOT, PyDAXLexer.COMMA]:
                html_output.append(f'<span style="color: {colors["operator"]};">{safe_text}</span>')
            elif token.type in [PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE]:
                html_output.append(f'<span style="color: {colors["table"]};">{safe_text}</span>')
            elif token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                html_output.append(f'<span style="color: {colors["column"]};">{safe_text}</span>')
            elif token.type in [PyDAXLexer.INTEGER_LITERAL, PyDAXLexer.REAL_LITERAL]:
                html_output.append(f'<span style="color: {colors["number"]};">{safe_text}</span>')
            elif token.type in [PyDAXLexer.SINGLE_LINE_COMMENT, PyDAXLexer.DELIMITED_COMMENT]:
                html_output.append(f'<span style="color: {colors["comment"]};">{safe_text}</span>')
            elif token.type == PyDAXLexer.STRING_LITERAL:
                html_output.append(f'<span style="color: {colors["string"]};">{safe_text}</span>')
            else:
                html_output.append(f'<span style="color: {colors["text_color"]};">{safe_text}</span>')
            token = self.lexer.nextToken()
        
        html_output.append('</pre>')
        return ''.join(html_output)
    
    def save_html_to_file(self, file_name: str, name: str = "",light: bool = True) -> None:
        """Saves the generated HTML code to a file."""
        html_code = self.generate_html(name=name, light=light)
        with open(file_name, 'w', encoding='utf-8') as file:
            file.write(html_code)
        print(f"HTML saved to {file_name}")
    
    def generate_html_with_violations(self, name: str = "", light: bool = True) -> str:
        """Generates HTML like generate_html, but highlights best-practice violations.
        """
        colors = self.dark_mode if not light else self.light_mode

        # Build a mask of characters that belong to any violation region and map regions to rule names
        expr_text = self.dax_expression or ""
        highlight_mask = [False] * len(expr_text)
        # Map start, stop and rule names for overlapping violations
        violation_regions: dict[tuple[int, int], set[str]] = {}

        def add_violation_span(start: int, stop: int, label: str) -> None:
            if not isinstance(start, int) or not isinstance(stop, int):
                return
            if not highlight_mask:
                return
            # Clamp to valid range just in case lexer indices are slightly out-of-bounds
            s = max(0, start)
            e = min(len(highlight_mask) - 1, stop)
            if s > e:
                return
            for i in range(s, e + 1):
                highlight_mask[i] = True
            key = (s, e)
            names = violation_regions.setdefault(key, set())
            names.add(str(label))

        for rule in self.best_practice_rules:
            # Use both highlight_tokens (preferred) and violators_tokens directly
            tokens_for_rule = list(rule.highlight_tokens)
            tokens_for_rule.extend(rule.violators_tokens)
            for token in tokens_for_rule:
                try:
                    label = rule.short_name
                    add_violation_span(token.start, token.stop, label)
                except Exception:
                    # skip tokens without valid region info
                    continue

        prefix = f"{name} = " if name else ""
        #* No background: the block shows the background of the widget or page that displays it.
        html_output = [f'<pre style="font-family: Consolas, monospace; color: {colors["text_color"]}; padding: 10px;">{prefix}']

        self.lexer.reset()
        token: Token = self.lexer.nextToken()
        while token.type != Token.EOF:
            # Determine if this token overlaps any violation region
            is_violation = False
            try:
                start = token.start
                stop = token.stop
                if isinstance(start, int) and isinstance(stop, int) and 0 <= start <= stop < len(highlight_mask):
                    # if any char in region is highlighted, mark token as violation
                    is_violation = any(highlight_mask[start:stop+1])
            except Exception:
                is_violation = False

            # Prepare text and escape HTML control chars (<, >, &)
            display_text = self._get_original_token_text(token)
            if token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                if not (display_text.startswith('[') and display_text.endswith(']')):
                    display_text = f'[{display_text}]'
            elif token.type == PyDAXLexer.STRING_LITERAL:
                if not (display_text.startswith('"') and display_text.endswith('"')):
                    display_text = f'"{display_text}"'

            safe_text = html.escape(display_text, quote=False)

            #! Colors:
            if token.type in range(PyDAXLexer.ABS, PyDAXLexer.REL):
                color_style = f'color: {colors["function"]};'
            elif token.type in [PyDAXLexer.PLUS, PyDAXLexer.MINUS, PyDAXLexer.STAR, PyDAXLexer.DIV, PyDAXLexer.CARET, PyDAXLexer.OP_GE, PyDAXLexer.OP_AND, PyDAXLexer.OP_LE, PyDAXLexer.OP_NE, PyDAXLexer.OP_OR, PyDAXLexer.AND, PyDAXLexer.OR, PyDAXLexer.NOT, PyDAXLexer.COMMA]:
                color_style = f'color: {colors["operator"]};'
            elif token.type in [PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE]:
                color_style = f'color: {colors["table"]};'
            elif token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                color_style = f'color: {colors["column"]};'
            elif token.type in [PyDAXLexer.INTEGER_LITERAL, PyDAXLexer.REAL_LITERAL]:
                color_style = f'color: {colors["number"]};'
            elif token.type in [PyDAXLexer.SINGLE_LINE_COMMENT, PyDAXLexer.DELIMITED_COMMENT]:
                color_style = f'color: {colors["comment"]};'
            elif token.type == PyDAXLexer.STRING_LITERAL:
                color_style = f'color: {colors["string"]};'
            else:
                color_style = f'color: {colors["text_color"]};'

            # Add underline style and tooltip for violations
            title_attr = ''
            if is_violation:
                # Force red text for visibility
                # Also add a plain underline
                color_style += (
                    ' color: #ff0000 !important;'
                    ' text-decoration: underline;'
                    ' text-decoration-line: underline;'
                    ' text-decoration-style: wavy;'
                    ' text-decoration-color: #ff0000;'
                    ' -webkit-text-decoration-color: #ff0000;'
                    ' -webkit-text-decoration-style: wavy;'
                    ' text-underline-offset: 2px;'
                    ' cursor: help;'
                )
                # Aggregate overlapping rule names for this token span
                label_names: set[str] = set()
                if isinstance(start, int) and isinstance(stop, int):
                    for (s, e), names in violation_regions.items():
                        if not (e < start or s > stop):  # overlaps
                            label_names.update(names)
                if label_names:
                    names_text = ', '.join(sorted(label_names))
                    names_text_safe = html.escape(names_text, quote=False)
                    title_attr = f' title="{names_text_safe}"'

            if title_attr:
                html_output.append(f'<a href="#" style="{color_style} text-decoration: none;"{title_attr}>{safe_text}</a>')
            else:
                html_output.append(f'<span style="{color_style}">{safe_text}</span>')
            token = self.lexer.nextToken()

        html_output.append('</pre>')
        return ''.join(html_output)

    def save_html_with_violations_to_file(self, file_name: str, name: str = "", light: bool = True) -> None:
        """Saves the generated HTML with violation highlights to a file."""
        html_code = self.generate_html_with_violations(name=name, light=light)
        with open(file_name, 'w', encoding='utf-8') as file:
            file.write(html_code)
        print(f"HTML with violations saved to {file_name}")

    # endregion #! DAX Expression HTML Generation Methods

    # region #? Helper Methods

    def _get_original_token_text(self, token: Token) -> str:
        """Return the exact lexeme slice from the original expression when possible."""
        expr = self.dax_expression or ""
        fallback = getattr(token, 'text', '') or ""
        if not expr:
            return fallback

        try:
            start = getattr(token, 'start', None)
            stop = getattr(token, 'stop', None)
            if isinstance(start, int) and isinstance(stop, int):
                if stop < start:
                    start, stop = stop, start
                if start >= len(expr) or stop < 0:
                    return fallback
                start = max(0, start)
                stop = min(len(expr) - 1, stop)
                if start <= stop:
                    return expr[start:stop + 1]
        except Exception:
            return fallback

        return fallback

    # endregion #? Helper Methods