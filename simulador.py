"""Simulação e tabela verdade da DSL de circuitos — Andrey.

Trabalha sobre o CircuitoValidado da semântica. As instâncias já vêm em
ordem topológica, então basta calcular uma por uma.

Uso:

    from simulador import tabela_verdade, formatar_tabela
    tabela = tabela_verdade(circuito)
    print(formatar_tabela(tabela))
"""
from dataclasses import dataclass
from itertools import product
from typing import Dict, List, Tuple

from semantica import CircuitoValidado

# 2^16 = 65.536 linhas. Acima disso a tabela não cabe em tela nem em relatório.
MAX_ENTRADAS = 16


@dataclass
class TabelaVerdade:
    entradas: List[str]                    # cabeçalho das entradas externas
    saidas: List[str]                      # cabeçalho das saídas públicas
    linhas: List[Tuple[Tuple[int, ...], Tuple[int, ...]]]


def simular(circuito: CircuitoValidado, valores: Dict[str, int]) -> Dict[str, int]:
    """Calcula todos os sinais para um conjunto de valores das entradas.

    `valores` precisa ter um bit (0 ou 1) para cada entrada externa.
    Devolve um dicionário com entradas, pinos de saída das portas
    ('g.s') e saídas públicas.
    """
    faltando = [e for e in circuito.entradas if e not in valores]
    if faltando:
        raise ValueError(f'faltam valores para as entradas: {", ".join(faltando)}')
    invalidos = [e for e in circuito.entradas if valores[e] not in (0, 1)]
    if invalidos:
        raise ValueError(f'valores devem ser 0 ou 1: {", ".join(invalidos)}')

    sinais = {e: valores[e] for e in circuito.entradas}
    for inst in circuito.instancias.values():  # já em ordem topológica
        chave = tuple(sinais[inst.ligacoes[p]] for p in inst.tipo.entradas)
        for pino, bit in zip(inst.tipo.saidas, inst.tipo.tabela[chave]):
            sinais[f'{inst.nome}.{pino}'] = bit
    for nome, origem in circuito.saidas.items():
        sinais[nome] = sinais[origem]
    return sinais


def simular_padrao(circuito: CircuitoValidado) -> Dict[str, int]:
    """Simula com os valores escritos no código (entrada x = 1;)."""
    sem_valor = [e for e, v in circuito.entradas.items() if v is None]
    if sem_valor:
        raise ValueError(f'entradas sem valor inicial: {", ".join(sem_valor)}')
    return simular(circuito, dict(circuito.entradas))


def tabela_verdade(circuito: CircuitoValidado) -> TabelaVerdade:
    """Percorre todas as combinações das entradas externas."""
    nomes = list(circuito.entradas)
    if len(nomes) > MAX_ENTRADAS:
        raise ValueError(f'circuito com {len(nomes)} entradas; o máximo para '
                         f'tabela verdade é {MAX_ENTRADAS}')
    saidas = list(circuito.saidas)
    linhas = []
    for bits in product((0, 1), repeat=len(nomes)):
        sinais = simular(circuito, dict(zip(nomes, bits)))
        linhas.append((bits, tuple(sinais[s] for s in saidas)))
    return TabelaVerdade(nomes, saidas, linhas)


def formatar_tabela(tabela: TabelaVerdade) -> str:
    """Texto alinhado, com | separando entradas e saídas."""
    cab = tabela.entradas + tabela.saidas
    larg = [max(len(c), 1) for c in cab]
    n = len(tabela.entradas)

    def linha(valores):
        cel = [str(v).center(w) for v, w in zip(valores, larg)]
        return (' '.join(cel[:n]) + ' | ' + ' '.join(cel[n:])).rstrip()

    sep = '-' * (sum(larg[:n]) + n - 1) + '-+-' + '-' * (sum(larg[n:]) + len(larg[n:]) - 1)
    corpo = [linha(e + s) for e, s in tabela.linhas]
    return '\n'.join([linha(cab), sep] + corpo)
