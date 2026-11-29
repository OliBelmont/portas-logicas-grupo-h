import unittest

from ast_nodes import Circuito
from parser import parse
from semantica import analisar
from verilog import gerar_verilog


def gerar(codigo_fonte):
    sintatico = parse(codigo_fonte)
    if not sintatico.ok:
        raise AssertionError(sintatico.errors)
    semantico = analisar(sintatico.ast)
    if not semantico.ok:
        raise AssertionError(semantico.errors)
    return gerar_verilog(semantico.circuito)


class TestGeradorVerilog(unittest.TestCase):
    def test_and_usa_nome_simples_sem_escape(self):
        codigo = gerar('''
            circuito exemplo {
                porta AND {
                    entrada a;
                    entrada b;
                    saida s;
                    tabela {
                        0, 0 -> 0;
                        0, 1 -> 0;
                        1, 0 -> 0;
                        1, 1 -> 1;
                    }
                }
                entrada x;
                entrada y;
                porta g tipo AND;
                conectar x -> g.a;
                conectar y -> g.b;
                saida resultado origem g.s;
            }
        ''')
        self.assertIn('module exemplo(', codigo)
        self.assertIn('input wire x', codigo)
        self.assertIn('input wire y', codigo)
        self.assertIn('output wire resultado', codigo)
        self.assertIn(r'wire \g.s ', codigo)

    def test_not_gera_complemento(self):
        codigo = gerar('''
            circuito inversor {
                porta NOT {
                    entrada a;
                    saida s;
                    tabela { 0 -> 1; 1 -> 0; }
                }
                entrada chave;
                porta g tipo NOT;
                conectar chave -> g.a;
                saida saida_publica origem g.s;
            }
        ''')
        self.assertIn("~chave", codigo)
        self.assertIn("assign saida_publica =", codigo)

    def test_saida_pode_virar_do_input(self):
        codigo = gerar('''
            circuito direto {
                entrada x;
                saida y origem x;
            }
        ''')
        self.assertIn('assign y = x;', codigo)

    def test_sinais_repetidos_ficam_escaped(self):
        codigo = gerar('''
            circuito repetido {
                inteiro n = 2;
                para i de 0 ate n {
                    entrada sinais[i];
                }
                saida y origem sinais[1];
            }
        ''')
        self.assertIn(r'input wire \sinais[0] ', codigo)
        self.assertIn(r'input wire \sinais[1] ', codigo)
        self.assertIn(r'input wire \sinais[2] ', codigo)
        self.assertIn(r'assign y = \sinais[1] ;', codigo)

    def test_gerador_nao_altera_ast_ou_resultado_semantico(self):
        fonte = 'circuito c { entrada x; saida y origem x; }'
        sintatico = parse(fonte)
        semantico = analisar(sintatico.ast)
        antes = semantico.circuito.entradas.copy()
        gerar_verilog(semantico.circuito)
        self.assertEqual(semantico.circuito.entradas, antes)
        self.assertIsInstance(sintatico.ast, Circuito)


if __name__ == '__main__':
    unittest.main()
