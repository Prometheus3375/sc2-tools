__all__ = 'parse_code',

from collections import deque
from logging import getLogger
from os.path import dirname

import ply
from ply.lex import LexToken, lex
from ply.yacc import YaccProduction, YaccSymbol, yacc

from .ast import *

logger = getLogger(__name__)
lex_logger = getLogger(ply.lex.__name__)
yacc_logger = getLogger(ply.yacc.__name__)

THIS_DIR = dirname(__file__)
PARSER_DEBUG_FILE = 'parser_debug.txt'
MODULE_PARSER_TABLES = 'parser_tables'


def parse_code(
        text: str,
        /,
        *,
        debug_lex: bool = False,
        debug_yacc: bool = True,
        debug_parsing: bool = False,
        ) -> GlobalStatements:
    """
    Parses the given code and returns an abstract syntax tree.
    :param text: The code to parse.
    :param debug_lex: Whether to debug :class:`Lexer` creation.
      Defaults to ``False``.
    :param debug_yacc: Whether to debug :class:`LRParser` creation.
      With this flag set the parser creates a text file with state descriptions
      and a helper module with tables.
      Defaults to ``True``.
    :param debug_parsing: Whether to debug the parsing process
      at the cost of greatly reduced parsing speed.
      Defaults to ``False``.
    """
    parser = Parser(debug_lex=debug_lex, debug_yacc=debug_yacc)
    result = parser.parse(text, debug=debug_parsing)
    return result


def token_loc(t: LexToken, data: str, /) -> str:
    """
    Find location of the given token in the given data.
    """
    line_start = data.rfind('\n', 0, t.lexpos)
    return f'{t.lineno}:{t.lexpos - line_start}'


# noinspection PySingleQuotedDocstring,PyMethodMayBeStatic,PyPep8Naming
class Parser:
    def __init__(self, /, *, debug_lex: bool = False, debug_yacc: bool = True) -> None:
        for k, v in self.simple_tokens.items():
            setattr(self, f't_{k}', v)

        self._lexer = lex(
            module=self,
            debug=debug_lex,
            # While optimize flag enables saving lexer tables to a module,
            # it also disables various validations (ply/lex.py:359 and ply/lex.py:907).
            # With this flag set to False, no module is created,
            # and hence, arguments 'lextab' and 'outputdir' are not used.
            optimize=False,
            debuglog=lex_logger,
            errorlog=lex_logger,
            )
        self._parser = yacc(
            module=self,
            debug=debug_yacc,
            # Optimize flag is useless because
            # existing parser tables are still read even if this flag is set.
            # Instead, this flag prevents signature validation which is important.
            optimize=False,
            tabmodule=MODULE_PARSER_TABLES,
            debugfile=PARSER_DEBUG_FILE,
            outputdir=THIS_DIR,
            # Use default logger for debug to create PARSER_DEBUG_FILE.
            # debuglog=yacc_logger,
            errorlog=yacc_logger,
            )

        self.scope_level = 0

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
            # https://ply.readthedocs.io/en/latest/ply.html#line-number-and-position-tracking
            return self._parser.parseopt(text, self._lexer, debug=False, tracking=True)

        return self._parser.parseopt_notrack(text, self._lexer)

    # region Lexer tokens
    keywords = {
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

    simple_tokens = {v: k for k, v in keywords.items()}
    assert len(keywords) == len(simple_tokens), 'some keywords have the same token name'
    # language=PythonVerboseRegExp
    simple_tokens |= {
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
        # Keep INT as a separate token or
        # unite all numbers into one token with \d+ being the last option
        # because \d+ must be checked as the last option to properly parse floats.
        # Lex sorts tokens according to their regex length, from greatest to least.
        'INT':           r'\d+',
        'INTB':          r'0[bB][01]+|0[xX][0-9a-fA-F]+',
        'FLOAT':         r'\d+\.\d*|\d*\.\d+',
        # Define separate tokens for negative numbers
        # to properly handle binary expressions
        # when there is no space character after a minus character.
        # (expr)-number
        'N_INT':         r'-\d+',
        'N_INTB':        r'-(?:0[bB][01]+|0[xX][0-9a-fA-F]+)',
        'N_FLOAT':       r'-(?:\d+\.\d*|\d*\.\d+)',
        'STRING':        r'"(?:[^\\\n]|\\.)*?"',
        }

    precedence = (
        # https://en.cppreference.com/w/c/language/operator_precedence.html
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
        # ('left', 'LC', 'RC', 'LB', 'RB', 'LP', 'RP', 'DOT'),
        ('left', 'RP', 'DOT'),
        # Required for proper if-else parsing.
        ('left', 'ELSE'),
        )

    tokens = (
        'LC',
        *simple_tokens,
        'NAME',
        )
    t_ignore = ' \t'
    t_ignore_COMMENT = r'//.*'

    def t_LC(self, t: LexToken, /) -> LexToken:
        r'\{'
        self.scope_level += 1
        return t

    def t_NAME(self, t: LexToken, /) -> LexToken:
        r'[a-zA-Z_][a-zA-Z_0-9]*'
        t.type = self.keywords.get(t.value, 'NAME')
        return t

    def t_NEWLINE(self, t: LexToken, /) -> None:
        r'\n+'
        self._lexer.lineno += len(t.value)

    # endregion

    def t_error(self, t: LexToken, /) -> None:
        logger.error(f'Invalid token {t.value!r} at {token_loc(t, self._lexer.lexdata)}')
        self._lexer.skip(len(t.value))

    def p_error(self, t: LexToken | None, /) -> None:
        if t is None:
            logger.info(f'EOF is reached')
            return

        last = self._parser.symstack[-1]
        if isinstance(last, YaccSymbol):
            msg = f'Last symbol in the stack is {last.type!r}'
            if hasattr(last, 'value'):
                value = repr(last.value)
                if len(value) > ply.yacc.resultlimit:
                    p1_end = ply.yacc.resultlimit // 2
                    p2_start = p1_end - ply.yacc.resultlimit
                    value = f'{value[:p1_end]} ... {value[p2_start:]}'
                msg = f'{msg} with value {value}'
        else:
            msg = f'Last element in the stack is {last!r}'

        logger.error(
            f'Unexpected token {t.type!r} with value {t.value!r} '
            f'at {token_loc(t, self._lexer.lexdata)}. {msg}',
            )
        self._parser.errok()

    start = 'global_statements'

    # region Parsing rules
    def p_empty(self, p: YaccProduction, /) -> None:
        """
        empty :
        """
        p[0] = Empty

    def p_init_list(self, p: YaccProduction, /) -> None:
        """
        global_statements : global_statement
        statements : statement
        indexes : index
        def_arguments : var_simple
        call_arguments : expression
        members : member
        """
        p[0] = [p[1]]

    def p_list_append(self, p: YaccProduction, /) -> None:
        """
        global_statements : global_statements global_statement
        statements : statements statement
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

    def p_union_reduce(self, p: YaccProduction, /) -> None:
        """
        global_statement : include
                         | variable
                         | function
                         | struct
        negative_number : N_INT
                        | N_INTB
                        | N_FLOAT
        expression : literal
                   | assignable
                   | function_call
        evaluation : empty
                   | assignment
                   | expression
        statement : variable
                  | scope
                  | if
                  | while
                  | do_while
                  | for
        member : var_simple SEMI
               | var_array SEMI
        """
        p[0] = p[1]

    def p_include(self, p: YaccProduction, /) -> None:
        """
        include : INCLUDE STRING
        """
        p[0] = Include(p[2])

    def p_variable(self, p: YaccProduction, /) -> None:
        """
        variable : var_simple SEMI
                 | var_array SEMI
                 | var_assign SEMI
        """
        p[0] = Variable(p[1], scope_level=self.scope_level)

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

    def p_var_assign(self, p: YaccProduction, /) -> None:
        """
        var_assign : NAME NAME ASSIGN_SIMPLE expression
        """
        p[0] = VarAssign(p[1], p[2], p[4])

    def p_var_const(self, p: YaccProduction, /) -> None:
        """
        var_assign : CONST NAME NAME ASSIGN_SIMPLE expression
        """
        p[0] = VarAssign(p[2], p[3], p[5], is_const=True)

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
                | INTB
                | FLOAT
                | negative_number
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

    def p_expression_paren(self, p: YaccProduction, /) -> None:
        """
        expression : LP expression RP
        """
        p[0] = PExpression(p[2])

    def p_expression_negative(self, p: YaccProduction, /) -> None:
        """
        expression : expression negative_number
        """
        p[0] = BinaryExpression(p[1], '-', Literal(p[2][1:]))

    def p_terminated_evaluation(self, p: YaccProduction, /) -> None:
        """
        statement : evaluation SEMI
        """
        p[0] = TerminatedEvaluation(p[1], scope_level=self.scope_level)

    def p_break_continue_statement(self, p: YaccProduction, /) -> None:
        """
        statement : BREAK SEMI
                  | CONTINUE SEMI
        """
        p[0] = BreakContinue(p[1], scope_level=self.scope_level)

    def p_return_statement_simple(self, p: YaccProduction, /) -> None:
        """
        statement : RETURN SEMI
        """
        p[0] = Return(scope_level=self.scope_level)

    def p_return_statement(self, p: YaccProduction, /) -> None:
        """
        statement : RETURN expression SEMI
        """
        p[0] = Return(p[2], scope_level=self.scope_level)

    def p_scope(self, p: YaccProduction, /) -> None:
        """
        scope : LC statements RC
        """
        self.scope_level -= 1
        p[0] = Scope(p[2], scope_level=self.scope_level)

    def p_scope_empty(self, p: YaccProduction, /) -> None:
        """
        scope : LC RC
        """
        self.scope_level -= 1
        p[0] = Scope([], scope_level=self.scope_level)

    def p_if(self, p: YaccProduction, /) -> None:
        """
        if : IF LP expression RP statement
        """
        p[0] = If(p[3], p[5], scope_level=self.scope_level)

    def p_if_else(self, p: YaccProduction, /) -> None:
        """
        if : IF LP expression RP statement ELSE statement
        """
        st = p[7]
        if isinstance(st, IfElse):
            st.else_if_statements.appendleft(
                If(st.condition, st.then_statement, scope_level=self.scope_level),
                )
            st.condition = p[3]
            st.then_statement = p[5]
            # Scope level of st is unchanged.
            p[0] = st
        elif isinstance(st, If):
            else_ifs = deque()
            else_ifs.append(st)
            p[0] = IfElse(p[3], p[5], else_ifs, None, scope_level=self.scope_level)
        else:
            p[0] = IfElse(p[3], p[5], deque(), st, scope_level=self.scope_level)

    def p_while(self, p: YaccProduction, /) -> None:
        """
        while : WHILE LP expression RP statement
        """
        p[0] = While(p[3], p[5], scope_level=self.scope_level)

    def p_do_while(self, p: YaccProduction, /) -> None:
        """
        do_while : DO statement WHILE LP expression RP SEMI
        """
        p[0] = While(
            statement=p[2],
            condition=p[5],
            at_least_once=True,
            scope_level=self.scope_level,
            )

    def p_for(self, p: YaccProduction, /) -> None:
        """
        for : FOR LP evaluation SEMI evaluation SEMI evaluation RP statement
        """
        p[0] = For(
            init_clause=p[3],
            condition=p[5],
            iter_clause=p[7],
            statement=p[9],
            scope_level=self.scope_level,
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
        struct : STRUCT NAME LC members RC SEMI
        """
        self.scope_level -= 1
        p[0] = Struct(p[2], p[4])

    # endregion
