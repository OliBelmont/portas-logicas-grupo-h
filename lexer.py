"""Lexer da DSL de circuitos — Luis Fabiano da Silva Oliveira."""
# Importa argparse para interpretar os argumentos do terminal.
import argparse
# Importa dataclass para criar o objeto de erro a partir dos campos.
from dataclasses import dataclass
# Importa Path para representar caminhos e ler arquivos.
from pathlib import Path
# Importa o gerador léxico do PLY com o nome lex.
import ply.lex as lex

# Inicia o dicionário de palavras reservadas.
reserved = {
    # Associa a palavra ao nome maiúsculo do token.
    word: word.upper()
    # Percorre a lista de palavras reservadas para montar o dicionário.
    for word in (
        # Lista palavras reservadas ou categorias de tokens deste agrupamento.
        'circuito', 'porta', 'entrada', 'saida', 'conectar', 'tipo', 'tabela',
        # Lista palavras reservadas ou categorias de tokens deste agrupamento.
        'origem', 'imprimir', 'para', 'de', 'ate', 'inteiro', 'texto',
    # Fecha o agrupamento iniciado nas linhas anteriores.
    )
# Fecha o agrupamento iniciado nas linhas anteriores.
}
# Disponibiliza os nomes dos tokens para o PLY e o parser.
tokens = tuple(reserved.values()) + (
    # Lista palavras reservadas ou categorias de tokens deste agrupamento.
    'ID', 'NUMBER', 'STRING', 'ARROW', 'EQUALS', 'LBRACE', 'RBRACE',
    # Lista palavras reservadas ou categorias de tokens deste agrupamento.
    'LPAREN', 'RPAREN', 'LBRACKET', 'RBRACKET', 'COMMA', 'DOT', 'SEMI',
# Fecha o agrupamento iniciado nas linhas anteriores.
)

# Gera o construtor do erro e impede alterar seus campos após a criação.
@dataclass(frozen=True)
# Define a estrutura LexicalError.
class LexicalError:
    # Guarda a descrição textual do problema.
    message: str
    # Guarda o caractere ou a sequência que causou o erro.
    sequence: str
    # Guarda a linha do erro, contando a partir de 1.
    lineno: int
    # Guarda a coluna do erro, contando a partir de 1.
    column: int

    # Formata o erro para exibição.
    def __str__(self):
        # Devolve o resultado da expressão ao chamador.
        return (f'Erro léxico na linha {self.lineno}, coluna {self.column}: '
                # Completa a mensagem iniciada na linha anterior.
                f'{self.message} ({self.sequence!r})')

# Define a estrutura CircuitLexer.
class CircuitLexer:
    # Disponibiliza os nomes dos tokens para o PLY e o parser.
    tokens = tokens
    # Define a regex do token ARROW.
    t_ARROW = r'->'
    # Define a regex do token EQUALS.
    t_EQUALS = r'='
    # Define a regex do token LBRACE.
    t_LBRACE = r'\{'
    # Define a regex do token RBRACE.
    t_RBRACE = r'\}'
    # Define a regex do token LPAREN.
    t_LPAREN = r'\('
    # Define a regex do token RPAREN.
    t_RPAREN = r'\)'
    # Define a regex do token LBRACKET.
    t_LBRACKET = r'\['
    # Define a regex do token RBRACKET.
    t_RBRACKET = r'\]'
    # Define a regex do token COMMA.
    t_COMMA = r','
    # Define a regex do token DOT.
    t_DOT = r'\.'
    # Define a regex do token SEMI.
    t_SEMI = r';'
    # Ignora espaços e tabulações sem produzir tokens.
    t_ignore = ' \t'

    # Inicializa uma instância independente do lexer.
    def __init__(self, **kwargs):
        # Cria a lista de erros desta instância.
        self.errors = []
        # Permite consultas de propriedades enquanto o PLY é construído.
        self.lexer = None
        # Constrói o PLY com as regras desta instância.
        self.lexer = lex.lex(module=self, **kwargs)

    # Permite acessar o método seguinte como atributo, sem parênteses.
    @property
    # Expõe a linha atual ao parser.
    def lineno(self):
        # Retorna a linha interna ou 1 enquanto o PLY está sendo construído.
        return self.lexer.lineno if self.lexer is not None else 1

    # Permite atribuir um valor à propriedade lineno.
    @lineno.setter
    # Recebe uma nova linha atual para atualizar o PLY.
    def lineno(self, value):
        # Atualiza o contador de linhas interno do PLY.
        self.lexer.lineno = value

    # Permite acessar o método seguinte como atributo, sem parênteses.
    @property
    # Expõe a posição no texto normalizado.
    def lexpos(self):
        # Retorna a posição interna ou 0 durante a construção do PLY.
        return self.lexer.lexpos if self.lexer is not None else 0

    # Calcula a coluna de uma posição da entrada.
    def column(self, position):
        # Devolve o resultado da expressão ao chamador.
        return position - self.lexer.lexdata.rfind('\n', 0, position)

    # Reinicia o estado para analisar outro arquivo.
    def input(self, source):

        # Normaliza CRLF e CR para LF antes de calcular posições.
        source = source.replace('\r\n', '\n').replace('\r', '\n')
        # Apaga os erros da entrada anterior.
        self.errors.clear()
        # Recomeça a contagem de linhas em 1.
        self.lexer.lineno = 1
        # Restaura o estado inicial do PLY.
        self.lexer.begin('INITIAL')
        # Entrega o texto ao PLY e reinicia a posição.
        self.lexer.input(source)

    # Entrega o próximo token pela interface do parser.
    def token(self):
        # Pede ao PLY o próximo token.
        token = self.lexer.token()
        # Só calcula dados adicionais quando há um token.
        if token is not None:
            # Acrescenta a coluna inicial ao token.
            token.column = self.column(token.lexpos)
            # Associa o token à interface pública do lexer.
            token.lexer = self
        # Retorna o token ou None quando a entrada acabou.
        return token

    # Permite percorrer os tokens com for ou list.
    def __iter__(self):
        # Busca tokens continuamente até que None indique o fim da entrada.
        while True:
            # Obtém o próximo token com sua coluna.
            token = self.token()
            # Detecta o fim da entrada.
            if token is None:
                # Sai do laço atual quando a leitura não pode continuar.
                break
            # Entrega um token por vez ao consumidor da iteração.
            yield token

    # Centraliza o registro dos erros e suas posições.
    def _error(self, message, sequence, position, line):
        # Armazena um erro com mensagem, sequência, linha e coluna calculada.
        self.errors.append(LexicalError(message, sequence, line, self.column(position)))

    # Descarta comentários de uma linha.
    def t_line_comment(self, t):
        # Regex PLY: reconhece // ou # até antes da quebra de linha.
        r'//[^\n]*|\#[^\n]*'
        # Descarta o comentário sem produzir token.
        pass

    # Consome comentários de bloco e conta suas quebras.
    def t_block_comment(self, t):
        # Regex PLY: reconhece a abertura /* do comentário.
        r'/\*'
        # Obtém a fonte completa normalizada para a varredura.
        source = t.lexer.lexdata
        # Procura o primeiro fechamento do comentário de bloco.
        end = source.find('*/', t.lexer.lexpos)
        # Detecta comentário sem fechamento.
        if end == -1:
            # Recupera o comentário incompleto até o fim da entrada.
            end = len(source)
            # Registra a sequência inválida com a linha e a posição informadas.
            self._error('comentário de bloco não terminado', source[t.lexpos:], t.lexpos, t.lineno)
        # Executa o caso alternativo da condição anterior.
        else:
            # Inclui os dois caracteres do fechamento do comentário.
            end += 2
        # Soma as quebras consumidas ao contador de linhas.
        t.lexer.lineno += source[t.lexpos:end].count('\n')
        # Avança depois do comentário ou até EOF.
        t.lexer.lexpos = end

    # Reconhece textos e trata aspas e escapes.
    def t_STRING(self, t):
        # Regex PLY: reconhece a aspa dupla inicial do texto.
        r'"'

        # Obtém a fonte completa normalizada para a varredura.
        source = t.lexer.lexdata
        # Começa depois da aspa de abertura.
        position = t.lexer.lexpos
        # Acumula os caracteres interpretados da string.
        value = []
        # Inicialmente não há escape inválido no texto.
        invalid = False
        # Define os escapes aceitos: quebra, tabulação, CR, aspa e barra.
        escapes = {'n': '\n', 't': '\t', 'r': '\r', '"': '"', '\\': '\\'}
        # Repete enquanto position < len(source) and source[position] != '\n'; o bloco deve
        # avançar a leitura.
        while position < len(source) and source[position] != '\n':
            # Lê o caractere atual da string.
            char = source[position]
            # Detecta a aspa que encerra a string.
            if char == '"':
                # Continua depois da aspa final.
                t.lexer.lexpos = position + 1
                # Só emite texto quando todos os escapes são válidos.
                if not invalid:
                    # Junta os caracteres interpretados, removendo as aspas externas.
                    t.value = ''.join(value)
                    # Emite o token reconhecido para o consumidor.
                    return t
                # Descarta o texto que continha escape inválido.
                return None
            # Detecta a barra que inicia um escape.
            if char == '\\':
                # Verifica a condição position + 1 >= len(source) or source[position + 1] ==
                # '\n' antes de seguir o bloco.
                if position + 1 >= len(source) or source[position + 1] == '\n':
                    # Sai do laço atual quando a leitura não pode continuar.
                    break
                # Lê o caractere depois da barra de escape.
                escaped = source[position + 1]
                # Detecta escape fora da tabela permitida.
                if escaped not in escapes:
                    # Registra a sequência inválida com a linha e a posição informadas.
                    self._error('escape inválido', source[position:position+2], position, t.lineno)
                    # Marca a string para descarte após encontrar a aspa final.
                    invalid = True
                # Executa o caso alternativo da condição anterior.
                else:
                    # Acrescenta o caractere representado pelo escape válido.
                    value.append(escapes[escaped])
                # Avança sobre a barra e o caractere escapado.
                position += 2
            # Executa o caso alternativo da condição anterior.
            else:
                # Acrescenta um caractere comum à string.
                value.append(char)
                # Avança para o próximo caractere do texto.
                position += 1
        # Registra a sequência inválida com a linha e a posição informadas.
        self._error('texto não terminado', source[t.lexpos:position], t.lexpos, t.lineno)

        # Continua deste ponto; eventual quebra será contada por t_newline.
        t.lexer.lexpos = position

    # Diagnostica números colados a nomes antes das regras normais.
    def t_invalid_number(self, t):
        # Regex PLY: reconhece dígitos colados a um nome, como 12abc.
        r'[0-9]+[A-Za-z_][A-Za-z_0-9]*'
        # Registra a sequência inválida com a linha e a posição informadas.
        self._error('número seguido de identificador sem separação', t.value, t.lexpos, t.lineno)

    # Converte um literal numérico para inteiro.
    def t_NUMBER(self, t):
        # Regex PLY: reconhece um ou mais dígitos decimais.
        r'[0-9]+'

        # Inicia o acumulador do inteiro em zero.
        value = 0
        # Percorre os dígitos do literal reconhecido como texto.
        for digit in t.value:
            # Desloca uma casa decimal e soma o dígito convertido.
            value = value * 10 + ord(digit) - ord("0")
        # Substitui o texto do token pelo inteiro calculado.
        t.value = value
        # Emite o token reconhecido para o consumidor.
        return t

    # Diferencia nomes de palavras reservadas.
    def t_ID(self, t):
        # Regex PLY: exige letra ASCII ou _ inicial; depois permite dígitos.
        r'[A-Za-z_][A-Za-z_0-9]*'

        # Consulta a palavra exata; entrada1 continua sendo ID.
        t.type = reserved.get(t.value, 'ID')
        # Emite o token reconhecido para o consumidor.
        return t

    # Atualiza a contagem de linhas.
    def t_newline(self, t):
        # Regex PLY: reconhece uma ou mais quebras de linha consecutivas.
        r'\n+'
        # Soma as quebras consumidas ao contador de linhas.
        t.lexer.lineno += len(t.value)

    # Registra e consome um caractere desconhecido.
    def t_error(self, t):
        # Registra a sequência inválida com a linha e a posição informadas.
        self._error('caractere inválido', t.value[0], t.lexpos, t.lineno)
        # Consome o caractere inválido para evitar loops de recuperação.
        t.lexer.skip(1)

# Cria o lexer pela interface pública de integração.
def build_lexer(**kwargs):
    # Retorna uma instância nova com erros e estado independentes.
    return CircuitLexer(**kwargs)

# Implementa a execução independente pelo terminal.
def main(argv=None):
    # Importa sys para imprimir diagnósticos na saída de erros.
    import sys
    # Cria o leitor de argumentos e sua descrição de ajuda.
    parser = argparse.ArgumentParser(description=__doc__)
    # Exige um caminho de arquivo e o converte para Path.
    parser.add_argument('arquivo', type=Path)
    # Interpreta os argumentos informados no terminal.
    args = parser.parse_args(argv)
    # Inicia a operação cuja falha de leitura será tratada.
    try:
        # Lê UTF-8 com BOM opcional no caminho passado pelo terminal.
        source = args.arquivo.read_text(encoding='utf-8-sig')
    # Captura falhas de acesso ao arquivo ou de codificação.
    except (OSError, UnicodeError) as error:
        # Exibe as informações formatadas na saída indicada.
        print(f'Falha ao ler arquivo: {error}', file=sys.stderr)
        # Sinaliza falha na leitura do arquivo.
        return 2
    # Cria a instância que analisará o arquivo.
    scanner = build_lexer()
    # Entrega o texto à instância e reinicia seu estado.
    scanner.input(source)
    # Exibe as informações formatadas na saída indicada.
    print('TIPO\tVALOR\tLINHA\tCOLUNA')
    # Percorre os tokens, inclusive após erros recuperáveis.
    for t in scanner:
        # Exibe as informações formatadas na saída indicada.
        print(f'{t.type}\t{t.value!r}\t{t.lineno}\t{t.column}')
    # Percorre os erros coletados durante a análise.
    for error in scanner.errors:
        # Exibe as informações formatadas na saída indicada.
        print(error, file=sys.stderr)
    # Sinaliza erro léxico com 1 e sucesso com 0.
    return 1 if scanner.errors else 0

# Executa a CLI somente na chamada direta, nunca na importação.
if __name__ == '__main__':
    # Executa a CLI e devolve o código de saída ao sistema.
    raise SystemExit(main())
