from pathlib import Path
import unittest

from parser import parse
from semantica import MAX_ITERACOES, analisar
from simulador import (formatar_tabela, simular, simular_padrao,
                       tabela_verdade)

EXEMPLOS = Path(__file__).resolve().parent.parent / 'exemplos'

PORTAS = '''
    porta AND {
        entrada a; entrada b; saida s;
        tabela { 0, 0 -> 0; 0, 1 -> 0; 1, 0 -> 0; 1, 1 -> 1; }
    }
    porta NOT {
        entrada a; saida s;
        tabela { 0 -> 1; 1 -> 0; }
    }
'''


def analisar_fonte(corpo, com_portas=True):
    fonte = 'circuito teste {\n' + (PORTAS if com_portas else '') + corpo + '\n}'
    sintatico = parse(fonte)
    assert sintatico.ok, sintatico.errors
    return analisar(sintatico.ast)


def analisar_exemplo(nome):
    sintatico = parse((EXEMPLOS / nome).read_text(encoding='utf-8-sig'))
    assert sintatico.ok, sintatico.errors
    return analisar(sintatico.ast)


class ExemplosValidos(unittest.TestCase):
    def test_and(self):
        r = analisar_exemplo('01_and.circ')
        self.assertTrue(r.ok, r.errors)
        t = tabela_verdade(r.circuito)
        self.assertEqual(t.entradas, ['x', 'y'])
        self.assertEqual(t.saidas, ['resultado'])
        self.assertEqual([s for _, s in t.linhas], [(0,), (0,), (0,), (1,)])
        self.assertEqual(r.circuito.impressoes, ['Porta AND'])

    def test_not(self):
        r = analisar_exemplo('02_not.circ')
        self.assertTrue(r.ok, r.errors)
        t = tabela_verdade(r.circuito)
        self.assertEqual(t.linhas, [((0,), (1,)), ((1,), (0,))])

    def test_repeticao_inclui_limite(self):
        r = analisar_exemplo('03_repeticao.circ')
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(list(r.circuito.entradas),
                         ['sinais[0]', 'sinais[1]', 'sinais[2]', 'sinais[3]'])
        self.assertEqual(r.circuito.impressoes, ['Entradas do circuito'])
        self.assertEqual(len(tabela_verdade(r.circuito).linhas), 16)


class Simulacao(unittest.TestCase):
    def test_ordem_livre_e_encadeamento(self):
        # NAND montado com a conexão escrita antes das declarações
        r = analisar_fonte('''
            conectar e.s -> n.a;
            saida y origem n.s;
            porta n tipo NOT;
            porta e tipo AND;
            entrada x = 1;
            entrada z = 1;
            conectar x -> e.a;
            conectar z -> e.b;
        ''')
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(list(r.circuito.instancias), ['e', 'n'])  # topológica
        t = tabela_verdade(r.circuito)
        self.assertEqual([s for _, s in t.linhas], [(1,), (1,), (1,), (0,)])
        self.assertEqual(simular_padrao(r.circuito)['y'], 0)

    def test_para_com_limite_em_variavel(self):
        r = analisar_fonte('''
            inteiro n = 2;
            para i de 0 ate n { entrada v[i]; }
            saida y origem v[2];
        ''')
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(list(r.circuito.entradas), ['v[0]', 'v[1]', 'v[2]'])

    def test_para_conectando_portas(self):
        r = analisar_fonte('''
            para i de 0 ate 1 { entrada x[i]; }
            porta g tipo AND;
            para i de 0 ate 0 { conectar x[i] -> g.a; }
            conectar x[1] -> g.b;
            saida y origem g.s;
        ''')
        self.assertTrue(r.ok, r.errors)

    def test_simular_valida_valores(self):
        r = analisar_exemplo('01_and.circ')
        with self.assertRaises(ValueError):
            simular(r.circuito, {'x': 1})
        with self.assertRaises(ValueError):
            simular(r.circuito, {'x': 1, 'y': 2})

    def test_formatar(self):
        r = analisar_exemplo('02_not.circ')
        texto = formatar_tabela(tabela_verdade(r.circuito))
        self.assertEqual(texto.splitlines()[0], 'chave | resultado')


class ErrosSemanticos(unittest.TestCase):
    def assertErro(self, corpo, trecho, linha=None, com_portas=True):
        r = analisar_fonte(corpo, com_portas)
        self.assertFalse(r.ok)
        msgs = [str(e) for e in r.errors]
        self.assertTrue(any(trecho in m for m in msgs), msgs)
        for e in r.errors:
            self.assertEqual(e.kind, 'semântico')
            self.assertGreaterEqual(e.lineno, 1)
            self.assertGreaterEqual(e.column, 1)
        if linha is not None:
            self.assertIn(linha, [e.lineno for e in r.errors])
        return r

    # identificadores
    def test_entrada_duplicada(self):
        self.assertErro('entrada x; entrada x;', "entrada 'x' já foi declarada")

    def test_nome_duplicado_entre_categorias(self):
        self.assertErro('entrada x; porta x tipo NOT;', "'x' já foi declarado")

    def test_tipo_duplicado(self):
        self.assertErro('porta AND { entrada a; saida s; tabela { 0 -> 0; 1 -> 1; } }',
                        "tipo de porta 'AND' já foi definido")

    def test_tipo_inexistente(self):
        self.assertErro('porta g tipo XOR;', "tipo de porta 'XOR' não definido")

    def test_sinal_nao_declarado(self):
        self.assertErro('porta g tipo NOT; conectar w -> g.a;',
                        "sinal 'w' não declarado")

    def test_porta_nao_declarada(self):
        self.assertErro('entrada x; conectar x -> h.a;', "porta 'h' não declarada")

    # pinos e conexões
    def test_pino_inexistente(self):
        self.assertErro('entrada x; porta g tipo NOT; conectar x -> g.z;',
                        "não tem pino 'z'")

    def test_pino_de_saida_como_destino(self):
        self.assertErro('entrada x; porta g tipo NOT; conectar x -> g.s;',
                        'pino de saída e não pode ser destino')

    def test_pino_de_entrada_como_origem(self):
        self.assertErro('entrada x; porta g tipo NOT; porta h tipo NOT;'
                        'conectar x -> g.a; conectar g.a -> h.a;',
                        'pino de entrada e não pode ser origem')

    def test_entrada_externa_como_destino(self):
        self.assertErro('entrada x; entrada y; conectar x -> y;',
                        "entrada externa 'y' não pode receber conexão")

    def test_pino_sem_ligacao(self):
        self.assertErro('entrada x; porta g tipo AND; conectar x -> g.a;',
                        "pino de entrada 'g.b' sem ligação")

    def test_pino_com_duas_ligacoes(self):
        self.assertErro('entrada x; entrada y; porta g tipo NOT;'
                        'conectar x -> g.a; conectar y -> g.a;',
                        "pino 'g.a' já recebeu outra conexão")

    def test_origem_invalida_nao_gera_cascata(self):
        r = self.assertErro('porta g tipo NOT; conectar w -> g.a;',
                            "sinal 'w' não declarado")
        self.assertEqual(len(r.errors), 1, r.errors)

    def test_ciclo(self):
        self.assertErro('porta g tipo NOT; porta h tipo NOT;'
                        'conectar g.s -> h.a; conectar h.s -> g.a;',
                        'ciclo no circuito envolvendo: g, h')

    def test_entrada_com_valor_nao_bit(self):
        self.assertErro('entrada x = 2;', "entrada 'x' aceita só 0 ou 1")

    # tabelas
    def test_tabela_incompleta(self):
        self.assertErro('porta NOT2 { entrada a; saida s; tabela { 0 -> 1; } }',
                        'incompleta: tem 1 de 2 linhas (faltam 1)',
                        com_portas=False)

    def test_tabela_largura_errada(self):
        self.assertErro('porta P { entrada a; entrada b; saida s;'
                        'tabela { 0 -> 0; 0, 1 -> 0; 1, 0 -> 0; 1, 1 -> 1; } }',
                        'esperado 2 -> 1', com_portas=False)

    def test_tabela_valor_nao_bit(self):
        self.assertErro('porta P { entrada a; saida s; tabela { 0 -> 2; 1 -> 0; } }',
                        'aceita só 0 e 1', com_portas=False)

    def test_tabela_linha_repetida(self):
        self.assertErro('porta P { entrada a; saida s; tabela { 0 -> 1; 0 -> 0; } }',
                        'repetida', com_portas=False)

    def test_porta_sem_tabela(self):
        self.assertErro('porta P { entrada a; saida s; }', 'não tem tabela',
                        com_portas=False)

    def test_pino_repetido_na_porta(self):
        self.assertErro('porta P { entrada a; entrada a; saida s;'
                        'tabela { 0 -> 1; 1 -> 0; } }', "pino 'a' repetido",
                        com_portas=False)

    # repetição
    def test_para_invertido(self):
        self.assertErro('para i de 3 ate 0 { entrada v[i]; }',
                        'início (3) maior que o fim (0)')

    def test_para_grande_demais(self):
        self.assertErro(f'para i de 0 ate {MAX_ITERACOES} {{ entrada v[i]; }}',
                        f'o máximo é {MAX_ITERACOES}')

    def test_para_com_limite_nao_declarado(self):
        self.assertErro('para i de 0 ate n { entrada v[i]; }',
                        "'n' não é um inteiro declarado")

    def test_para_aninhado_mesma_variavel(self):
        self.assertErro('para i de 0 ate 1 { para i de 0 ate 1 { entrada v[i]; } }',
                        "variável 'i' já está em uso")

    def test_definicao_de_porta_dentro_de_para(self):
        self.assertErro('para i de 0 ate 0 { porta P { entrada a; saida s;'
                        'tabela { 0 -> 1; 1 -> 0; } } }',
                        'definição de porta não é permitido dentro de para')

    def test_indice_e_sem_indice_misturados(self):
        self.assertErro('entrada v; entrada v[0];', "'v' é usado com e sem índice")

    def test_indice_fora_do_declarado(self):
        self.assertErro('para i de 0 ate 1 { entrada v[i]; } saida y origem v[5];',
                        "sinal 'v[5]' não declarado")

    def test_circuito_sem_saida(self):
        self.assertErro('entrada x;', "circuito 'teste' não tem nenhuma saída")

    # impressão
    def test_imprimir_nao_declarado(self):
        self.assertErro('imprimir nada;', "'nada' não é texto nem inteiro")

    def test_posicao_do_erro(self):
        r = analisar_fonte('entrada x;\nentrada x;', com_portas=False)
        self.assertEqual((r.errors[0].lineno, r.errors[0].column), (3, 1))


if __name__ == '__main__':
    unittest.main()
