# Portas lógicas — Grupo H

Linguagem de domínio específico para descrever e simular circuitos lógicos combinacionais. O projeto valida arquivos `.circ`, calcula tabelas verdade e gera Verilog a partir das tabelas das portas.

## Instalação

Com Python 3.10 ou superior, execute na raiz do projeto.

```sh
python -m venv .venv
```

Ative o ambiente com `source .venv/bin/activate` no Bash ou `./.venv/Scripts/Activate.ps1` no PowerShell. Depois instale a dependência e rode os testes.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Demonstração

| Comando | Resultado esperado |
| --- | --- |
| `python dsl.py exemplos/01_and.circ --tabela` | Quatro combinações. A saída vale 1 somente para `1 1`. |
| `python dsl.py exemplos/02_not.circ --simular` | A entrada inicial 0 é invertida e a saída vale 1. |
| `python dsl.py exemplos/03_repeticao.circ --tabela` | Quatro entradas indexadas, 16 combinações e saída igual a `sinais[0]`. |
| `python dsl.py exemplos/01_and.circ --verilog -o and.v` | Gera o módulo combinacional em `and.v`. |
| `python dsl.py exemplos/04_erro_lexico.circ` | Diagnóstico léxico para o caractere inválido. |
| `python dsl.py exemplos/05_erro_delimitador.circ` | Diagnóstico sintático de delimitador. |
| `python dsl.py exemplos/06_erro_comando_incompleto.circ` | Diagnóstico sintático de comando incompleto. |
| `python dsl.py exemplos/07_erro_semantico.circ` | Diagnóstico semântico para o sinal de origem inexistente. |

Sem uma opção de modo, a CLI só valida o circuito. Com `--verilog`, omita `-o` para escrever o código na saída padrão. Se tiver Icarus Verilog, confira o arquivo com `iverilog -tnull and.v`.

A simulação com `--simular` exige valores iniciais para todas as entradas e exibe as mensagens de `imprimir`. A tabela percorre todas as combinações independentemente dos valores iniciais e tem limite de 16 entradas. O Verilog trata as entradas externas como sinais do módulo e representa a lógica combinacional com atribuições contínuas. A repetição `para` inclui o limite final.

Códigos de saída: 0 para sucesso, 1 para erro do circuito ou impossibilidade de simular e 2 para erro de uso ou de arquivo. Os diagnósticos são enviados à saída de erro.

## Organização

| Arquivo | Responsabilidade |
| --- | --- |
| `lexer.py` | Tokens e diagnósticos léxicos |
| `parser.py`, `ast_nodes.py` | Estrutura sintática e AST |
| `semantica.py` | Símbolos, expansão, verificação de tabelas e conexões |
| `simulador.py` | Simulação e tabela verdade |
| `verilog.py`, `dsl.py` | Geração de Verilog e interface de linha de comando |

A sintaxe está em [GRAMATICA.md](GRAMATICA.md). O planejamento original do grupo está em [LEIA-ME.txt](LEIA-ME.txt).
