__all__ = 'parse_file', 'GalaxyParsingError'

from collections import Counter, deque
from collections.abc import Iterator
from logging import CRITICAL, DEBUG, ERROR, INFO, WARNING, getLogger
from os.path import dirname, realpath
from pathlib import Path
from typing import Any, NotRequired, TYPE_CHECKING, TypedDict, Unpack

import ply
from ply.lex import LexToken, Lexer, lex
from ply.yacc import YaccProduction, YaccSymbol, yacc

from common.types import AnyPath
from .ast import *
from .operators import *
from .types import *

if TYPE_CHECKING:
    from dataclasses import dataclass


    @dataclass
    class LexToken(LexToken):
        type: str
        value: str
        lineno: int
        lexpos: int
        lexer: Lexer


    @dataclass
    class YaccSymbol(YaccSymbol):
        type: str
        value: Any
        lineno: int
        endlineno: int
        lexpos: int
        endlexpos: int

logger = getLogger(__name__)
lex_logger = getLogger(ply.lex.__name__)
yacc_logger = getLogger(ply.yacc.__name__)

THIS_DIR = dirname(__file__)
PARSER_DEBUG_FILE = 'parser_debug.txt'
MODULE_PARSER_TABLES = 'parser_tables'


# todo Create a registry of parser messages.
#  Every message has a template as t-string and an integer code.
#  All logging functions will accept message objects instead of strings.
#  Add configuration for suppressing messages based on their code.


def parse_file(
        filepath: AnyPath,
        /,
        *,
        lookup_directories: list[AnyPath],
        debug_lex: bool = False,
        debug_yacc: bool = True,
        debug_parsing: bool = False,
        ) -> AST:
    """
    Parses the code inside the given file and returns the resulting abstract syntax tree.
    :param filepath: Path to the file to parse.
    :param lookup_directories: List of directories
      where to search for files specified in include statements.
      Every directory is searched recursively in the given order.
      The directory of the given file is searched first.
    :param debug_lex: Whether to debug creation of :class:`~ply.lex.Lexer`.
      Defaults to ``False``.
    :param debug_yacc: Whether to debug creation of :class:`~ply.yacc.LRParser`.
      With this flag set the parser creates a text file with state descriptions
      and a helper module with tables.
      Defaults to ``True``.
    :param debug_parsing: Whether to debug the parsing process
      at the cost of greatly reduced parsing speed.
      Defaults to ``False``.
    """
    filepath = realpath(filepath, strict=True)
    filepath_obj = Path(filepath)
    this_file = filepath_obj.as_posix().lower()
    filedir = filepath_obj.parent
    dirs = {Path(realpath(p, strict=True)): None for p in lookup_directories}
    dirs.pop(filedir, None)
    # Include this file if its extensions is not .galaxy.
    # Otherwise, it will be included when traversing its directory.
    known_files: dict[str, None] = {} if this_file.endswith('.galaxy') else {this_file: None}
    for directory in (filedir, *dirs):
        # Sort files to make their order deterministic.
        for file in sorted(directory.rglob('*.galaxy', case_sensitive=False)):
            known_files[file.as_posix().lower()] = None

    parser = Parser(
        known_files=tuple(known_files),
        pending_files=set(),
        parsed_files={},
        external_namespace={},
        debug_lex=debug_lex,
        debug_yacc=debug_yacc,
        debug_parsing=debug_parsing,
        )
    return parser.parse_file(filepath)


class GalaxyParsingError(Exception):
    """
    An error during parsing Galaxy script.
    """


class _VariableKwargs(TypedDict):
    """
    Keyword arguments for :meth:`~Parser._declare_variable`.
    """
    type: Type
    identifier: str
    value: NotRequired[Expression | None]
    is_const: NotRequired[bool]


class _FunctionKwargs(TypedDict):
    """
    Keyword arguments for :meth:`~Parser._declare_function`.
    """
    return_type: Type
    identifier: str
    parameters: list[Parameter]
    scope: NotRequired[FunctionScope | None]
    is_native: NotRequired[bool]


# noinspection PySingleQuotedDocstring,PyMethodMayBeStatic,PyPep8Naming
class Parser:
    """
    Stateful code parser for Galaxy script.
    """
    __slots__ = (
        '_lexer',
        '_parser',
        '_debug_parsing',
        'file',
        'log_count',
        'scope_level',
        'known_files',
        'pending_files',
        'parsed_files',
        'external_namespace',
        'global_namespace',
        'static_identifiers',
        'local_namespace',
        'unknown_types',
        )

    def __init__(
            self,
            /,
            *,
            known_files: tuple[str, ...],
            pending_files: set[str],
            parsed_files: dict[str, AST],
            external_namespace: Namespace,
            debug_lex: bool,
            debug_yacc: bool,
            debug_parsing: bool,
            ) -> None:
        """
        :param known_files: List of files that is searched when include statement in encountered.
        :param pending_files: List of files that are currently parsed.
          It is used to detect circular include statements.
        :param parsed_files: Files that were already parsed with their :class:`AST`.
          It is used to skip files that are included several times.
        :param external_namespace: Namespace with identifiers defined in files parsed before.
        :param debug_lex: Whether to debug creation of :class:`~ply.lex.Lexer`.
        :param debug_yacc: Whether to debug creation of :class:`~ply.yacc.LRParser`.
        :param debug_parsing: Whether to debug the parsing process
          at the cost of greatly reduced parsing speed.
          This flag is also used by parsers created for include statements.
        """
        self.file = ''
        self.log_count = Counter()
        self.scope_level = 0

        self.known_files = known_files
        self.pending_files: set[str] = pending_files
        self.parsed_files: dict[str, AST] = parsed_files

        self.external_namespace: Namespace = external_namespace
        self.global_namespace: Namespace = {}
        self.static_identifiers: set[str] = set()
        self.local_namespace: Namespace = {}
        self.unknown_types: dict[str, UnknownType] = {}

        # region Lexer and yacc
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
        self._debug_parsing = debug_parsing
        # endregion

    # Required for proper lexer and yacc creation.
    def __dir__(self, /) -> Iterator[str]:
        for attr in super().__dir__():
            if attr in self.__slots__ and not hasattr(self, attr):
                continue

            yield attr

    def parse_file(self, filepath: str, /) -> AST:
        """
        Parses the given file and returns the resulting abstract syntax tree.

        The given filepath must be canonical.
        """
        with open(filepath) as f:
            text = f.read()

        self.pending_files.add(filepath)
        ast = self._parse(filepath, text)
        self.pending_files.remove(filepath)
        return ast

    def parse_code(self, text: str, /) -> AST:
        """
        Parses the given code and returns the resulting abstract syntax tree.
        """
        return self._parse('<input>', text)

    def _parse(self, file: str, text: str, /) -> AST:
        self.file = file
        loc = Loc(file)
        self.log_info('Parsing is started', loc)

        # This parser requires tracking for grammar symbols.
        # It doesn't increase the parsing time that much (unlike debugging).
        # More about it in the link below.
        # https://ply.readthedocs.io/en/latest/ply.html#line-number-and-position-tracking
        if self._debug_parsing:
            result = self._parser.parsedebug(text, self._lexer, debug=yacc_logger, tracking=True)
        else:
            result = self._parser.parseopt(text, self._lexer, debug=False, tracking=True)

        self.log_info(
            f'Parsing is finished. '
            f'Errors: {self.error_count}, '
            f'warnings: {self.warning_count}',
            loc,
            )

        return AST(
            global_statements=result,
            namespace=self.global_namespace,
            static_identifiers=self.static_identifiers,
            )

    def include_file(self, filepath: str, /) -> AST:
        """
        If the given file was already parsed, returns its abstract syntax tree.
        Otherwise, creates a separate parser to parse the given file,
        adds its global namespace to the global namespace of this parser,
        and returns the abstract syntax tree of the file.

        The given filepath must be canonical.
        """
        ast = self.parsed_files.get(filepath)
        # If the given file is inside parsed_files,
        # its globals were already added to the global namespace.
        if ast is None:
            # Copy external namespace and add non-static globals to it.
            # If a name is already present, do not overwrite.
            # All redeclaration errors were already emitted.
            external_namespace = self.external_namespace.copy()
            for name in self.global_namespace:
                if name not in self.static_identifiers:
                    external_namespace.setdefault(name, self.global_namespace[name])

            parser = Parser(
                known_files=self.known_files,
                pending_files=self.pending_files,
                parsed_files=self.parsed_files,
                external_namespace=external_namespace,
                debug_lex=False,
                debug_yacc=False,
                debug_parsing=self._debug_parsing,
                )
            ast = self.parsed_files[filepath] = parser.parse_file(filepath)

            # Copy non-static globals of this AST to the global namespace.
            # If a name is already present, do not overwrite.
            # All redeclaration errors were already emitted.
            for name in ast.namespace:
                if name not in ast.static_identifiers:
                    self.global_namespace.setdefault(name, ast.namespace[name])

        return ast

    # region Logging
    @property
    def warning_count(self, /) -> int:
        """
        Number of emitted warnings.
        """
        return self.log_count[WARNING]

    @property
    def error_count(self, /) -> int:
        """
        Number of emitted errors.
        """
        return self.log_count[ERROR]

    def log(self, level: int, loc: Loc, msg: str, /) -> None:
        """
        Logs a message at the given level attaching the given location.
        """
        if logger.isEnabledFor(level):
            msg = f'{loc}\t{msg}'
            logger._log(level, msg, (), extra={'loc': loc})
            self.log_count[level] += 1

    def log_debug(self, msg: str, loc: Loc, /) -> None:
        """
        Logs a message at debug level attaching the given location.
        """
        self.log(DEBUG, loc, msg)

    def log_info(self, msg: str, loc: Loc, /) -> None:
        """
        Logs a message at info level attaching the given location.
        """
        self.log(INFO, loc, msg)

    def log_warning(self, msg: str, loc: Loc, /) -> None:
        """
        Logs a message at warning level attaching the given location.
        """
        self.log(WARNING, loc, msg)

    def log_error(self, msg: str, loc: Loc, /) -> None:
        """
        Logs a message at error level attaching the given location.
        """
        self.log(ERROR, loc, msg)

    def log_critical(self, msg: str, loc: Loc, /) -> None:
        """
        Logs a message at critical level attaching the given location.
        """
        self.log(CRITICAL, loc, msg)

    # endregion

    # region Private methods
    def inc_scope_level(self, /) -> None:
        """
        Increases scope level.
        """
        self.scope_level += 1

    def dec_scope_level(self, /) -> dict[str, Identifiable] | None:
        """
        Decreases scope level.
        If the current scope is the local one,
        returns a copy of the local namespace and clears it.
        Otherwise, returns ``None``.
        """
        if self.scope_level == LOCAL_NAMESPACE_SL:
            result = self.local_namespace
            self.local_namespace = {}
        else:
            result = None

        self.scope_level -= 1
        return result

    def declare_include(self, literal_string: str, loc: Loc, /) -> Include:
        """
        Locates and parses an appropriate file based on the given strings
        and returns an instance of :class:`Include`.
        """
        file = literal_string.replace('\\\\', '/').strip('"').lower()
        if not file.endswith('.galaxy'):
            file = f'{file}.galaxy'

        for known_file in self.known_files:
            if known_file.endswith(file):
                filepath = realpath(known_file, strict=True)
                break
        else:
            message = f'Cannot locate file {literal_string}'
            self.log_critical(message, loc)
            raise GalaxyParsingError(message)

        if filepath in self.pending_files:
            message = f'Circular include reference for file {literal_string}'
            self.log_critical(message, loc)
            raise GalaxyParsingError(message)

        ast = self.include_file(filepath)
        return Include(literal_string, file=filepath, ast=ast)

    def add_identifiable(self, node: Identifiable, /) -> bool:
        """
        Adds the given identifiable to the namespace of its scope level.
        If there is an identifiable with the same name,
        either updates the namespace or emits an error
        according to the sophisticated logic.

        Returns ``True`` on successful namespace update and ``False`` otherwise.
        """
        identifier = node.identifier
        if identifier in BUILTIN_TYPES:
            self.log_error(f'Builtin type {identifier} cannot be used as identifier', node.loc)

        scope_level = node.scope_level
        present = self.get_identifiable(identifier)
        if scope_level == GLOBAL_NAMESPACE_SL:
            namespace = self.global_namespace
        else:
            namespace = self.local_namespace

        if present is None:
            namespace[identifier] = node
            return True

        if isinstance(present, Variable):
            # Variables can be present at any scope.
            # Re-declaring a variable in the same scope is prohibited,
            # but a global variable can be shadowed by a local one.
            if scope_level == present.scope_level:
                self.log_error(
                    f'Redeclaration of variable {identifier!r} declared at {present.loc}',
                    node.loc,
                    )
                return False
            else:
                namespace[identifier] = node
                self.log_warning(
                    f'Shadows variable {identifier!r} declared at {present.loc}',
                    node.loc,
                    )
                return True

        if isinstance(present, Function) and isinstance(node, Function):
            signatures_equal = present.compare_signatures(node)
            match (present.is_native, present.has_no_body, node.is_native, signatures_equal):
                case (True, _, True, True):
                    # Natives can be redefined with other natives with the same signature.
                    # Do not update namespace in such case.
                    return True

                case (True, _, True, False):
                    self.log_error(
                        f'Redeclaration of native function {identifier!r} '
                        f'with another native with incompatible signature',
                        node.loc,
                        )
                    return False

                case (True, _, False, _):
                    self.log_error(
                        f'Redeclaration of native function {identifier!r} '
                        f'with a non-native function',
                        node.loc,
                        )
                    return False

                case (False, _, True, _):
                    self.log_error(
                        f'Redeclaration of function {identifier!r} '
                        f'declared at {present.loc} with a native function',
                        node.loc,
                        )
                    return False

                case (False, True, False, True):
                    # Present function is a header,
                    # it can be safely re-declared with a function with the same signature.
                    namespace[identifier] = node
                    return True

                case (False, True, False, False):
                    self.log_error(
                        f'Redeclaration of function {identifier!r} '
                        f'declared at {present.loc} '
                        f'with a function having the incompatible signature',
                        node.loc,
                        )
                    return False

        self.log_error(
            f'Redeclaration of {present.class_name} {identifier!r} '
            f'declared at {present.loc}',
            node.loc,
            )
        return False

    def get_identifiable(self, name: str, /) -> Identifiable | None:
        """
        Returns the declaration of the given identifier or ``None`` if it was not declared.
        """
        node = self.local_namespace.get(name)
        if node is None:
            node = self.global_namespace.get(name)
            if node is None:
                node = self.external_namespace.get(name)

        return node

    def get_type(self, name: str, loc: Loc, /) -> Type:
        """
        Returns :class:`Type` associated with the given name.
        If there is no such type or this name is associated with non-type,
        emits an error and returns an instance of :class:`UnknownType`.
        """
        type_ = BUILTIN_TYPES.get(name)
        if type_ is not None:
            return type_

        idf = self.get_identifiable(name)
        if idf is None:
            msg = f'Unknown type {name}'
        elif (idf_type := idf.as_type) is None:
            msg = f'Identifier {name!r} cannot be used as a type'
        else:
            return idf_type

        self.log_error(msg, loc)
        unknown = self.unknown_types.get(name)
        if unknown is None:
            unknown = self.unknown_types[name] = UnknownType(name)

        return unknown

    def get_type_from_prod(
            self,
            p: YaccProduction,
            index: int,
            /,
            declarable: bool = False,
            assignable: bool = False,
            returnable: bool = False,
            ) -> Type:
        """
        Gets a symbol from the given :class:`YaccProduction` at the given index.
        If the symbol has type ``NAME``, then calls :func:`get_type` with its value.
        Then for every flag set to ``True`` emits an error
        if the resulting type has such flag set to ``False``.
        Returns the type.

        If the symbol has type ``function_reference``, returns its value.

        Raises :class:`ValueError` in any other case.
        """
        symbol: LexToken | YaccSymbol = p.slice[index]
        symbol_type = symbol.type
        value = symbol.value
        if symbol_type == 'NAME':
            loc = self.symbol_loc(symbol)
            type_ = self.get_type(value, loc)
            if declarable and not type_.is_declarable:
                self.log_error(f'Type {value} cannot be used in declarations', loc)

            if assignable and not type_.is_assignable:
                self.log_error(f'Type {value} cannot be used in assignments and parameters', loc)

            if returnable and not type_.is_returnable:
                self.log_error(f'Type {value} cannot be used as a return type', loc)

            return type_

        if symbol_type == 'function_reference':
            # Function references always satisfy all flags.
            return value

        raise ValueError(
            f'unexpected symbol of type {symbol.type!r} with value {value!r} '
            f'at production index {index} at location {self.symbol_loc(symbol)}'
            )

    def make_loc(self, lineno: int, lexpos: int, /) -> Loc:
        """
        Convert the given coordinates into a location.
        """
        line_start = self._lexer.lexdata.rfind('\n', 0, lexpos)
        return Loc(self.file, lineno, lexpos - line_start)

    def symbol_loc(self, symbol: LexToken | YaccSymbol, /) -> Loc:
        """
        Get location of the given symbol.
        """
        return self.make_loc(symbol.lineno, symbol.lexpos)

    def prod_loc(self, p: YaccProduction, index: int = 1, /) -> Loc:
        """
        Get location of the symbol at the given index of the given production.

        Index defaults to 1.
        """
        return self.symbol_loc(p.slice[index])

    def prod_value_loc(self, p: YaccProduction, index: int, /) -> tuple[Any, Loc]:
        """
        Get value and location of the symbol at the given index of the given production.
        """
        symbol: LexToken | YaccSymbol = p.slice[index]
        return symbol.value, self.symbol_loc(symbol)

    def t_error(self, t: LexToken, /) -> None:
        self.log_critical(f'Invalid token {t.value!r}', self.symbol_loc(t))
        self._lexer.skip(len(t.value))

    def p_error(self, t: LexToken | None, /) -> None:
        if t is None:
            message = 'EOF is reached'
            self.log_critical(
                message,
                self.make_loc(self._lexer.lineno, self._lexer.lexlen),
                )

        else:
            loc = self.symbol_loc(t)
            message = f'Unexpected {t.value!r} (token {t.type!r})'
            self.log_critical(message, loc)
            if logger.isEnabledFor(DEBUG):
                last_states = self._parser.statestack[-3:]
                last_symbols = ', '.join(
                    repr(s.type if isinstance(s, YaccSymbol) else s)
                    for s in self._parser.symstack[-3:]
                    )
                n = len(last_states)
                noun = 'state is' if n == 1 else f'{n} states are'
                self.log_debug(
                    f'Last {noun} {last_states} with symbols [{last_symbols}] as results',
                    loc,
                    )

        raise GalaxyParsingError(message)

    # endregion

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
        'native':   'NATIVE',
        'typedef':  'TYPEDEF',
        'funcref':  'FUNCREF',
        'static':   'STATIC',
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
        'PLUS':          OPERATOR_PLUS.regex,
        'MINUS':         OPERATOR_MINUS.regex,
        'MUL':           OPERATOR_MUL.regex,
        'DIV':           OPERATOR_DIV.regex,
        'MOD':           OPERATOR_MOD.regex,
        'B_NOT':         OPERATOR_B_NOT.regex,
        'B_AND':         OPERATOR_B_AND.regex,
        'B_OR':          OPERATOR_B_OR.regex,
        'B_XOR':         OPERATOR_B_XOR.regex,
        'LSHIFT':        OPERATOR_LSHIFT.regex,
        'RSHIFT':        OPERATOR_RSHIFT.regex,
        'L_NOT':         OPERATOR_L_NOT.regex,
        'L_AND':         OPERATOR_L_AND.regex,
        'L_OR':          OPERATOR_L_OR.regex,
        'EQ':            OPERATOR_EQ.regex,
        'NE':            OPERATOR_NE.regex,
        'GT':            OPERATOR_GT.regex,
        'GE':            OPERATOR_GE.regex,
        'LT':            OPERATOR_LT.regex,
        'LE':            OPERATOR_LE.regex,
        'ASSIGN_SIMPLE': OPERATOR_ASSIGN.regex,
        'ASSIGN_OP':     r'(?:[-+*/%&|^]|<<|>>)=',
        # Remember that Lex sorts regexes according to their length, from greatest to least.
        # Either every regex must match a unique sequence
        # or more broad ones must be shorter.
        # Also, do not define tokens for negative numbers
        # as they can cause issue in parsing.
        # For example, consider cases below:
        # (expr)-number
        # var <= (expr)-number
        'ZERO':          r'0+',
        # 'INT_B':         r'0[bB][01]+',  # Not supported
        'INT_O':         r'0[0-7]+',
        'INT_D':         r'[1-9]\d*',
        'INT_H':         r'0[xX][0-9a-fA-F]+',
        'FIXED':         r'\d+\.\d*|\d*\.\d+',
        'STRING':        r'"(?:[^\\\n]|\\.)*?"',
        }

    __locals = locals()
    for __k, __v in simple_tokens.items():
        __locals[f't_{__k}'] = __v

    del __locals, __k, __v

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
        self.inc_scope_level()
        return t

    def t_NAME(self, t: LexToken, /) -> LexToken:
        r'[a-zA-Z_][a-zA-Z_0-9]*'
        t.type = self.keywords.get(t.value, 'NAME')
        return t

    def t_NEWLINE(self, t: LexToken, /) -> None:
        r'\n+'
        self._lexer.lineno += len(t.value)

    # endregion

    # region Parsing rules
    start = 'global_statements'

    def p_empty(self, p: YaccProduction, /) -> None:
        """
        empty :
        """
        p[0] = Empty

    # Cannot make statements empty,
    # because otherwise p_function_scope_both will cause issues.
    def p_init_list_empty(self, p: YaccProduction, /) -> None:
        """
        global_statements : empty
        variables : empty
        parameters : LP RP
        arguments : LP RP
        """
        p[0] = []

    def p_init_list_with_element(self, p: YaccProduction, /) -> None:
        """
        statements : statement
        indexes : index
        parameter_list : parameter
        argument_list : expression
        struct_members : struct_member
        """
        p[0] = [p[1]]

    def p_list_append(self, p: YaccProduction, /) -> None:
        """
        global_statements : global_statements global_statement
        variables : variables variable
        statements : statements statement
        indexes : indexes index
        struct_members : struct_members struct_member
        """
        li: list = p[1]
        li.append(p[2])
        p[0] = li

    def p_arguments_append(self, p: YaccProduction, /) -> None:
        """
        parameter_list : parameter_list COMMA parameter
        argument_list : argument_list COMMA expression
        """
        li: list = p[1]
        li.append(p[3])
        p[0] = li

    def p_arguments_final(self, p: YaccProduction, /) -> None:
        """
        parameters : LP parameter_list RP
        arguments : LP argument_list RP
        """
        p[0] = p[2]

    def p_union_reduce(self, p: YaccProduction, /) -> None:
        """
        global_statement : include
                         | static_global
                         | variable
                         | function
                         | native
                         | struct
                         | type_definition
        expression : literal
                   | assignable
                   | function_call
        evaluation : empty
                   | assignment
                   | function_call
        statement : scope
                  | if
                  | if_else
                  | while
                  | do_while
                  | for
        """
        p[0] = p[1]

    def p_global_empty(self, p: YaccProduction, /) -> None:
        """
        global_statement : empty SEMI
        """
        p[0] = GlobalEmpty

    def p_include(self, p: YaccProduction, /) -> None:
        """
        include : INCLUDE STRING
        """
        p[0] = self.declare_include(p[2], self.prod_loc(p))

    def p_static_global(self, p: YaccProduction, /) -> None:
        """
        static_global : STATIC function
        static_global : STATIC variable
        """
        # Natives cannot be static.
        # If any function declaration is marked as static,
        # all its declarations are considered as static.
        func_or_var: Function | Variable = p[2]
        func_or_var.is_static = True
        func_or_var.loc = self.prod_loc(p)
        self.static_identifiers.add(func_or_var.identifier)
        p[0] = func_or_var

    def p_index(self, p: YaccProduction, /) -> None:
        """
        index : LB expression RB
        """
        # todo expression type must be int or byte
        p[0] = Index(p[2])

    def p_function_reference(self, p: YaccProduction, /) -> None:
        """
        function_reference : FUNCREF LT NAME GT
        """
        identifier, loc = self.prod_value_loc(p, 3)
        idf = self.get_identifiable(identifier)
        if idf is None:
            self.log_error(f'Unknown identifier {identifier!r}', loc)
            p[0] = FunctionReferenceType(identifier)
        elif isinstance(idf, Function):
            p[0] = idf.type
        else:
            self.log_error(f'Identifier {identifier!r} is not callable', loc)
            p[0] = FunctionReferenceType(identifier)

    def _declare_variable(self, p: YaccProduction, /, **kwargs: Unpack[_VariableKwargs]) -> None:
        """
        Creates an instance of :class:`Variable`,
        registering it in the corresponding namespace
        and assigning it as the rule result.
        """
        p[0] = v = Variable(
            **kwargs,
            scope_level=self.scope_level,
            loc=self.prod_loc(p),
            )
        self.add_identifiable(v)

        if v.value is not None:
            var_type = v.type.as_expression_type
            val_type = v.value.type
            if not OPERATOR_ASSIGN.supports_binary(var_type, val_type):
                self.log_error(
                    f'Variable {v.identifier} is declared with type {var_type.literal_name} '
                    f'but its value has incompatible type {val_type.literal_name}',
                    v.loc,
                    )

            if v.is_const and not v.value.is_const:
                self.log_error(
                    f'Variable {v.identifier!r} is declared as const '
                    f'but its value is not const',
                    v.loc,
                    )

    def p_variable_scalar(self, p: YaccProduction, /) -> None:
        """
        variable : NAME NAME SEMI
        variable : function_reference NAME SEMI
        """
        self._declare_variable(
            p,
            type=self.get_type_from_prod(p, 1, declarable=True),
            identifier=p[2],
            )

    def p_variable_array(self, p: YaccProduction, /) -> None:
        """
        variable : NAME indexes NAME SEMI
        variable : function_reference indexes NAME SEMI
        """
        type_ = self.get_type_from_prod(p, 1, declarable=True)
        # todo all expressions in indexes must be const
        indexes: Indexes = p[2]
        self._declare_variable(p, type=ArrayType(type_, indexes), identifier=p[3])

    def p_variable_assign(self, p: YaccProduction, /) -> None:
        """
        variable : NAME NAME ASSIGN_SIMPLE expression SEMI
        variable : function_reference NAME ASSIGN_SIMPLE expression SEMI
        """
        self._declare_variable(
            p,
            type=self.get_type_from_prod(p, 1, declarable=True, assignable=True),
            identifier=p[2],
            value=p[4],
            )

    # No funcref rule here because they cannot be const.
    def p_variable_const(self, p: YaccProduction, /) -> None:
        """
        variable : CONST NAME NAME ASSIGN_SIMPLE expression SEMI
        """
        type_ = self.get_type_from_prod(p, 2, declarable=True, assignable=True)
        if isinstance(type_, AliasedType):
            self.log_error(
                f'Custom type {type_.identifier} cannot be used '
                f'in declarations of constant variables',
                self.prod_loc(p, 2),
                )

        self._declare_variable(p, type=type_, identifier=p[3], value=p[5], is_const=True)

    def p_assignment(self, p: YaccProduction, /) -> None:
        """
        assignment : assignable ASSIGN_SIMPLE expression
                   | assignable ASSIGN_OP expression
        """
        assignee: Assignable = p[1]
        op = OPERATORS[p[2]]
        value: Expression = p[3]
        # No need to check assignable for array
        # as it was already done in p_assignable.
        loc = self.prod_loc(p, 2)
        if assignee.is_const:
            assert isinstance(assignee, Identifier)
            self.log_error(
                f'Identifier {assignee.identifier!r} is declared as const and cannot be assigned',
                loc,
                )

        if not assignee.type.is_assignable:
            self.log_error(
                f'Assignee of type {assignee.type.literal_name} does not support assignments',
                loc,
                )

        if not op.supports_binary(assignee.type, value.type):
            self.log_error(
                f'Assignee has type {assignee.type.literal_name} '
                f'but the assigned value has incompatible type {value.type.literal_name}',
                loc,
                )

        # Operators /= and *= do not properly work for fixed.
        # https://sc2mapster.fandom.com/wiki/Language_Overview#Types
        if assignee.type == TypeFixed and (op is OPERATOR_ASSIGN_MUL and op is OPERATOR_ASSIGN_DIV):
            self.log_warning(
                f'Assignment operator {op.literal!r} '
                f'does not properly work for {TypeFixed.literal_name}',
                loc,
                )

        elif assignee.type == TypeByte and value.type == TypeInt:
            self.log_warning(
                f'Assigning the value of type {TypeInt.literal_name} '
                f'to the identifier of type {TypeByte.literal_name}',
                loc,
                )

        p[0] = Assignment(assignee, op, value)

    def _verify_dimensions(
            self,
            /,
            specified: int,
            required: int,
            identifier_name: str,
            identifier: str,
            loc: Loc,
            ) -> None:
        """
        If the given dimensions do not match, emits as error.
        """
        if specified != required:
            noun = 'dimension' if required == 1 else 'dimensions'
            self.log_error(
                f'{identifier_name} {identifier!r} must specify '
                f'{required} {noun}, got {specified}',
                loc,
                )

    def p_assignable(self, p: YaccProduction, /) -> None:
        """
        assignable : NAME
        assignable : NAME indexes
        """
        identifier, loc = self.prod_value_loc(p, 1)
        indexes: Indexes = p[2] if len(p) == 3 else ()
        previous_symbol: LexToken | YaccSymbol

        if identifier in BUILTIN_TYPES:
            type_ = TypeAny
            is_const = False
            idf = None
            self.log_error(
                f'Builtin type {identifier} cannot be '
                f'an assignee or an expression',
                loc,
                )

        elif (previous_symbol := p.stack[-1]).type == 'DOT':
            parent: Assignable = p[-2]
            # as_expression_type should be redundant, but it doesn't hurt.
            parent_type = parent.type.as_expression_type
            if isinstance(parent_type, StructInstanceType):
                idf = parent_type.get_struct_member(identifier)
                if idf is None:
                    type_ = TypeAny
                    is_const = False
                    self.log_error(
                        f'Identifier {identifier!r} is not a member of struct '
                        f'{parent_type.literal_name}',
                        loc,
                        )

                else:
                    type_ = idf.type.as_expression_type
                    is_const = idf.is_const
                    self._verify_dimensions(
                        specified=len(indexes),
                        required=idf.type.dimensions,
                        identifier_name='Struct member',
                        identifier=identifier,
                        loc=loc,
                        )

            else:
                type_ = TypeAny
                is_const = False
                idf = None
                if parent_type is not TypeAny:
                    self.log_error(
                        f'Only struct instances can access members, '
                        f'got identifier of type {parent_type.literal_name}',
                        self.symbol_loc(previous_symbol),
                        )

        else:
            idf = self.get_identifiable(identifier)
            # todo If idf is a Function and this is the global scope,
            #  the function must have implementation.
            #  In the local scope add it set of functions that is called.
            #  Once parsing is done, every function from that set must have implementation.
            #  If idf is a Variable and this is the global scope,
            #  this Variable must have value set.
            if idf is None:
                type_ = TypeAny
                is_const = False
                self.log_error(f'Unknown identifier {identifier!r}', loc)

            else:
                type_ = idf.type.as_expression_type
                is_const = idf.is_const
                self._verify_dimensions(
                    specified=len(indexes),
                    required=idf.type.dimensions,
                    identifier_name='Identifier',
                    identifier=identifier,
                    loc=loc,
                    )

        p[0] = Identifier(identifier, indexes, type=type_, is_const=is_const, identifiable=idf)

    def p_assignable_member(self, p: YaccProduction, /) -> None:
        """
        assignable : assignable DOT assignable
        """
        p[0] = MemberAccess(p[1], p[3])

    def p_literal_null(self, p: YaccProduction, /) -> None:
        """
        literal : NULL
        """
        p[0] = LiteralNull

    def p_literal_true(self, p: YaccProduction, /) -> None:
        """
        literal : TRUE
        """
        p[0] = LiteralTrue

    def p_literal_false(self, p: YaccProduction, /) -> None:
        """
        literal : FALSE
        """
        p[0] = LiteralFalse

    def _literal_int(self, p: YaccProduction, base: int, /) -> None:
        """
        Makes :class:`Literal` of integer type
        using the second item inside the given production in the given base
        and assigns to the first item of the production.

        Emits an error if overflow is detected.
        """
        value, loc = self.prod_value_loc(p, 1)
        p[0] = li = Literal.integer(value, base)
        if li.python_value not in BOUNDS_INT:
            self.log_error(f'Literal {value!r} is out of int range', loc)

    # def p_literal_int_b(self, p: YaccProduction, /) -> None:
    #     """
    #     literal : INT_B
    #     """
    #     self._literal_int(p, 2)

    def p_literal_int_o(self, p: YaccProduction, /) -> None:
        """
        literal : INT_O
        """
        self._literal_int(p, 8)

    def p_literal_int_d(self, p: YaccProduction, /) -> None:
        """
        literal : ZERO
                | INT_D
        """
        self._literal_int(p, 10)

    def p_literal_int_h(self, p: YaccProduction, /) -> None:
        """
        literal : INT_H
        """
        self._literal_int(p, 16)

    def p_literal_fixed(self, p: YaccProduction, /) -> None:
        """
        literal : FIXED
        """
        value, loc = self.prod_value_loc(p, 1)
        p[0] = li = Literal.fixed(value)
        if not (FIXED_MIN <= li.python_value <= FIXED_MAX):
            self.log_error(f'Literal {value!r} is out of fixed range', loc)

    def p_literal_string(self, p: YaccProduction, /) -> None:
        """
        literal : STRING
        """
        p[0] = Literal.string(p[1])

    def p_expression_unary(self, p: YaccProduction, /) -> None:
        """
        expression : L_NOT expression
                   | B_NOT expression
        """
        op = OPERATORS[p[1]]
        expression: Expression = p[2]
        if not op.supports_unary(expression.type):
            self.log_error(
                f'Unary operator {op.literal!r} is not supported '
                f'for type {expression.type.literal_name}',
                self.prod_loc(p),
                )

        p[0] = UnaryExpression(op, expression, type=op.apply_unary(expression.type))

    def p_expression_unary_pm(self, p: YaccProduction, /) -> None:
        """
        expression : PLUS expression %prec UNARY
                   | MINUS expression %prec UNARY
        """
        op = OPERATORS[p[1]]
        ex: Expression = p[2]
        if isinstance(ex, Literal) and ex.merge_unary(op.literal):
            p[0] = ex
        else:
            if not op.supports_unary(ex.type):
                self.log_error(
                    f'Unary operator {op.literal!r} does not support type {ex.type.literal_name}',
                    self.prod_loc(p),
                    )

            p[0] = UnaryExpression(op, ex, type=op.apply_unary(ex.type))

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
        ex_left: Expression = p[1]
        op = OPERATORS[p[2]]
        ex_right: Expression = p[3]
        if not op.supports_binary(ex_left.type, ex_right.type):
            self.log_error(
                f'Binary operator {op.literal!r} is not supported between '
                f'{ex_left.type.literal_name} and {ex_right.type.literal_name}',
                self.prod_loc(p, 2),
                )

        p[0] = BinaryExpression(
            ex_left,
            op,
            ex_right,
            type=op.apply_binary(ex_left.type, ex_right.type),
            )

    def p_expression_paren(self, p: YaccProduction, /) -> None:
        """
        expression : LP expression RP
        """
        p[0] = PExpression(p[2])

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

    def p_return_statement_void(self, p: YaccProduction, /) -> None:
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
        self.dec_scope_level()
        p[0] = Scope(p[2], scope_level=self.scope_level)

    def p_scope_empty(self, p: YaccProduction, /) -> None:
        """
        scope : LC RC
        """
        self.dec_scope_level()
        p[0] = Scope([], scope_level=self.scope_level)

    # Also covers the case with an empty scope.
    def p_function_scope_vars(self, p: YaccProduction, /) -> None:
        """
        func_scope : LC variables RC
        """
        ns = self.dec_scope_level()
        p[0] = ScopeWithNamespace(p[2], ns)

    def p_function_scope_both(self, p: YaccProduction, /) -> None:
        """
        func_scope : LC variables statements RC
        """
        ns = self.dec_scope_level()
        li: list[Variable] = p[2]
        li.extend(p[3])
        p[0] = ScopeWithNamespace(li, ns)

    def p_struct_scope(self, p: YaccProduction, /) -> None:
        """
        struct_scope : LC struct_members RC
        """
        ns = self.dec_scope_level()
        p[0] = ScopeWithNamespace(p[2], ns)

    def p_if(self, p: YaccProduction, /) -> None:
        """
        if : IF LP expression RP scope
        """
        # todo expression must have bool type
        p[0] = If(p[3], p[5], scope_level=self.scope_level)

    def p_if_else(self, p: YaccProduction, /) -> None:
        """
        if_else : IF LP expression RP scope ELSE scope
        """
        # todo expression must have bool type
        p[0] = IfElse(p[3], p[5], deque(), p[7], scope_level=self.scope_level)

    def p_if_else_if(self, p: YaccProduction, /) -> None:
        """
        if_else : IF LP expression RP scope ELSE if
        """
        # todo expression must have bool type
        else_ifs = deque()
        else_ifs.append(p[7])
        p[0] = IfElse(p[3], p[5], else_ifs, None, scope_level=self.scope_level)

    def p_if_else_if_else(self, p: YaccProduction, /) -> None:
        """
        if_else : IF LP expression RP scope ELSE if_else
        """
        # todo expression must have bool type
        st: IfElse = p[7]
        st.else_if_statements.appendleft(
            If(st.condition, st.then_statement, scope_level=self.scope_level),
            )
        st.condition = p[3]
        st.then_statement = p[5]
        # Scope level of st is unchanged.
        p[0] = st

    def p_while(self, p: YaccProduction, /) -> None:
        """
        while : WHILE LP expression RP scope
        """
        # todo expression must have bool type
        p[0] = While(p[3], p[5], scope_level=self.scope_level)

    def p_do_while(self, p: YaccProduction, /) -> None:
        """
        do_while : DO scope WHILE LP expression RP SEMI
        """
        # todo expression must have bool type
        p[0] = While(
            statement=p[2],
            condition=p[5],
            at_least_once=True,
            scope_level=self.scope_level,
            )

    def p_for(self, p: YaccProduction, /) -> None:
        """
        for : FOR LP evaluation SEMI expression SEMI evaluation RP scope
        for : FOR LP evaluation SEMI empty SEMI evaluation RP scope
        """
        # todo expression must be empty or have bool type
        p[0] = For(
            init_clause=p[3],
            condition=p[5],
            iter_clause=p[7],
            statement=p[9],
            scope_level=self.scope_level,
            )

    def p_parameter(self, p: YaccProduction, /) -> None:
        """
        parameter : NAME NAME
        parameter : function_reference NAME
        """
        type_ = self.get_type_from_prod(p, 1, assignable=True)
        p[0] = param = Parameter(type_, p[2], loc=self.prod_loc(p))
        self.add_identifiable(param)

    def _declare_function(self, p: YaccProduction, /, **kwargs: Unpack[_FunctionKwargs]) -> None:
        """
        Creates an instance of :class:`Function`,
        registering it in the corresponding namespace
        and assigning it as the rule result.
        """
        p[0] = f = Function(**kwargs, loc=self.prod_loc(p))
        self.add_identifiable(f)

        if f.has_no_body:
            # Clear the local namespace because
            # parameters of this header/native were added to it.
            self.local_namespace.clear()

        # todo If there is body, then verify:
        #  Every branch has a return statement.
        #  Every return statement has compatible type
        #  (check via assigning type of expression to return type of the function).
        #  Break/continue are only inside loops.
        #  Potentially check the presence of return/break in infinite loops
        #  (infinite loops include for with empty condition).

    # No native returns function reference.
    def p_native(self, p: YaccProduction, /) -> None:
        """
        native : NATIVE NAME NAME parameters SEMI
        """
        self._declare_function(
            p,
            return_type=self.get_type_from_prod(p, 2, returnable=True),
            identifier=p[3],
            parameters=p[4],
            is_native=True,
            )

    def p_function_header(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME parameters SEMI
        function : function_reference NAME parameters SEMI
        """
        self._declare_function(
            p,
            return_type=self.get_type_from_prod(p, 1, returnable=True),
            identifier=p[2],
            parameters=p[3],
            )

    def p_function(self, p: YaccProduction, /) -> None:
        """
        function : NAME NAME parameters func_scope
        function : function_reference NAME parameters func_scope
        """
        self._declare_function(
            p,
            return_type=self.get_type_from_prod(p, 1, returnable=True),
            identifier=p[2],
            parameters=p[3],
            scope=p[4],
            )

    def p_function_call(self, p: YaccProduction, /) -> None:
        """
        function_call : NAME arguments
        """
        identifier, loc = self.prod_value_loc(p, 1)
        arguments: list[Expression] = p[2]

        idf = self.get_identifiable(identifier)
        # todo If idf is a Function and this is the global scope,
        #  the function must have implementation.
        #  In the local scope add it set of functions that is called.
        #  Once parsing is done, every function from that set must have implementation.
        #  If idf is a Variable and this is the global scope,
        #  this Variable must have value set.
        if idf is None:
            result_type = TypeAny
            self.log_error(f'Unknown identifier {identifier!r}', loc)

        # Use as_expression_type to unwrap any AliasedType.
        elif isinstance(funcref := idf.type.as_expression_type, FunctionReferenceType):
            result_type = funcref.return_type.as_expression_type

            required_args_n = len(funcref.parameter_types)
            specified_args_n = len(arguments)
            if required_args_n != specified_args_n:
                noun_req = 'argument' if required_args_n == 1 else 'arguments'
                verb_spec = 'is' if specified_args_n == 1 else 'are'
                self.log_error(
                    f'Function {funcref.function_name!r} '
                    f'requires {required_args_n} {noun_req} '
                    f'but {specified_args_n} {verb_spec} given',
                    loc,
                    )

            param_type: ExpressionType
            arg: Expression
            for i, (param_type, arg) in enumerate(zip(funcref.parameter_types, arguments), 1):
                if not OPERATOR_ASSIGN.supports_binary(param_type, arg.type):
                    self.log_error(
                        f'Parameter at position {i} has type {param_type.literal_name} '
                        f'but argument of incompatible type {arg.type.literal_name} is given',
                        loc,
                        )

        else:
            result_type = TypeAny
            self.log_error(f'Identifier {identifier!r} is not callable', loc)

        p[0] = FunctionCall(identifier, arguments, type=result_type)

    def p_struct_member_scalar(self, p: YaccProduction, /) -> None:
        """
        struct_member : NAME NAME SEMI
        struct_member : function_reference NAME SEMI
        """
        type_ = self.get_type_from_prod(p, 1, declarable=True)
        p[0] = m = StructMember(type=type_, identifier=p[2], loc=self.prod_loc(p))
        self.add_identifiable(m)

    def p_struct_member_array(self, p: YaccProduction, /) -> None:
        """
        struct_member : NAME indexes NAME SEMI
        struct_member : function_reference indexes NAME SEMI
        """
        type_ = self.get_type_from_prod(p, 1, declarable=True)
        # todo all expressions in indexes must be const
        indexes: Indexes = p[2]
        p[0] = m = StructMember(
            type=ArrayType(type_, indexes),
            identifier=p[3],
            loc=self.prod_loc(p),
            )
        self.add_identifiable(m)

    def p_struct(self, p: YaccProduction, /) -> None:
        """
        struct : STRUCT NAME struct_scope SEMI
        """
        p[0] = s = Struct(p[2], p[3], loc=self.prod_loc(p))
        self.add_identifiable(s)

    def p_type_definition_scalar(self, p: YaccProduction, /) -> None:
        """
        type_definition : TYPEDEF NAME NAME SEMI
        """
        type_ = self.get_type_from_prod(p, 2)
        p[0] = td = TypeDefinition(type_, p[3], loc=self.prod_loc(p))
        self.add_identifiable(td)

    def p_type_definition_array(self, p: YaccProduction, /) -> None:
        """
        type_definition : TYPEDEF NAME indexes NAME SEMI
        """
        type_ = self.get_type_from_prod(p, 2)
        p[0] = td = TypeDefinition(ArrayType(type_, p[3]), p[4], loc=self.prod_loc(p))
        self.add_identifiable(td)

    # endregion
