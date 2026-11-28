"""Análise semântica da DSL de circuitos — Andrey.

Recebe a AST do parser (ast_nodes.Circuito) e devolve um circuito validado,
já com as repetições expandidas, pronto para a simulação.

Uso:

    from parser import parse
    from semantica import analisar

    sintatico = parse(fonte)
    if sintatico.ok:
        resultado = analisar(sintatico.ast)
        if resultado.ok:
            resultado.circuito   # CircuitoValidado
        else:
            resultado.errors     # lista de Diagnostico com linha e coluna

Regras adotadas (combinadas com o grupo):
- `para i de A ate B` inclui o limite B (A, A+1, ..., B). A > B é erro.
- A ordem dos comandos é livre: primeiro registra declarações, depois valida
  conexões e saídas.
- Sinais são identificados por texto canônico: 'x', 'sinais[0]', 'g.s'.
"""
from dataclasses import dataclass, field
from itertools import product
from typing import Dict, List, Optional, Tuple

from ast_nodes import (Circuito, Conexao, DeclEntrada, DeclInteiro, DeclSaida,
                       DeclTexto, DefPorta, Imprimir, InstPorta, Nome, Numero,
                       Repeticao, Sinal)

# Limite de voltas de um único `para`, para evitar circuitos gigantes.
MAX_ITERACOES = 256


# ---- diagnósticos -----------------------------------------------------------
@dataclass(frozen=True)
class Diagnostico:
    """Mesmos campos do SyntaxDiag do parser."""
    kind: str       # sempre 'semântico' aqui
    message: str
    lineno: int
    column: int

    def __str__(self):
        return (f'Erro {self.kind} na linha {self.lineno}, '
                f'coluna {self.column}: {self.message}')


# ---- circuito validado (saída da semântica) ---------------------------------
@dataclass
class TipoPorta:
    nome: str
    entradas: List[str]                          # nomes dos pinos, em ordem
    saidas: List[str]
    tabela: Dict[Tuple[int, ...], Tuple[int, ...]]
    linha: int
    coluna: int


@dataclass
class Instancia:
    nome: str
    tipo: TipoPorta
    # pino de entrada -> sinal que o alimenta ('x', 'sinais[0]', 'g.s')
    ligacoes: Dict[str, str]
    linha: int
    coluna: int


@dataclass
class CircuitoValidado:
    nome: str
    tipos: Dict[str, TipoPorta]
    # entradas externas na ordem de declaração -> valor inicial (ou None)
    entradas: Dict[str, Optional[int]]
    # instâncias em ordem topológica (cada uma depois das que a alimentam)
    instancias: Dict[str, Instancia]
    # saída pública -> sinal de origem
    saidas: Dict[str, str]
    inteiros: Dict[str, int] = field(default_factory=dict)
    textos: Dict[str, str] = field(default_factory=dict)
    # mensagens dos comandos imprimir, já resolvidas, na ordem do código
    impressoes: List[str] = field(default_factory=list)


@dataclass
class ResultadoSemantico:
    circuito: Optional[CircuitoValidado]
    errors: List[Diagnostico]

    @property
    def ok(self):
        return not self.errors and self.circuito is not None


# ---- analisador -------------------------------------------------------------
class _Analisador:
    def __init__(self, ast: Circuito):
        self.ast = ast
        self.erros: List[Diagnostico] = []
        self.tipos: Dict[str, TipoPorta] = {}
        self.inteiros: Dict[str, int] = {}
        self.textos: Dict[str, str] = {}
        self.entradas: Dict[str, Optional[int]] = {}
        self.instancias: Dict[str, Instancia] = {}
        self.saidas: Dict[str, str] = {}
        self.impressoes: List[str] = []
        # nome base -> True se declarado com índice (sinais[0]), False se não
        self.bases_entrada: Dict[str, bool] = {}
        # todos os nomes do circuito (entradas, instâncias, saídas, variáveis)
        self.nomes: Dict[str, str] = {}
        # pinos que receberam conexão, mesmo com origem inválida ('g.a')
        self.pinos_conectados = set()
        # comandos simples já expandidos, com as variáveis do `para` ativas
        self.expandidos: List[Tuple[object, Dict[str, int]]] = []

    # -- utilidades --
    def erro(self, no, mensagem):
        self.erros.append(Diagnostico('semântico', mensagem, no.linha, no.coluna))

    def registrar_nome(self, nome, categoria, no):
        """Registra um nome global; devolve False se já existia."""
        if nome in self.nomes:
            self.erro(no, f"'{nome}' já foi declarado como {self.nomes[nome]}")
            return False
        self.nomes[nome] = categoria
        return True

    def avaliar(self, expr, escopo) -> Optional[int]:
        """Valor inteiro de uma expressão (número, variável do para ou inteiro)."""
        if isinstance(expr, Numero):
            return expr.valor
        if isinstance(expr, Nome):
            if expr.nome in escopo:
                return escopo[expr.nome]
            if expr.nome in self.inteiros:
                return self.inteiros[expr.nome]
            self.erro(expr, f"'{expr.nome}' não é um inteiro declarado")
            return None
        self.erro(expr, 'expressão inválida')
        return None

    def chave(self, sinal: Sinal, escopo) -> Optional[str]:
        """Texto canônico do sinal: 'x', 'x[2]', 'g.s' ou 'g[1].s'."""
        texto = sinal.nome
        if sinal.indice is not None:
            idx = self.avaliar(sinal.indice, escopo)
            if idx is None:
                return None
            texto += f'[{idx}]'
        if sinal.pino is not None:
            texto += f'.{sinal.pino}'
        return texto

    # -- etapa 1: variáveis globais (inteiro e texto) --
    def declarar_variaveis(self):
        for cmd in self.ast.comandos:
            if isinstance(cmd, DeclInteiro):
                valor = self.avaliar(cmd.valor, {})
                if self.registrar_nome(cmd.nome, 'inteiro', cmd) and valor is not None:
                    self.inteiros[cmd.nome] = valor
            elif isinstance(cmd, DeclTexto):
                if self.registrar_nome(cmd.nome, 'texto', cmd):
                    self.textos[cmd.nome] = cmd.valor

    # -- etapa 2: expansão das repetições --
    def expandir(self, comandos, escopo, dentro_de_para=False):
        for cmd in comandos:
            if isinstance(cmd, Repeticao):
                self.expandir_para(cmd, escopo)
            elif isinstance(cmd, (DeclInteiro, DeclTexto, DefPorta)):
                if dentro_de_para:
                    tipo = {DeclInteiro: 'inteiro', DeclTexto: 'texto',
                            DefPorta: 'definição de porta'}[type(cmd)]
                    self.erro(cmd, f'{tipo} não é permitido dentro de para')
                # fora do para, já foram tratados em outra etapa
            else:
                self.expandidos.append((cmd, dict(escopo)))

    def expandir_para(self, cmd: Repeticao, escopo):
        if cmd.var in escopo:
            self.erro(cmd, f"variável '{cmd.var}' já está em uso por outro para")
            return
        if cmd.var in self.nomes:
            self.erro(cmd, f"variável '{cmd.var}' já foi declarada como "
                           f'{self.nomes[cmd.var]}')
            return
        inicio = self.avaliar(cmd.inicio, escopo)
        fim = self.avaliar(cmd.fim, escopo)
        if inicio is None or fim is None:
            return
        if inicio > fim:
            self.erro(cmd, f'início ({inicio}) maior que o fim ({fim}) no para')
            return
        if fim - inicio + 1 > MAX_ITERACOES:
            self.erro(cmd, f'para com {fim - inicio + 1} voltas; '
                           f'o máximo é {MAX_ITERACOES}')
            return
        for valor in range(inicio, fim + 1):  # `ate` inclui o limite
            self.expandir(cmd.corpo, {**escopo, cmd.var: valor}, True)

    # -- etapa 3: tipos de porta --
    def declarar_tipos(self):
        for cmd in self.ast.comandos:
            if isinstance(cmd, DefPorta):
                self.declarar_tipo(cmd)

    def declarar_tipo(self, d: DefPorta):
        if d.nome in self.tipos:
            self.erro(d, f"tipo de porta '{d.nome}' já foi definido")
            return
        entradas, saidas, vistos = [], [], set()
        for pino in d.pinos:
            if pino.nome in vistos:
                self.erro(pino, f"pino '{pino.nome}' repetido na porta '{d.nome}'")
                continue
            vistos.add(pino.nome)
            (entradas if pino.direcao == 'entrada' else saidas).append(pino.nome)
        if not entradas:
            self.erro(d, f"porta '{d.nome}' não tem pino de entrada")
        if not saidas:
            self.erro(d, f"porta '{d.nome}' não tem pino de saída")
        if d.tabela is None:
            self.erro(d, f"porta '{d.nome}' não tem tabela")
            return
        tabela = self.validar_tabela(d, len(entradas), len(saidas))
        if tabela is not None and entradas and saidas:
            self.tipos[d.nome] = TipoPorta(d.nome, entradas, saidas, tabela,
                                           d.linha, d.coluna)

    def validar_tabela(self, d: DefPorta, n_ent, n_sai):
        tabela, ok = {}, True
        for lin in d.tabela.linhas:
            if len(lin.entradas) != n_ent or len(lin.saidas) != n_sai:
                self.erro(lin, f'linha da tabela de \'{d.nome}\' tem '
                               f'{len(lin.entradas)} -> {len(lin.saidas)} valores; '
                               f'esperado {n_ent} -> {n_sai}')
                ok = False
                continue
            if any(v not in (0, 1) for v in lin.entradas + lin.saidas):
                self.erro(lin, f"tabela de '{d.nome}' aceita só 0 e 1")
                ok = False
                continue
            chave = tuple(lin.entradas)
            if chave in tabela:
                self.erro(lin, f'combinação {chave} repetida na tabela '
                               f"de '{d.nome}'")
                ok = False
                continue
            tabela[chave] = tuple(lin.saidas)
        if ok and n_ent:
            faltando = [c for c in product((0, 1), repeat=n_ent) if c not in tabela]
            if faltando:
                lista = ', '.join(''.join(map(str, c)) for c in faltando)
                self.erro(d.tabela, f"tabela de '{d.nome}' incompleta: tem "
                                    f'{len(tabela)} de {2 ** n_ent} linhas '
                                    f'(faltam {lista})')
                ok = False
        return tabela if ok else None

    # -- etapa 4: entradas, instâncias e saídas --
    def declarar_sinais(self):
        for cmd, escopo in self.expandidos:
            if isinstance(cmd, DeclEntrada):
                self.declarar_entrada(cmd, escopo)
            elif isinstance(cmd, InstPorta):
                if cmd.tipo not in self.tipos:
                    self.erro(cmd, f"tipo de porta '{cmd.tipo}' não definido")
                    # registra o nome mesmo assim, para não gerar erros em cascata
                    self.registrar_nome(cmd.nome, 'porta', cmd)
                elif self.registrar_nome(cmd.nome, 'porta', cmd):
                    self.instancias[cmd.nome] = Instancia(
                        cmd.nome, self.tipos[cmd.tipo], {}, cmd.linha, cmd.coluna)
            elif isinstance(cmd, DeclSaida):
                self.registrar_nome(cmd.nome, 'saída', cmd)

    def declarar_entrada(self, cmd: DeclEntrada, escopo):
        s = cmd.sinal
        if s.pino is not None:
            self.erro(cmd, 'entrada externa não pode ter pino (use só o nome)')
            return
        chave = self.chave(s, escopo)
        if chave is None:
            return
        indexada = s.indice is not None
        base_anterior = self.bases_entrada.get(s.nome)
        if base_anterior is None:
            if s.nome in self.nomes:
                self.erro(cmd, f"'{s.nome}' já foi declarado como {self.nomes[s.nome]}")
                return
            self.bases_entrada[s.nome] = indexada
            self.nomes[s.nome] = 'entrada'
        elif base_anterior != indexada:
            self.erro(cmd, f"'{s.nome}' é usado com e sem índice")
            return
        if chave in self.entradas:
            self.erro(cmd, f"entrada '{chave}' já foi declarada")
            return
        valor = None
        if cmd.valor is not None:
            valor = self.avaliar(cmd.valor, escopo)
            if valor is not None and valor not in (0, 1):
                self.erro(cmd.valor, f"entrada '{chave}' aceita só 0 ou 1")
                valor = None
        self.entradas[chave] = valor

    # -- etapa 5: conexões, saídas e impressões --
    def resolver_origem(self, sinal: Sinal, escopo) -> Optional[str]:
        """Valida um sinal usado como fonte: entrada externa ou saída de porta."""
        chave = self.chave(sinal, escopo)
        if chave is None:
            return None
        if sinal.pino is None:
            if chave in self.entradas:
                return chave
            if self.nomes.get(sinal.nome) == 'porta':
                self.erro(sinal, f"'{chave}' é uma porta; indique o pino, "
                                 f'ex.: {chave}.s')
            elif self.nomes.get(sinal.nome) == 'saída':
                self.erro(sinal, f"'{chave}' é uma saída e não pode ser origem; "
                                 f'use o sinal que a alimenta')
            else:
                self.erro(sinal, f"sinal '{chave}' não declarado")
            return None
        nome_inst = chave.rsplit('.', 1)[0]
        inst = self.instancias.get(nome_inst)
        if inst is None:
            if self.nomes.get(nome_inst) != 'porta':  # evita erro em cascata
                self.erro(sinal, f"porta '{nome_inst}' não declarada")
            return None
        if sinal.pino in inst.tipo.entradas:
            self.erro(sinal, f"'{chave}' é pino de entrada e não pode ser origem")
            return None
        if sinal.pino not in inst.tipo.saidas:
            self.erro(sinal, f"porta '{nome_inst}' ({inst.tipo.nome}) não tem "
                             f"pino '{sinal.pino}'")
            return None
        return chave

    def conectar(self, cmd: Conexao, escopo):
        origem = self.resolver_origem(cmd.origem, escopo)
        destino = cmd.destino
        chave = self.chave(destino, escopo)
        if chave is None:
            return
        if destino.pino is None:
            if chave in self.entradas:
                self.erro(destino, f"entrada externa '{chave}' não pode receber "
                                   f'conexão')
            else:
                self.erro(destino, f"destino '{chave}' deve ser um pino de porta, "
                                   f'ex.: g.a')
            return
        nome_inst = chave.rsplit('.', 1)[0]
        inst = self.instancias.get(nome_inst)
        if inst is None:
            if self.nomes.get(nome_inst) != 'porta':
                self.erro(destino, f"porta '{nome_inst}' não declarada")
            return
        if destino.pino in inst.tipo.saidas:
            self.erro(destino, f"'{chave}' é pino de saída e não pode ser destino")
            return
        if destino.pino not in inst.tipo.entradas:
            self.erro(destino, f"porta '{nome_inst}' ({inst.tipo.nome}) não tem "
                               f"pino '{destino.pino}'")
            return
        if chave in self.pinos_conectados:
            self.erro(destino, f"pino '{chave}' já recebeu outra conexão")
            return
        self.pinos_conectados.add(chave)
        if origem is not None:
            inst.ligacoes[destino.pino] = origem

    def resolver_conexoes(self):
        for cmd, escopo in self.expandidos:
            if isinstance(cmd, Conexao):
                self.conectar(cmd, escopo)
            elif isinstance(cmd, DeclSaida):
                origem = self.resolver_origem(cmd.origem, escopo)
                if origem is not None and cmd.nome not in self.saidas:
                    self.saidas[cmd.nome] = origem
            elif isinstance(cmd, Imprimir):
                self.imprimir(cmd, escopo)

    def imprimir(self, cmd: Imprimir, escopo):
        if cmd.eh_literal:
            self.impressoes.append(cmd.valor)
        elif cmd.valor in self.textos:
            self.impressoes.append(self.textos[cmd.valor])
        elif cmd.valor in escopo:
            self.impressoes.append(str(escopo[cmd.valor]))
        elif cmd.valor in self.inteiros:
            self.impressoes.append(str(self.inteiros[cmd.valor]))
        else:
            self.erro(cmd, f"'{cmd.valor}' não é texto nem inteiro declarado")

    # -- etapa 6: pinos sem ligação e ciclos --
    def verificar_pinos_livres(self):
        for inst in self.instancias.values():
            for pino in inst.tipo.entradas:
                if f'{inst.nome}.{pino}' not in self.pinos_conectados:
                    self.erro(inst, f"pino de entrada '{inst.nome}.{pino}' "
                                    f'sem ligação')

    def ordenar(self) -> Dict[str, Instancia]:
        """Ordem topológica das instâncias (Kahn). Erro se houver ciclo."""
        def dono(sinal):
            return sinal.rsplit('.', 1)[0] if '.' in sinal else None

        pendentes = {n: {dono(s) for s in i.ligacoes.values()} - {None}
                     for n, i in self.instancias.items()}
        ordem = {}
        while True:
            prontas = [n for n, dep in pendentes.items() if dep <= ordem.keys()]
            if not prontas:
                break
            for n in prontas:  # mantém a ordem de declaração entre as prontas
                ordem[n] = self.instancias[n]
                del pendentes[n]
        if pendentes:
            nomes = ', '.join(pendentes)
            primeira = self.instancias[next(iter(pendentes))]
            self.erro(primeira, f'ciclo no circuito envolvendo: {nomes}')
        return ordem

    # -- execução --
    def executar(self) -> ResultadoSemantico:
        self.declarar_variaveis()
        self.declarar_tipos()
        self.expandir(self.ast.comandos, {})
        self.declarar_sinais()
        self.resolver_conexoes()
        self.verificar_pinos_livres()
        ordem = self.ordenar()
        if not self.erros and not self.saidas:
            # sem saída não há o que simular nem tabela verdade para mostrar
            self.erro(self.ast, f"circuito '{self.ast.nome}' não tem nenhuma saída")
        if self.erros:
            return ResultadoSemantico(None, self.erros)
        circuito = CircuitoValidado(self.ast.nome, self.tipos, self.entradas,
                                    ordem, self.saidas, self.inteiros,
                                    self.textos, self.impressoes)
        return ResultadoSemantico(circuito, [])


def analisar(ast: Circuito) -> ResultadoSemantico:
    """Valida a AST e devolve o circuito expandido ou a lista de erros."""
    return _Analisador(ast).executar()
