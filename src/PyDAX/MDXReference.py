from antlr4 import Token

from .DAXToken import DAXToken


class MDXName:
    """A name of an MDX query, as the parts it is written with: [Customer].[City] has the parts 'Customer' and 'City'.

    The parts carry no brackets, and a ']' written twice inside a name is one again.
    'tokens' holds the tokens the name is written with. It is the base of MDXReference and MDXDefinition, and
    the name of a cube is one too (MDXExpression.cubes).
    """

    def __init__(self, parts: list[str], tokens: list[Token]) -> None:
        self.parts: tuple[str, ...] = tuple(parts)
        self.tokens: list[DAXToken] = [DAXToken(token) for token in tokens]

    def __str__(self) -> str:
        return ".".join("[" + part.replace("]", "]]") + "]" for part in self.parts)

    def __eq__(self, value: object) -> bool:
        if type(value) is type(self):
            return self.parts == value.parts
        return False

    def __hash__(self) -> int:
        return hash(self.parts)


class MDXReference(MDXName):
    """A name that an MDX query reads from its cube.

    What the parts stand for depends on how many there are, and only the model can tell some of them apart:

    - [Measures].[Sales Amount]: a measure, the second part ('is_measure').
    - [Customer].[City]: the first part is a dimension, a table of a Power BI model. The second is one of its
      hierarchies: a column, or a hierarchy that a user built.
    - [Customer].[Geography].[City]: a level of a hierarchy, or a member of a column by its name.
    - [Total Sales]: one part alone can be a measure.

    The key of a member and a function after a name are not parts: [Customer].[City].&[12].Children has the
    parts 'Customer' and 'City'.
    """

    @property
    def is_measure(self) -> bool:
        """True for [Measures].[Sales Amount] and Measures.[Sales Amount]: the measure is the second part."""
        return len(self.parts) > 1 and self.parts[0].lower() == "measures"


class MDXDefinition(MDXName):
    """A name that an MDX query defines itself. It is no object of the cube.

    'kind' is "MEMBER" for WITH MEMBER, and "SET" for WITH SET and for the alias of a set: Head(...) AS [Top].
    """

    MEMBER = "MEMBER"
    SET = "SET"

    def __init__(self, kind: str, parts: list[str], tokens: list[Token]) -> None:
        super().__init__(parts, tokens)
        self.kind: str = kind

    def __eq__(self, value: object) -> bool:
        if isinstance(value, MDXDefinition):
            return self.kind == value.kind and self.parts == value.parts
        return False

    def __hash__(self) -> int:
        return hash((self.kind, self.parts))
