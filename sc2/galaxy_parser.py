from dataclasses import dataclass
from logging import getLogger
from os.path import dirname

import ply
from ply.lex import LexToken, lex
from ply.yacc import YaccProduction, yacc

logger = getLogger(__name__)
lex_logger = getLogger(ply.lex.__name__)
yacc_logger = getLogger(ply.yacc.__name__)

THIS_DIR = dirname(__file__)
MODULE_LEXER_TABLES = 'lextab'
MODULE_PARSER_TABLES = 'parsetab'
PARSER_DEBUG_FILE = 'parser.out'
LOG_FILE = 'galaxy_parser.log'


# region AST parts
class Node:
    """
    Base class for all members of abstract syntax tree.
    """
    __slots__ = ()


type GlobalStatements = list[GlobalStatement]
type GlobalStatement = Include | Variable | Function | Struct


@dataclass(slots=True)
class Include(Node):
    """
    Include statement.
    """
    library_name: str


@dataclass(slots=True)
class Variable(Node):
    """
    Completed variable declaration.
    """
    value: VarSimple | VarArray | VarConst


@dataclass(slots=True)
class VarSimple(Node):
    """
    Simple variable declaration.
    """
    type_name: str
    identifier: str


@dataclass(slots=True)
class VarArray(Node):
    """
    Array variable declaration.
    """
    type_name: str
    indexes: Indexes
    identifier: str
    terminated: bool = False


@dataclass(slots=True)
class VarConst(Node):
    """
    Const declaration.
    """
    type_name: str
    identifier: str
    value: Expression
    terminated: bool = False


type Indexes = list[Index]


@dataclass(slots=True)
class Index(Node):
    """
    Singular index declaration.
    """
    value: Expression


@dataclass(slots=True)
class Assignment(Node):
    """
    Assignment statement.
    """
    assignee: Assignable
    operator: str
    value: Expression


type Assignable = Identifier | IndexedIdentifier | MemberAccess


@dataclass(slots=True)
class Identifier(Node):
    """
    An identifier.
    """
    name: str


@dataclass(slots=True)
class IndexedIdentifier(Node):
    """
    An identifier with indexes.
    """
    name: str
    indexes: Indexes


@dataclass(slots=True)
class MemberAccess(Node):
    """
    Assignable with member access.
    """
    parent: Assignable
    member: Assignable


type Expression = (
        Literal
        | Assignable
        | FunctionCall
        | UnaryExpression
        | BinaryExpression
        | PExpression
)


@dataclass(slots=True)
class Literal(Node):
    """
    Literal expression.
    """
    value: None | bool | str


@dataclass(slots=True)
class UnaryExpression(Node):
    """
    An expression with unary operator.
    """
    operator: str
    expression: Expression


@dataclass(slots=True)
class BinaryExpression(Node):
    """
    An expression with binary operator.
    """
    op_l: Expression
    operator: str
    op_r: Expression


@dataclass(slots=True)
class PExpression(Node):
    """
    An expression inside parenthesis.
    """
    expression: Expression


type SimpleStatement = Assignment | Expression


@dataclass(slots=True)
class TerminatedStatement(Node):
    """
    Simple statement with a semicolon.
    """
    value: SimpleStatement


type CompleteStatement = (
        TerminatedStatement
        | Variable
        | Scope
        | If
        | While
        | For
        | BreakContinue
        | Return
)

type Statements = list[CompleteStatement]


@dataclass(slots=True)
class Scope(Node):
    """
    Scope declaration.
    """
    statements: Statements


@dataclass(slots=True)
class If(Node):
    """
    If statement.
    """
    condition: Expression
    true_statement: CompleteStatement
    false_statement: CompleteStatement | None = None


@dataclass(slots=True)
class While(Node):
    """
    While and do-while statement.
    """
    condition: Expression
    statement: CompleteStatement
    at_least_once: bool = False


@dataclass(slots=True)
class For(Node):
    """
    For statement.
    """
    init_clause: SimpleStatement
    condition: Expression
    iter_clause: SimpleStatement
    statement: CompleteStatement


@dataclass(slots=True)
class BreakContinue(Node):
    """
    Break and continue statement.
    """
    keyword: str


@dataclass(slots=True)
class Return(Node):
    """
    Return statement.
    """
    value: Expression | None = None


@dataclass(slots=True)
class Function(Node):
    """
    Function declaration.
    """
    rt_name: str
    identifier: str
    arg_list: list[VarSimple]
    scope: Scope | None = None


@dataclass(slots=True)
class FunctionCall(Node):
    """
    Function call expression.
    """
    identifier: str
    arg_list: list[Expression]


@dataclass(slots=True)
class Struct(Node):
    """
    Struct declaration.
    """
    identifier: str
    members: list[VarSimple | VarArray]


# endregion


def token_loc(t: LexToken, data: str, /) -> str:
    """
    Find location of the given token in the given data.
    """
    line_start = data.rfind('\n', 0, t.lexpos)
    return f'{t.lineno}:{t.lexpos - line_start}'


# noinspection PySingleQuotedDocstring,PyMethodMayBeStatic
class _ParserDefinition:
    def __init__(self, /, *, recreate_tables: bool = False, debug: bool = False) -> None:
        if recreate_tables:
            from pathlib import Path

            Path(THIS_DIR, f'{MODULE_LEXER_TABLES}.py').unlink(True)
            Path(THIS_DIR, f'{MODULE_PARSER_TABLES}.py').unlink(True)

        for k, v in self.simple_tokens.items():
            setattr(self, f't_{k}', v)

        self._lexer = lex(
            module=self,
            debug=debug,
            lextab=MODULE_LEXER_TABLES,
            optimize=True,
            outputdir=THIS_DIR,
            debuglog=lex_logger,
            errorlog=lex_logger,
            )
        self._parser = yacc(
            module=self,
            debug=debug,
            tabmodule=MODULE_PARSER_TABLES,
            optimize=True,
            debugfile=PARSER_DEBUG_FILE,
            outputdir=THIS_DIR,
            # debuglog=yacc_logger,  Use default logger to create PARSER_DEBUG_FILE
            errorlog=yacc_logger,
            )

    def parse(
            self,
            text: str,
            /,
            *,
            debug: bool = False,
            tracking: bool = False,
            ) -> GlobalStatements:
        if debug:
            return self._parser.parsedebug(text, self._lexer, debug=yacc_logger, tracking=tracking)

        if tracking:
            return self._parser.parseopt(text, self._lexer, debug=False, tracking=True)

        return self._parser.parseopt_notrack(text, self._lexer)

    reserved = {
        'null':     'NULL',
        'true':     'TRUE',
        'false':    'FALSE',
        'if':       'IF',
        'else':     'ELSE',
        'for':      'FOR',
        'do':       'DO',
        'while':    'WHILE',
        'break':    'BREAK',
        'continue': 'CONTINUE',
        'return':   'RETURN',
        'include':  'INCLUDE',
        'const':    'CONST',
        'struct':   'STRUCT',
        }

    # language=PythonVerboseRegExp
    simple_tokens = {
        **{v: k for k, v in reserved.items()},
        'LC':            r'\{',
        'RC':            r'}',
        'LB':            r'\[',
        'RB':            r']',
        'LP':            r'\(',
        'RP':            r'\)',
        'DOT':           r'\.',
        'COMMA':         r',',
        'SEMI':          r';',
        'PLUS':          r'\+',
        'MINUS':         r'-',
        'MUL':           r'\*',
        'DIV':           r'/',
        'MOD':           r'%',
        'B_NOT':         r'~',
        'B_AND':         r'&',
        'B_OR':          r'\|',
        'B_XOR':         r'\^',
        'LSHIFT':        r'<<',
        'RSHIFT':        r'>>',
        'L_NOT':         r'!',
        'L_AND':         r'&&',
        'L_OR':          r'\|\|',
        'EQ':            r'==',
        'NE':            r'!=',
        'GT':            r'>',
        'GE':            r'>=',
        'LT':            r'<',
        'LE':            r'<=',
        'ASSIGN_SIMPLE': r'=',
        'ASSIGN_OP':     r'(?:[-+*/%&|^]|<<|>>)=',
        'INT':           r'-?(?:0x)?\d+',
        'FLOAT':         r'-?(?:\d+\.\d*|\d*\.\d+)',
        'STRING':        r'"(?:[^\\\n]|\\.)*?"',
        }

    precedence = (
        ('left', 'COMMA'),
        ('right', 'ASSIGN_SIMPLE', 'ASSIGN_OP'),
        ('left', 'L_OR'),
        ('left', 'L_AND'),
        ('left', 'B_OR'),
        ('left', 'B_XOR'),
        ('left', 'B_AND'),
        ('left', 'EQ', 'NE'),
        ('left', 'LT', 'LE', 'GT', 'GE'),
        ('left', 'LSHIFT', 'RSHIFT'),
        ('left', 'PLUS', 'MINUS'),
        ('left', 'MUL', 'DIV', 'MOD'),
        ('right', 'L_NOT', 'B_NOT', 'UNARY'),
        ('left', 'LC', 'RC', 'LB', 'RB', 'LP', 'RP', 'DOT'),
        )

    tokens = (
        *simple_tokens,
        'NAME',
        )
    t_ignore = ' \t'
    t_ignore_COMMENT = r'//.*'

    # noinspection PyPep8Naming
    def t_NAME(self, t: LexToken, /) -> LexToken:
        r'[a-zA-Z_][a-zA-Z_0-9]*'
        t.type = self.reserved.get(t.value, 'NAME')
        return t

    # noinspection PyPep8Naming
    def t_NEWLINE(self, t: LexToken, /) -> None:
        r'\n+'
        self._lexer.lineno += len(t.value)

    def t_error(self, t: LexToken, /) -> None:
        logger.error(f'Invalid token {t.value!r} at {token_loc(t, self._lexer.lexdata)}')
        self._lexer.skip(len(t.value))

    grammar = """
        global_statements : global_statement
                          | global_statements global_statement
        global_statement : include
                         | variable
                         | function
                         | struct

        include : INCLUDE STRING SEMI

        variable : var_simple SEMI
                 | var_array SEMI
                 | var_const SEMI
        var_simple : NAME NAME
        var_array : NAME indexes NAME
        var_const : CONST NAME NAME ASSIGN_SIMPLE expression

        indexes : index
                | indexes index
        index : LB expression RB

        assignment : assignable ASSIGN_SIMPLE expression
                   | assignable ASSIGN_OP expression
        assignable : NAME
                   | NAME indexes
                   | assignable DOT assignable

        literal : NULL
                | TRUE
                | FALSE
                | INT
                | FLOAT
                | STRING
        expression : literal
                   | assignable
                   | function_call
                   | L_NOT expression
                   | B_NOT expression
                   | PLUS expression %prec UNARY
                   | MINUS expression %prec UNARY
                   | expression MUL expression
                   | expression DIV expression
                   | expression MOD expression
                   | expression PLUS expression
                   | expression MINUS expression
                   | expression LSHIFT expression
                   | expression RSHIFT expression
                   | expression LT expression
                   | expression LE expression
                   | expression GT expression
                   | expression GE expression
                   | expression EQ expression
                   | expression NE expression
                   | expression B_AND expression
                   | expression B_XOR expression
                   | expression B_OR expression
                   | expression L_AND expression
                   | expression L_OR expression
                   | LP expression RP

        empty :
        simple_statement: empty
                        | assignment
                        | expression
        complete_statement: simple_statement SEMI
                          | variable
                          | scope
                          | if
                          | while
                          | do_while
                          | for
                          | BREAK SEMI
                          | CONTINUE SEMI
                          | RETURN SEMI
                          | RETURN expression SEMI
        statements : complete_statement
                   | statements complete_statement

        scope : LC statements RC
        if : IF LP expression RP complete_statement
           | IF LP expression RP complete_statement ELSE complete_statement
        while : WHILE LP expression RP complete_statement
        do_while : DO complete_statement WHILE LP expression RP
        for : FOR LP simple_statement SEMI expression SEMI simple_statement RP complete_statement

        function : NAME NAME LP RP SEMI
                 | NAME NAME LP RP scope
                 | NAME NAME LP def_arguments RP SEMI
                 | NAME NAME LP def_arguments RP scope
        def_arguments : var_simple
                      | def_arguments COMMA var_simple
        function_call : NAME LP RP
                      | NAME LP call_arguments RP
        call_arguments : expression
                       | call_arguments COMMA expression

        struct : STRUCT NAME LC members RC
        members : member
                | members member
        member : var_simple SEMI
               | var_array SEMI
        """
    del grammar

    def p_error(self, t: LexToken | None, /) -> None:
        if t is None:
            logger.info(f'EOF is reached')
            return

        logger.error(f'Syntax error at {token_loc(t, self.lexer.lexdata)}')
        self._parser.errok()

    start = 'global_statements'

    def p_init_list(self, p: YaccProduction, /) -> None:
        """
        global_statements : global_statement
        statements : complete_statement
        indexes : index
        def_arguments : var_simple
        call_arguments : expression
        members : member
        """
        p[0] = [p[1]]

    def p_list_append(self, p: YaccProduction, /) -> None:
        """
        global_statements : global_statements global_statement
        statements : statements complete_statement
        indexes : indexes index
        members : members member
        """
        li: list = p[1]
        li.append(p[2])
        p[0] = li

    def p_argument_append(self, p: YaccProduction, /) -> None:
        """
        def_arguments : def_arguments COMMA var_simple
        call_arguments : call_arguments COMMA expression
        """
        li: list = p[1]
        li.append(p[3])
        p[0] = li

    def p_global_statement(self, p: YaccProduction, /) -> None:
        """
        global_statement : include
                         | variable
                         | function
                         | struct
        """
        p[0] = p[1]

    def p_include(self, p: YaccProduction, /) -> None:
        """
        include : INCLUDE STRING SEMI
        """
        p[0] = Include(p[2])

    def p_variable(self, p: YaccProduction, /) -> None:
        """
        variable : var_simple SEMI
                 | var_array SEMI
                 | var_const SEMI
        """
        p[0] = Variable(p[1])

    def p_var_simple(self, p: YaccProduction, /) -> None:
        """
        var_simple : NAME NAME
        """
        p[0] = VarSimple(p[1], p[2])

    def p_var_array(self, p: YaccProduction, /) -> None:
        """
        var_array : NAME indexes NAME
        """
        p[0] = VarArray(p[1], p[2], p[3])

    def p_var_const(self, p: YaccProduction, /) -> None:
        """
        var_const : CONST NAME NAME ASSIGN_SIMPLE expression
        """
        p[0] = VarConst(p[2], p[3], p[5])

    def p_index(self, p: YaccProduction, /) -> None:
        """
        index : LB expression RB
        """
        p[0] = Index(p[2])

    def p_assignment(self, p: YaccProduction, /) -> None:
        """
        assignment : assignable ASSIGN_SIMPLE expression
                   | assignable ASSIGN_OP expression
        """
        p[0] = Assignment(p[1], p[2], p[3])

    def p_assignable(self, p: YaccProduction, /) -> None:
        """
        assignable : NAME
        """
        p[0] = Identifier(p[1])

    def p_assignable_index(self, p: YaccProduction, /) -> None:
        """
        assignable : NAME indexes
        """
        p[0] = IndexedIdentifier(p[1], p[2])

    def p_assignable_member(self, p: YaccProduction, /) -> None:
        """
        assignable : assignable DOT assignable
        """
        p[0] = MemberAccess(p[1], p[3])

    def p_literal(self, p: YaccProduction, /) -> None:
        """
        literal : INT
                | FLOAT
                | STRING
        """
        p[0] = Literal(p[1])

    def p_literal_null(self, p: YaccProduction, /) -> None:
        """
        literal : NULL
        """
        p[0] = Literal(None)

    def p_literal_true(self, p: YaccProduction, /) -> None:
        """
        literal : TRUE
        """
        p[0] = Literal(True)

    def p_literal_false(self, p: YaccProduction, /) -> None:
        """
        literal : FALSE
        """
        p[0] = Literal(False)

    def p_expression(self, p: YaccProduction, /) -> None:
        """
        expression : literal
                   | assignable
                   | function_call
        """
        p[0] = p[1]

    def p_expression_unary(self, p: YaccProduction, /) -> None:
        """
        expression : L_NOT expression
                   | B_NOT expression
                   | PLUS expression %prec UNARY
                   | MINUS expression %prec UNARY
        """
        p[0] = UnaryExpression(p[1], p[2])

    def p_expression_binary(self, p: YaccProduction, /) -> None:
        """
        expression : expression MUL expression
                   | expression DIV expression
                   | expression MOD expression
                   | expression PLUS expression
                   | expression MINUS expression
                   | expression LSHIFT expression
                   | expression RSHIFT expression
                   | expression LT expression
                   | expression LE expression
                   | expression GT expression
                   | expression GE expression
                   | expression EQ expression
                   | expression NE expression
                   | expression B_AND expression
                   | expression B_XOR expression
                   | expression B_OR expression
                   | expression L_AND expression
                   | expression L_OR expression
        """
        p[0] = BinaryExpression(p[1], p[2], p[3])

    def p_expression_p(self, p: YaccProduction, /) -> None:
        """
        expression : LP expression RP
        """
        p[0] = PExpression(p[1])

    def p_empty(self, p: YaccProduction, /) -> None:
        """
        empty :
        """

    def p_simple_statement(self, p: YaccProduction, /) -> None:
        """
        simple_statement : empty
                         | assignment
                         | expression
        """
        p[0] = p[1]

    def p_complete_statement(self, p: YaccProduction, /) -> None:
        """
        complete_statement : variable
                           | scope
                           | if
                           | while
                           | do_while
                           | for
        """
        p[0] = p[1]

    def p_terminate_simple_statement(self, p: YaccProduction, /) -> None:
        """
        complete_statement : simple_statement SEMI
        """
        p[0] = TerminatedStatement(p[1])

    def p_break_continue_statement(self, p: YaccProduction, /) -> None:
        """
        complete_statement : BREAK SEMI
                           | CONTINUE SEMI
        """
        p[0] = BreakContinue(p[1])

    def p_return_statement_simple(self, p: YaccProduction, /) -> None:
        """
        complete_statement : RETURN SEMI
        """
        p[0] = Return()

    def p_return_statement(self, p: YaccProduction, /) -> None:
        """
        complete_statement : RETURN expression SEMI
        """
        p[0] = Return(p[2])

    def p_scope(self, p: YaccProduction, /) -> None:
        """
        scope : LC statements RC
        """
        p[0] = Scope(p[2])

    def p_if(self, p: YaccProduction, /) -> None:
        """
        if : IF LP expression RP complete_statement
        """
        p[0] = If(p[3], p[5])

    def p_if_else(self, p: YaccProduction, /) -> None:
        """
        if : IF LP expression RP complete_statement ELSE complete_statement
        """
        p[0] = If(p[3], p[5], p[7])

    def p_while(self, p: YaccProduction, /) -> None:
        """
        while : WHILE LP expression RP complete_statement
        """
        p[0] = While(p[3], p[5])

    def p_do_while(self, p: YaccProduction, /) -> None:
        """
        do_while : DO complete_statement WHILE LP expression RP
        """
        p[0] = While(statement=p[2], condition=p[5], at_least_once=True)

    def p_for(self, p: YaccProduction, /) -> None:
        """
        for : FOR LP simple_statement SEMI expression SEMI simple_statement RP complete_statement
        """
        p[0] = For(
            init_clause=p[3],
            condition=p[5],
            iter_clause=p[7],
            statement=p[9],
            )

    def p_function_h_no_args(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME LP RP SEMI
        """
        p[0] = Function(p[1], p[2], [])

    def p_function_h(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME LP def_arguments RP SEMI
        """
        p[0] = Function(p[1], p[2], p[4])

    def p_function_no_args(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME LP RP scope
        """
        p[0] = Function(p[1], p[2], [], p[5])

    def p_function(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME LP def_arguments RP scope
        """
        p[0] = Function(p[1], p[2], p[4], p[6])

    def p_function_call_no_args(self, p: YaccProduction, /) -> None:
        """
        function_call : NAME LP RP
        """
        p[0] = FunctionCall(p[1], [])

    def p_function_call(self, p: YaccProduction, /) -> None:
        """
        function_call : NAME LP call_arguments RP
        """
        p[0] = FunctionCall(p[1], p[3])

    def p_struct(self, p: YaccProduction, /) -> None:
        """
        struct : STRUCT NAME LC members RC
        """
        p[0] = Struct(p[2], p[4])

    def p_struct_member(self, p: YaccProduction, /) -> None:
        """
        member : var_simple SEMI
               | var_array SEMI
        """
        p[0] = p[1]


if __name__ == '__main__':
    _parser = _ParserDefinition()
