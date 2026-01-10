__all__ = (
    'Node',
    'GlobalStatement',
    'GlobalStatements',
    'Include',
    'Variable',
    'VarSimple',
    'VarArray',
    'VarAssign',
    'Index',
    'Indexes',
    'Assignable',
    'Assignment',
    'Identifier',
    'IndexedIdentifier',
    'MemberAccess',
    'Expression',
    'Literal',
    'UnaryExpression',
    'BinaryExpression',
    'PExpression',
    'Empty',
    'Evaluation',
    'Statement',
    'Statements',
    'TerminatedEvaluation',
    'Scope',
    'If',
    'IfElse',
    'While',
    'For',
    'BreakContinue',
    'Return',
    'Function',
    'FunctionCall',
    'StructMember',
    'Struct',
    )

from collections import deque
from dataclasses import dataclass


class Node:
    """
    Base class for all members of an abstract syntax tree.
    """
    __slots__ = ()


type GlobalStatement = Include | Variable | Function | Struct
type GlobalStatements = list[GlobalStatement]


@dataclass(slots=True)
class Include(Node):
    """
    An include statement.
    """
    library_name: str


@dataclass(slots=True)
class Variable(Node):
    """
    A completed variable declaration.
    """
    value: VarSimple | VarArray | VarAssign


@dataclass(slots=True)
class VarSimple(Node):
    """
    A simple variable declaration.
    """
    type_name: str
    identifier: str


@dataclass(slots=True)
class VarArray(Node):
    """
    An array variable declaration.
    """
    type_name: str
    indexes: Indexes
    identifier: str


@dataclass(slots=True)
class VarAssign(Node):
    """
    A variable declaration with a value.
    """
    type_name: str
    identifier: str
    value: Expression
    is_const: bool = False


@dataclass(slots=True)
class Index(Node):
    """
    A singular index declaration.
    """
    value: Expression


type Indexes = list[Index]
type Assignable = Identifier | IndexedIdentifier | MemberAccess


@dataclass(slots=True)
class Assignment(Node):
    """
    An assignment statement.
    """
    assignee: Assignable
    operator: str
    value: Expression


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
    An assignable with member access.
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
    A literal expression.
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
    An expression within parenthesis.
    """
    expression: Expression


class EmptyType(Node):
    """
    An empty statement.
    """
    __slots__ = ()

    def __init__(self, /) -> None:
        raise TypeError(f'cannot instantiate type {EmptyType.__qualname__!r}')

    def __repr__(self, /) -> str:
        return 'Empty'


Empty = object.__new__(EmptyType)
type Evaluation = EmptyType | Assignment | Expression
type Statement = (
        TerminatedEvaluation
        | Variable
        | Scope
        | If
        | While
        | For
        | BreakContinue
        | Return
)
type Statements = list[Statement]


@dataclass(slots=True)
class TerminatedEvaluation(Node):
    """
    An evaluation with a semicolon.
    """
    value: Evaluation


@dataclass(slots=True)
class Scope(Node):
    """
    A scope declaration.
    """
    statements: Statements


@dataclass(slots=True)
class If(Node):
    """
    If statement.
    """
    condition: Expression
    then_statement: Statement


@dataclass(slots=True)
class IfElse(Node):
    """
    If statement with else-if and else clauses.
    """
    condition: Expression
    then_statement: Statement
    else_if_statements: deque[If]
    else_statement: Statement | None


@dataclass(slots=True)
class While(Node):
    """
    While and do-while statement.
    """
    condition: Expression
    statement: Statement
    at_least_once: bool = False


@dataclass(slots=True)
class For(Node):
    """
    For statement.
    """
    init_clause: Evaluation
    condition: Evaluation
    iter_clause: Evaluation
    statement: Statement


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
    A function declaration.
    """
    rt_name: str
    identifier: str
    arg_list: list[VarSimple]
    scope: Scope | None = None

    @property
    def has_body(self, /) -> bool:
        """
        Whether this declaration has a body.
        """
        return self.scope is not None

    @property
    def is_header(self, /) -> bool:
        """
        Whether this declaration is just a header.
        """
        return self.scope is None


@dataclass(slots=True)
class FunctionCall(Node):
    """
    A function call expression.
    """
    identifier: str
    arg_list: list[Expression]


type StructMember = VarSimple | VarArray


@dataclass(slots=True)
class Struct(Node):
    """
    A struct declaration.
    """
    identifier: str
    members: list[StructMember]
