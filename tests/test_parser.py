from pathlib import Path
import unittest

from ast_nodes import (Circuito, Conexao, DeclEntrada, DeclInteiro, DeclSaida,
                       DeclTexto, DefPorta, Imprimir, InstPorta, Nome, Numero,
                       Repeticao)
from parser import parse

EXEMPLOS = Path(__file__).resolve().parent.parent / 'exemplos'


def carregar(nome):
    return parse((EXEMPLOS / nome).read_text(encoding='utf-8-sig'))


class ExemplosValidos(unittest.TestCase):
    def test_and(self):
        r = carregar('01_and.circ')
        self.assertTrue(r.ok, r.errors)
        self.assertIsInstance(r.ast, Circuito)
        self.assertEqual(r.ast.nome, 'exemplo_and')
        tipos = [type(c) for c in r.ast.comandos]
        self.assertEqual(tipos, [DefPorta, DeclEntrada, DeclEntrada, InstPorta,
                                 Conexao, Conexao, DeclSaida, Imprimir])
        porta = r.ast.comandos[0]
        self.assertEqual([(p.nome, p.direcao) for p in porta.pinos],
                         [('a', 'entrada'), ('b', 'entrada'), ('s', 'saida')])
        self.assertEqual([(l.entradas, l.saidas) for l in porta.tabela.linhas],
                         [([0, 0], [0]), ([0, 1], [0]), ([1, 0], [0]), ([1, 1], [1])])
        conexao = r.ast.comandos[4]
        self.assertEqual((conexao.origem.nome, conexao.destino.nome,
                          conexao.destino.pino), ('x', 'g', 'a'))

    def test_not(self):
        r = carregar('02_not.circ')
        self.assertTrue(r.ok, r.errors)
        porta = r.ast.comandos[0]
        self.assertEqual([(l.entradas, l.saidas) for l in porta.tabela.linhas],
                         [([0], [1]), ([1], [0])])
        saida = r.ast.comandos[-2]
        self.assertEqual((saida.nome, saida.origem.nome, saida.origem.pino),
                         ('resultado', 'inversor', 's'))

    def test_repeticao(self):
        r = carregar('03_repeticao.circ')
        self.assertTrue(r.ok, r.errors)
        c = r.ast.comandos
        self.assertIsInstance(c[0], DeclTexto)
        self.assertIsInstance(c[1], DeclInteiro)
        rep = c[2]
        self.assertIsInstance(rep, Repeticao)
        self.assertEqual((rep.var, rep.inicio.valor, rep.fim.valor), ('i', 0, 3))
        entrada = rep.corpo[0]
        self.assertEqual(entrada.sinal.nome, 'sinais')
        self.assertEqual(entrada.sinal.indice, Nome(6, 24, 'i'))
        self.assertEqual(c[3].origem.indice, Numero(8, 35, 0))
        self.assertFalse(c[4].eh_literal)

    def test_posicoes(self):
        r = carregar('01_and.circ')
        self.assertEqual((r.ast.linha, r.ast.coluna), (2, 1))
        self.assertEqual((r.ast.comandos[0].linha, r.ast.comandos[0].coluna), (3, 5))


class ExemplosInvalidos(unittest.TestCase):
    def test_erro_lexico_barra_o_parse(self):
        r = carregar('04_erro_lexico.circ')
        self.assertFalse(r.ok)
        self.assertIsNone(r.ast)
        self.assertEqual([(e.kind, e.lineno, e.column) for e in r.errors],
                         [('léxico', 2, 17)])

    def test_falta_ponto_e_virgula(self):
        r = carregar('05_erro_delimitador.circ')
        self.assertFalse(r.ok)
        self.assertIsNone(r.ast)
        # o erro é detectado no token seguinte ao ';' esquecido
        self.assertEqual([(e.kind, e.lineno, e.column) for e in r.errors],
                         [('sintático', 4, 5)])
        self.assertIn('porta', r.errors[0].message)

    def test_comando_incompleto(self):
        r = carregar('06_erro_comando_incompleto.circ')
        self.assertFalse(r.ok)
        self.assertEqual([(e.kind, e.lineno, e.column) for e in r.errors],
                         [('sintático', 4, 19)])
        self.assertIn("';'", r.errors[0].message)


class OutrosErros(unittest.TestCase):
    def test_bloco_sem_chave_final(self):
        r = parse('circuito c {\n entrada x = 1;\n')
        self.assertFalse(r.ok)
        self.assertIn('fim de arquivo', r.errors[0].message)
        self.assertEqual(r.errors[0].lineno, 2)

    def test_recuperacao_reporta_varios_erros(self):
        r = parse('circuito c {\n entrada ;\n conectar a -> ;\n}\n')
        self.assertEqual([e.lineno for e in r.errors], [2, 3])

    def test_fora_de_ordem(self):
        r = parse('entrada x;\n')
        self.assertFalse(r.ok)
        self.assertEqual((r.errors[0].lineno, r.errors[0].column), (1, 1))

    def test_parenteses_sem_producao(self):
        self.assertFalse(parse('circuito c { entrada (x); }').ok)

    def test_entrada_vazia(self):
        self.assertFalse(parse('').ok)

    def test_parser_reutilizavel(self):
        self.assertFalse(parse('circuito c {').ok)
        self.assertTrue(parse('circuito c { }').ok)


if __name__ == '__main__':
    unittest.main()
