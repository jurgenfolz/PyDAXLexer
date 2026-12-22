from antlr4 import InputStream

from .PyDAXLexer import PyDAXLexer
from .utils import code_tokens, word_of

DAX = "DAX"
MDX = "MDX"


def query_language(text: str) -> str | None:
    """Tell whether a query is written in DAX or in MDX.

    Both languages run on the same engine, and a tool that sends a query often does not say which one it is.
    Comments do not count, and upper and lower case do not matter.

    Returns "DAX" when the query starts with DEFINE or EVALUATE.
    Returns "MDX" when it starts with WITH MEMBER or WITH SET, or puts a set ON COLUMNS, ON ROWS, ON 0 or ON 1.
    Returns None for any other text: a single DAX expression, SQL, an empty text.
    """
    lexer = PyDAXLexer(InputStream(text if isinstance(text, str) else ""))
    lexer.removeErrorListeners()
    tokens = code_tokens(lexer)
    words = [word_of(token) for token in tokens]

    if words[:1] in (["DEFINE"], ["EVALUATE"]):
        return DAX
    if words[:2] in (["WITH", "MEMBER"], ["WITH", "SET"]):
        return MDX
    for index in range(len(tokens) - 1):
        if words[index] != "ON":
            continue
        axis = tokens[index + 1]
        if words[index + 1] in ("COLUMNS", "ROWS") or (axis.type == PyDAXLexer.INTEGER_LITERAL and axis.text in ("0", "1")):
            return MDX
    return None
