import contextlib
import importlib
import io
from pathlib import Path
import unittest
from lexer import build_lexer, reserved, tokens


def scan(source):
    lexer = build_lexer()
    lexer.input(source)
    return list(lexer), lexer.errors


class LexerTests(unittest.TestCase):
    def test_reserved_identifiers(self):
        result, errors = scan(' '.join(reserved) + ' entrada1 _fio AND Entrada')
        self.assertEqual([t.type for t in result[:len(reserved)]], list(reserved.values()))
        self.assertEqual([t.type for t in result[-4:]], ['ID'] * 4)
        self.assertFalse(errors)
        self.assertEqual(len(tokens), len(set(tokens)))

    def test_operators(self):
        result, errors = scan('-> = { } ( ) [ ] , . ;')
        self.assertEqual([t.type for t in result], ['ARROW', 'EQUALS', 'LBRACE', 'RBRACE',
            'LPAREN', 'RPAREN', 'LBRACKET', 'RBRACKET', 'COMMA', 'DOT', 'SEMI'])
        self.assertFalse(errors)

    def test_values(self):
        result, errors = scan(r'42 "ação\n\t\r\"\\ // # /*" 0')
        self.assertEqual([t.value for t in result], [42, 'ação\n\t\r"\\ // # /*', 0])
        self.assertFalse(errors)

    def test_comments_positions(self):
        result, errors = scan(' \tentrada x;\r\n// c\r\n/* a\nb */\t42 # fim')
        self.assertEqual([(t.value, t.lineno, t.column) for t in result],
            [('entrada', 1, 3), ('x', 1, 11), (';', 1, 12), (42, 4, 6)])
        self.assertFalse(errors)

    def test_character_recovery(self):
        result, errors = scan('entrada x = @1;\nsaida y;')
        self.assertEqual([(e.sequence, e.lineno, e.column) for e in errors], [('@', 1, 13)])
        self.assertIn(1, [t.value for t in result])
        self.assertEqual(result[-2].value, 'y')

    def test_invalid_sequence(self):
        result, errors = scan('12abc 7')
        self.assertEqual([t.value for t in result], [7])
        self.assertEqual(errors[0].sequence, '12abc')

    def test_unterminated_string(self):
        for source in ['"ab\nentrada x;', '"ab', '"ab\\']:
            with self.subTest(source=source):
                result, errors = scan(source)
                self.assertIn('texto não terminado', errors[0].message)
                self.assertEqual((errors[0].lineno, errors[0].column), (1, 1))
                if '\n' in source:
                    self.assertEqual((result[0].type, result[0].lineno), ('ENTRADA', 2))

    def test_escape_recovery(self):
        result, errors = scan(r'"a\q" 9')
        self.assertEqual([t.value for t in result], [9])
        self.assertEqual((errors[0].sequence, errors[0].column), (r'\q', 3))

    def test_comment_eof_reset(self):
        lexer = build_lexer()
        lexer.input('/* a\nb')
        self.assertEqual(list(lexer), [])
        self.assertEqual(lexer.errors[0].message, 'comentário de bloco não terminado')
        lexer.input('entrada novo')
        self.assertFalse(lexer.errors)
        self.assertEqual([(t.lineno, t.column) for t in lexer], [(1, 1), (1, 9)])

    def test_independent_instances(self):
        a, b = build_lexer(), build_lexer()
        a.input('\nx')
        b.input('y')
        self.assertEqual(a.token().lineno, 2)
        self.assertEqual(b.token().lineno, 1)

    def test_reset_before_eof(self):
        lexer = build_lexer()
        lexer.input('a b')
        lexer.token()
        lexer.input('x\ry')
        self.assertEqual([(t.value, t.lineno, t.column) for t in lexer], [('x', 1, 1), ('y', 2, 1)])

    def test_syntax_semantics_not_checked(self):
        result, errors = scan('conectar desconhecido -> inexistente.a; } entrada')
        self.assertTrue(result)
        self.assertFalse(errors)

    def test_examples(self):
        for path in sorted((Path(__file__).resolve().parents[1] / 'exemplos').glob('*.circ')):
            with self.subTest(path=path.name):
                result, errors = scan(path.read_text(encoding='utf-8'))
                self.assertTrue(result)
                self.assertEqual(len(errors), 1 if path.name.startswith('04') else 0)

    def test_ply_parser_interface(self):
        # Gramática mínima só para verificar a interface; não é o parser do projeto.
        import ply.yacc as yacc
        class Grammar:
            tokens = tokens
            def p_statement(self, p):
                'statement : ENTRADA ID EQUALS NUMBER SEMI'
                p[0] = (p[2], p[4])
            def p_error(self, token):
                raise AssertionError(f'Token inesperado: {token}')
        parser = yacc.yacc(module=Grammar(), write_tables=False, debug=False,
                           errorlog=yacc.NullLogger())
        scanner = build_lexer()
        self.assertEqual(parser.parse('entrada x = 1;', lexer=scanner, tracking=True), ('x', 1))
        self.assertEqual(parser.parse('entrada y = 0;', lexer=scanner, tracking=True), ('y', 0))
        self.assertFalse(scanner.errors)

    def test_import_no_demo(self):
        import lexer
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            importlib.reload(lexer)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), '')


if __name__ == '__main__':
    unittest.main()
