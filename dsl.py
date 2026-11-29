"""Valida, simula ou traduz um arquivo .circ para Verilog."""

import argparse
from pathlib import Path
import sys

from parser import parse
from semantica import analisar
from simulador import formatar_tabela, simular_padrao, tabela_verdade
from verilog import gerar_verilog


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('arquivo', type=Path, help='código-fonte .circ em UTF-8')
    modos = cli.add_mutually_exclusive_group()
    modos.add_argument('--tabela', action='store_true', help='exibe a tabela verdade')
    modos.add_argument('--verilog', action='store_true', help='gera Verilog')
    modos.add_argument('--simular', action='store_true', help='usa os valores iniciais')
    cli.add_argument('-o', '--saida', type=Path, help='salva o Verilog em um arquivo')
    args = cli.parse_args(argv)
    if args.saida is not None and not args.verilog:
        cli.error('--saida exige --verilog')
    try:
        if args.saida is not None and (
            args.saida.resolve() == args.arquivo.resolve()
            or (args.saida.exists() and args.arquivo.samefile(args.saida))
        ):
            cli.error('a saída precisa ser diferente do arquivo de entrada')
        fonte = args.arquivo.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError) as erro:
        print(f'Falha ao ler arquivo: {erro}', file=sys.stderr)
        return 2

    sintaxe = parse(fonte)
    if not sintaxe.ok:
        for erro in sintaxe.errors:
            print(erro, file=sys.stderr)
        return 1

    semantica = analisar(sintaxe.ast)
    if not semantica.ok:
        for erro in semantica.errors:
            print(erro, file=sys.stderr)
        return 1

    circuito = semantica.circuito
    try:
        if args.verilog:
            codigo = gerar_verilog(circuito)
            if args.saida is not None:
                args.saida.write_text(codigo, encoding='utf-8')
            else:
                print(codigo, end='')
        elif args.tabela:
            print(formatar_tabela(tabela_verdade(circuito)))
        elif args.simular:
            sinais = simular_padrao(circuito)
            for mensagem in circuito.impressoes:
                print(mensagem)
            for nome in circuito.saidas:
                print(f'{nome} = {sinais[nome]}')
        else:
            print(f'Circuito {circuito.nome}: válido.')
    except ValueError as erro:
        print(f'Erro de simulação: {erro}', file=sys.stderr)
        return 1
    except OSError as erro:
        print(f'Falha ao gravar arquivo: {erro}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
