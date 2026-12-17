"""Hand-written base class of the generated PyDAXLexer (see `superClass` in PyDAXLexer.g4).

The grammar is case-insensitive, like DAX. A side effect is that every word spelled like a DAX
function or keyword leaves the generated lexer as a keyword token: "Calendar" is CALENDAR and
"Rank" is RANK. DAX only reads such a word as a keyword where it is used as one, and models are
full of tables and variables named like functions:

    Calendar[Date]        COUNTROWS(Year)        VAR Rank = ... RETURN Rank

This class looks at the neighbouring tokens and hands those words out as plain identifiers
(TABLE_OR_VARIABLE on the default channel), so the rest of the package sees the table or
variable they are.

A few words are also options of a function, such as YEAR in DATEADD(..., -1, YEAR). They are read as the
option after a comma inside one of the functions that take it (see FUNCTION_OPTIONS), and as a name
everywhere else: CROSSJOIN(Sales, Year).

Known limit: a table named like an option of the very function it is passed to is read as the option,
e.g. a table named First in INDEX(1, First).
"""
from collections import deque
import sys
from typing import TextIO

from antlr4 import InputStream, Lexer, Token


INTERVALS = ("YEAR", "QUARTER", "MONTH", "WEEK", "DAY", "HOUR", "MINUTE", "SECOND")
DATA_TYPES = (
    "INTEGER", "INT64", "DOUBLE", "CURRENCY", "DECIMAL", "NUMERIC", "STRING", "TEXT", "BOOLEAN", "DATETIME", "VARIANT",
)
DIRECTIONS = ("BOTH", "NONE", "ONEWAY", "ONEWAYRIGHTFILTERSLEFT", "ONEWAYLEFTFILTERSRIGHT")
#: The blanks and reset arguments of the window functions and of the visual calculation functions
WINDOW_OPTIONS = ("KEEP", "FIRST", "LAST", "NONE")


class PyDAXLexerBase(Lexer):

    #: Words that DAX never reads as a name without quotes: COUNTROWS(Order) is an error in Power BI.
    RESERVED_WORDS = (
        "DEFINE", "MEASURE", "TABLE_KEYWORD", "COLUMN", "EVALUATE", "ORDER", "BY", "START", "AT", "VAR", "RETURN", "IN",
        "ASC", "DESC", "SKIP_", "DENSE", "TRUE", "FALSE", "AND", "OR", "NOT",
    )

    #: The functions that take some words as an option, with those words.
    FUNCTION_OPTIONS = {
        "DATEADD": INTERVALS + ("BLANKS",),
        "DATEDIFF": INTERVALS,
        "DATESINPERIOD": INTERVALS,
        "PARALLELPERIOD": INTERVALS,
        "CONVERT": DATA_TYPES,
        "DATATABLE": DATA_TYPES,
        "EXTERNALMEASURE": DATA_TYPES,
        "PATHITEM": DATA_TYPES,
        "PATHITEMREVERSE": DATA_TYPES,
        "CROSSFILTER": DIRECTIONS,
        "ORDERBY": ("BLANKS",),
        "WINDOW": ("ABS", "REL") + WINDOW_OPTIONS,
        "INDEX": WINDOW_OPTIONS,
        "OFFSET": WINDOW_OPTIONS,
        "RANK": WINDOW_OPTIONS,
        "ROWNUMBER": WINDOW_OPTIONS,
        "RUNNINGSUM": WINDOW_OPTIONS,
        "MOVINGAVERAGE": WINDOW_OPTIONS,
        "RANGE": WINDOW_OPTIONS,
        "PREVIOUS": WINDOW_OPTIONS,
        "NEXT": WINDOW_OPTIONS,
        "FIRST": WINDOW_OPTIONS,
        "LAST": WINDOW_OPTIONS,
    }

    #: The words of a parameter definition of a user-defined function: (x : SCALAR INT64 VAL) => ...
    PARAMETER_WORDS = ("ANYVAL", "ANYREF", "SCALAR", "VAL", "EXPR")

    #: Keywords that come right before an expression. A [Measure] after one of them is not qualified by it:
    #: RETURN [Sales], NOT [Is Active], ORDER BY [Sales].
    EXPRESSION_PREFIX_KEYWORDS = ("RETURN", "NOT", "IN", "BY", "AT", "EVALUATE", "AND", "OR")

    def __init_subclass__(cls, **kwargs) -> None:
        # Runs once, when the generated lexer class is created: only then do the token types exist.
        super().__init_subclass__(**kwargs)
        cls._reserved_types = frozenset(getattr(cls, name) for name in cls.RESERVED_WORDS)
        cls._function_options = {
            function: frozenset(getattr(cls, name) for name in names) for function, names in cls.FUNCTION_OPTIONS.items()
        }
        cls._option_types = frozenset(getattr(cls, name) for name in cls.PARAMETER_WORDS).union(*cls._function_options.values())
        # A name never follows one of these directly, so an option word after them is an option: ASC BLANKS LAST
        cls._types_before_an_option = cls._option_types | {cls.ASC, cls.DESC, cls.COLON, cls.TABLE_KEYWORD, cls.TABLE_OR_VARIABLE}
        cls._expression_prefix_types = frozenset(getattr(cls, name) for name in cls.EXPRESSION_PREFIX_KEYWORDS)
        cls._code_channels = (Token.DEFAULT_CHANNEL, cls.KEYWORD_CHANNEL)

    def __init__(self, input: InputStream = None, output: TextIO = sys.stdout) -> None:
        super().__init__(input, output)
        self._pending: deque[Token] = deque()  # tokens read ahead of the one being handed out
        self._previous: Token | None = None  # last token handed out that is not whitespace or a comment
        self._keyword_named_variables: set[str] = set()  # lowercase names from VAR <keyword> = ...
        self._open_calls: list[str] = []  # uppercase text before each open parenthesis: the function of a call

    def reset(self) -> None:
        super().reset()
        self._pending.clear()
        self._previous = None
        self._keyword_named_variables.clear()
        self._open_calls.clear()

    def nextToken(self) -> Token:
        token = self._pending.popleft() if self._pending else super().nextToken()
        if token.channel == self.KEYWORD_CHANNEL and self._is_identifier(token):
            token.type = self.TABLE_OR_VARIABLE
            token.channel = Token.DEFAULT_CHANNEL
        if token.channel in self._code_channels:
            if token.type == self.OPEN_PARENS:
                self._open_calls.append(self._previous.text.upper() if self._previous is not None else "")
            elif token.type == self.CLOSE_PARENS and self._open_calls:
                self._open_calls.pop()
            self._previous = token
        return token

    def _is_identifier(self, keyword: Token) -> bool:
        """True when this keyword token is used as the name of a table or a variable."""
        if self._previous is not None and self._previous.type == self.VAR and keyword.type not in (self.VAR, self.RETURN):
            # VAR <name>: remember the name, so later uses of it are read as the variable too
            self._keyword_named_variables.add(keyword.text.lower())
            return True

        following = self._peek().type
        if following == self.COLUMN_OR_MEASURE:
            # <table>[column], unless the keyword just precedes an expression: RETURN [Sales]
            return keyword.type not in self._expression_prefix_types
        if following == self.OPEN_PARENS:
            return False  # a call such as SUM( or YEAR(, or a keyword before a parenthesis: NOT (
        if keyword.text.lower() in self._keyword_named_variables:
            return True
        # Not a call: the word is a table, e.g. COUNTROWS(Product), unless DAX reads it as a keyword here
        return keyword.type not in self._reserved_types and not self._is_option(keyword)

    def _is_option(self, keyword: Token) -> bool:
        """True when this keyword token is an option: YEAR in DATEADD(..., -1, YEAR) or LAST in ASC BLANKS LAST."""
        if self._previous is None or keyword.type not in self._option_types:
            return False
        if self._previous.type == self.COMMA:
            function = self._open_calls[-1] if self._open_calls else ""
            return keyword.type in self._function_options.get(function, ())
        return self._previous.type in self._types_before_an_option

    def _peek(self) -> Token:
        """The next token that is not whitespace or a comment, without handing it out yet."""
        for token in self._pending:
            if token.channel in self._code_channels:
                return token
        while True:
            token = super().nextToken()
            self._pending.append(token)
            if token.channel in self._code_channels:
                return token
