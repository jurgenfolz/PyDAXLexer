from .best_practice_rule import BestPracticeRule
from ..PyDAXLexer import PyDAXLexer
from antlr4 import Token
from ..DAXToken import DAXToken

rule_metadata = {
    "ID" : "AVOID_USING_CALENDARAUTO_FUNCTION",
    "Name" : "[DAX Expressions] Avoid using the CALENDARAUTO function",
    "Category": "DAX Expressions",
    "Description": "Avoid using the CALENDARAUTO function, as it scans all date columns in the model and may generate an unnecessarily large date range. Use CALENDAR with explicit start and end dates instead.",
    "Severity": 2,
    "short_name": "Avoid using the CALENDARAUTO function"
    }

class AvoidCalendarAuto(BestPracticeRule):
    def __init__(self) -> None:
        #Initialize the base BestPractiseRule with metadata

        super().__init__(
            id=rule_metadata["ID"],
            name=rule_metadata["Name"],
            description=rule_metadata["Description"],
            severity=rule_metadata["Severity"],
            category=rule_metadata["Category"],
            short_name=rule_metadata["short_name"],
        )

    def verify_violation(self, lexer : "PyDAXLexer") -> None:
        # Check if the DAX expression contains CALENDARAUTO function
        self.clear_violations()
        lexer.reset()
        token : Token = lexer.nextToken()

        while token.type != Token.EOF:
            if token.type == PyDAXLexer.CALENDARAUTO:
                self.violators_tokens.append(DAXToken(token))
                self.highlight_tokens.append(DAXToken(token))

            token = lexer.nextToken()

        self.verified = True