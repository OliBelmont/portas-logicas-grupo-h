import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from dsl import main


EXEMPLOS = Path(__file__).resolve().parents[1] / 'exemplos'


class TestCLI(unittest.TestCase):
    def executar(self, arquivo, *opcoes):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            codigo = main([str(arquivo), *opcoes])
        return codigo, stdout.getvalue(), stderr.getvalue()

    def test_tabela_and(self):
        codigo, stdout, stderr = self.executar(EXEMPLOS / '01_and.circ', '--tabela')
        self.assertEqual((codigo, stderr), (0, ''))
        self.assertEqual(
            [linha.split() for linha in stdout.splitlines()[2:]],
            [['0', '0', '|', '0'], ['0', '1', '|', '0'],
             ['1', '0', '|', '0'], ['1', '1', '|', '1']],
        )

    def test_erros_interrompem_geracao(self):
        casos = [
            ('04_erro_lexico.circ', 'léxico'),
            ('05_erro_delimitador.circ', 'sintático'),
            ('06_erro_comando_incompleto.circ', 'sintático'),
            ('07_erro_semantico.circ', 'semântico'),
        ]
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / 'circuito.v'
            for arquivo, etapa in casos:
                with self.subTest(arquivo=arquivo):
                    codigo, stdout, stderr = self.executar(
                        EXEMPLOS / arquivo, '--verilog', '-o', str(destino)
                    )
                    self.assertEqual((codigo, stdout), (1, ''))
                    self.assertIn(f'Erro {etapa} na linha', stderr)
                    self.assertFalse(destino.exists())

    def test_verilog_preserva_entradas_indexadas(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / 'circuito.v'
            resultado = self.executar(
                EXEMPLOS / '03_repeticao.circ', '--verilog', '-o', str(destino)
            )
            self.assertEqual(resultado, (0, '', ''))
            codigo = destino.read_text(encoding='utf-8')
            for indice in range(4):
                self.assertIn(f'input wire \\sinais[{indice}] ', codigo)
            self.assertIn('assign \\resultado = \\sinais[0] ;', codigo)
