"""Nós da AST da DSL de circuitos — Ana Paula Goetze.

Todo nó guarda `linha` e `coluna` (base 1) do primeiro token, para que a
semântica (Andrey) e a geração (Lucas) possam reportar diagnósticos.
"""
from dataclasses import dataclass, field, fields
from typing import List, Optional, Union


@dataclass
class Node:
    linha: int
    coluna: int


# ---- expressões e referências -------------------------------------------
@dataclass
class Numero(Node):
    valor: int


@dataclass
class Nome(Node):
    """Uso de um identificador como expressão (ex.: o `i` de sinais[i])."""
    nome: str


Expr = Union[Numero, Nome]


@dataclass
class Sinal(Node):
    """Referência: nome, nome[indice], nome.pino ou nome[indice].pino."""
    nome: str
    indice: Optional[Expr] = None
    pino: Optional[str] = None


# ---- definição de porta ---------------------------------------------------
@dataclass
class Pino(Node):
    nome: str
    direcao: str  # 'entrada' ou 'saida'


@dataclass
class LinhaTabela(Node):
    entradas: List[int]
    saidas: List[int]


@dataclass
class Tabela(Node):
    linhas: List[LinhaTabela] = field(default_factory=list)


@dataclass
class DefPorta(Node):
    nome: str
    pinos: List[Pino] = field(default_factory=list)
    tabela: Optional[Tabela] = None


# ---- comandos -------------------------------------------------------------
@dataclass
class InstPorta(Node):
    nome: str
    tipo: str


@dataclass
class DeclEntrada(Node):
    sinal: Sinal
    valor: Optional[Expr] = None


@dataclass
class DeclSaida(Node):
    nome: str
    origem: Sinal


@dataclass
class Conexao(Node):
    origem: Sinal
    destino: Sinal


@dataclass
class DeclInteiro(Node):
    nome: str
    valor: Expr


@dataclass
class DeclTexto(Node):
    nome: str
    valor: str


@dataclass
class Imprimir(Node):
    # str literal (eh_literal=True) ou nome de variável (eh_literal=False)
    valor: str
    eh_literal: bool


@dataclass
class Repeticao(Node):
    var: str
    inicio: Expr
    fim: Expr
    corpo: List["Comando"] = field(default_factory=list)


Comando = Union[DefPorta, InstPorta, DeclEntrada, DeclSaida, Conexao,
                DeclInteiro, DeclTexto, Imprimir, Repeticao]


@dataclass
class Circuito(Node):
    nome: str
    comandos: List[Comando] = field(default_factory=list)


def dump(node, nivel=0):
    """Texto indentado da AST, útil para depurar e para os testes."""
    ind = '  ' * nivel
    if isinstance(node, list):
        return ''.join(dump(n, nivel) for n in node)
    if not isinstance(node, Node):
        return f'{ind}{node!r}\n'
    simples = ', '.join(
        f'{f.name}={getattr(node, f.name)!r}' for f in fields(node)
        if f.name not in ('linha', 'coluna')
        and not isinstance(getattr(node, f.name), (Node, list))
        and getattr(node, f.name) is not None)
    out = f'{ind}{type(node).__name__}({simples}) @{node.linha}:{node.coluna}\n'
    for f in fields(node):
        v = getattr(node, f.name)
        if isinstance(v, (Node, list)) and v:
            out += f'{ind}  .{f.name}:\n' + dump(v, nivel + 2)
    return out
