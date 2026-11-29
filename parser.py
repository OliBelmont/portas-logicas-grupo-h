"""Parser (PLY yacc) da DSL de circuitos — Ana Paula Goetze.

Gramática documentada em GRAMATICA.md. Uso:

    from parser import parse
    resultado = parse(fonte)
    if resultado.ok: resultado.ast  # Circuito
    else: resultado.errors          # lista de SyntaxDiag (léxicos + sintáticos)
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import ply.yacc as yacc

from ast_nodes import (Circuito, Conexao, DeclEntrada, DeclInteiro, DeclSaida,
                       DeclTexto, DefPorta, Imprimir, InstPorta, LinhaTabela,
                       Nome, Numero, Pino, Repeticao, Sinal, Tabela, dump)
from lexer import build_lexer, tokens  # noqa: F401  (tokens é exigido pelo PLY)


@dataclass(frozen=True)
class SyntaxDiag:
    kind: str       # 'léxico' ou 'sintático'
    message: str
    lineno: int
    column: int

    def __str__(self):
        return (f'Erro {self.kind} na linha {self.lineno}, '
                f'coluna {self.column}: {self.message}')


@dataclass
class ParseResult:
    ast: object
    errors: list

    @property
    def ok(self):
        return not self.errors and self.ast is not None


def _pos(p, i):
    """(linha, coluna) do símbolo i, que deve ser terminal."""
    tok = p.slice[i]
    return tok.lineno, getattr(tok, 'column', 1)


# ---- programa -------------------------------------------------------------
def p_programa(p):
    'programa : CIRCUITO ID LBRACE comandos RBRACE'
    p[0] = Circuito(*_pos(p, 1), p[2], p[4])


def p_comandos(p):
    '''comandos : comandos comando
                | empty'''
    p[0] = [] if len(p) == 2 else (p[1] + ([p[2]] if p[2] is not None else []))


def p_empty(p):
    'empty :'
    p[0] = None


def p_comando(p):
    '''comando : def_porta
               | inst_porta
               | decl_entrada
               | decl_saida
               | conexao
               | decl_inteiro
               | decl_texto
               | imprimir
               | repeticao'''
    p[0] = p[1]


def p_comando_erro(p):
    'comando : error SEMI'
    p[0] = None  # recuperação: descarta até o ';'


# ---- definição de porta -----------------------------------------------------
def p_def_porta(p):
    'def_porta : PORTA ID LBRACE itens_porta RBRACE'
    d = DefPorta(*_pos(p, 1), p[2])
    for item in p[4]:
        if isinstance(item, Pino):
            d.pinos.append(item)
        elif isinstance(item, Tabela):
            d.tabela = item
    p[0] = d


def p_itens_porta(p):
    '''itens_porta : itens_porta item_porta
                   | empty'''
    p[0] = [] if len(p) == 2 else (p[1] + ([p[2]] if p[2] is not None else []))


def p_item_porta_pino(p):
    '''item_porta : ENTRADA ID SEMI
                  | SAIDA ID SEMI'''
    p[0] = Pino(*_pos(p, 1), p[2], p[1])


def p_item_porta_tabela(p):
    'item_porta : tabela'
    p[0] = p[1]


def p_item_porta_erro(p):
    'item_porta : error SEMI'
    p[0] = None


def p_tabela(p):
    'tabela : TABELA LBRACE linhas_tabela RBRACE'
    p[0] = Tabela(*_pos(p, 1), p[3])


def p_linhas_tabela(p):
    '''linhas_tabela : linhas_tabela linha_tabela
                     | empty'''
    p[0] = [] if len(p) == 2 else (p[1] + ([p[2]] if p[2] is not None else []))


def p_linha_tabela(p):
    'linha_tabela : lista_bits ARROW lista_bits SEMI'
    p[0] = LinhaTabela(p[1][0], p[1][1], p[1][2], p[3][2])


def p_linha_tabela_erro(p):
    'linha_tabela : error SEMI'
    p[0] = None


def p_lista_bits(p):
    '''lista_bits : NUMBER
                  | lista_bits COMMA NUMBER'''
    if len(p) == 2:
        # (linha, coluna, valores)
        p[0] = (p.lineno(1), getattr(p.slice[1], 'column', 1), [p[1]])
    else:
        p[0] = (p[1][0], p[1][1], p[1][2] + [p[3]])


# ---- comandos simples -------------------------------------------------------
def p_inst_porta(p):
    'inst_porta : PORTA ID TIPO ID SEMI'
    p[0] = InstPorta(*_pos(p, 1), p[2], p[4])


def p_decl_entrada(p):
    '''decl_entrada : ENTRADA sinal SEMI
                    | ENTRADA sinal EQUALS expr SEMI'''
    p[0] = DeclEntrada(*_pos(p, 1), p[2], p[4] if len(p) == 6 else None)


def p_decl_saida(p):
    'decl_saida : SAIDA ID ORIGEM sinal SEMI'
    p[0] = DeclSaida(*_pos(p, 1), p[2], p[4])


def p_conexao(p):
    'conexao : CONECTAR sinal ARROW sinal SEMI'
    p[0] = Conexao(*_pos(p, 1), p[2], p[4])


def p_decl_inteiro(p):
    'decl_inteiro : INTEIRO ID EQUALS expr SEMI'
    p[0] = DeclInteiro(*_pos(p, 1), p[2], p[4])


def p_decl_texto(p):
    'decl_texto : TEXTO ID EQUALS STRING SEMI'
    p[0] = DeclTexto(*_pos(p, 1), p[2], p[4])


def p_imprimir(p):
    '''imprimir : IMPRIMIR STRING SEMI
                | IMPRIMIR ID SEMI'''
    p[0] = Imprimir(*_pos(p, 1), p[2], p.slice[2].type == 'STRING')


def p_repeticao(p):
    'repeticao : PARA ID DE expr ATE expr LBRACE comandos RBRACE'
    p[0] = Repeticao(*_pos(p, 1), p[2], p[4], p[6], p[8])


# ---- sinais e expressões ----------------------------------------------------
def p_sinal(p):
    '''sinal : ID
             | ID DOT ID
             | ID LBRACKET expr RBRACKET
             | ID LBRACKET expr RBRACKET DOT ID'''
    pos = _pos(p, 1)
    if len(p) == 2:
        p[0] = Sinal(*pos, p[1])
    elif len(p) == 4:
        p[0] = Sinal(*pos, p[1], None, p[3])
    elif len(p) == 5:
        p[0] = Sinal(*pos, p[1], p[3])
    else:
        p[0] = Sinal(*pos, p[1], p[3], p[6])


def p_expr_numero(p):
    'expr : NUMBER'
    p[0] = Numero(*_pos(p, 1), p[1])


def p_expr_nome(p):
    'expr : ID'
    p[0] = Nome(*_pos(p, 1), p[1])


# ---- erros ------------------------------------------------------------------
_ESPERADOS = {
    'SEMI': "';'", 'LBRACE': "'{'", 'RBRACE': "'}'", 'ARROW': "'->'",
    'EQUALS': "'='", 'LBRACKET': "'['", 'RBRACKET': "']'", 'DOT': "'.'",
    'COMMA': "','", 'LPAREN': "'('", 'RPAREN': "')'",
}


def p_error(p):
    erros = parser.diag_errors
    if p is None:
        erros.append(SyntaxDiag('sintático', 'fim de arquivo inesperado '
                                '(comando ou bloco incompleto, falta ; ou })',
                                parser.last_line, parser.last_col))
        return
    nome = _ESPERADOS.get(p.type, p.type)
    valor = '' if p.type in _ESPERADOS else f' ({p.value!r})'
    erros.append(SyntaxDiag('sintático', f'token inesperado {nome}{valor}',
                            p.lineno, getattr(p, 'column', 1)))


parser = yacc.yacc(debug=False, write_tables=False,
                   errorlog=yacc.NullLogger())


def parse(fonte: str) -> ParseResult:
    """Primeira passagem: erros léxicos. Segunda: análise sintática."""
    scanner = build_lexer()
    scanner.input(fonte)
    toks = list(scanner)
    erros = [SyntaxDiag('léxico', f'{e.message} ({e.sequence!r})',
                        e.lineno, e.column) for e in scanner.errors]
    if toks:
        parser.last_line, parser.last_col = toks[-1].lineno, toks[-1].column
    else:
        parser.last_line = parser.last_col = 1
    if erros:
        return ParseResult(None, erros)  # não confunde recuperação léxica com aceitação
    parser.diag_errors = []
    scanner.input(fonte)  # input() reinicia o lexer
    ast = parser.parse(lexer=scanner, tracking=True)
    erros = parser.diag_errors
    return ParseResult(None if erros else ast, erros)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print('uso: python parser.py arquivo.circ', file=sys.stderr)
        return 2
    try:
        fonte = Path(argv[0]).read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError) as e:
        print(f'Falha ao ler arquivo: {e}', file=sys.stderr)
        return 2
    r = parse(fonte)
    if r.ok:
        print(dump(r.ast), end='')
        return 0
    for e in r.errors:
        print(e, file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
