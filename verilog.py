"""Gera um módulo Verilog combinacional a partir do circuito validado."""

import re

from semantica import CircuitoValidado


def _identificador(nome: str) -> str:
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', nome):
        return nome
    # O espaço termina o identificador escapado, inclusive antes de pontuação.
    return f'\\{nome} '


def gerar_verilog(circuito: CircuitoValidado) -> str:
    portas = [
        *(f'    input wire {_identificador(nome)}' for nome in circuito.entradas),
        *(f'    output wire {_identificador(nome)}' for nome in circuito.saidas),
    ]
    linhas = [
        f'module {_identificador(circuito.nome)}(',
        ',\n'.join(portas),
        ');',
    ]
    sinais = {nome: _identificador(nome) for nome in circuito.entradas}

    for instancia in circuito.instancias.values():
        entradas = [sinais[instancia.ligacoes[pino]] for pino in instancia.tipo.entradas]
        for indice, pino in enumerate(instancia.tipo.saidas):
            chave = f'{instancia.nome}.{pino}'
            fio = _identificador(chave)
            sinais[chave] = fio
            termos = []
            for bits, saidas in sorted(instancia.tipo.tabela.items()):
                if saidas[indice] == 1:
                    fatores = [
                        sinal if bit else f'~{sinal}'
                        for sinal, bit in zip(entradas, bits)
                    ]
                    termos.append('(' + ' & '.join(fatores) + ')')
            expressao = ' | '.join(termos) or "1'b0"
            linhas.append(f'    wire {fio};')
            linhas.append(f'    assign {fio} = {expressao};')

    for nome, origem in circuito.saidas.items():
        linhas.append(f'    assign {_identificador(nome)} = {sinais[origem]};')

    linhas.append('endmodule')
    return '\n'.join(linhas) + '\n'
