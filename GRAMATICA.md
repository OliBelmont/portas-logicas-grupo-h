# Gramática da DSL de circuitos (proposta) — Ana Paula Goetze

Proposta baseada na sintaxe provisória do `LEIA-ME.txt`. Os terminais são os
tokens de `lexer.py`; palavras entre aspas são palavras reservadas.

## EBNF

```ebnf
programa        = circuito ;
circuito        = "circuito" ID "{" { comando } "}" ;

comando         = def_porta
                | inst_porta
                | decl_entrada
                | decl_saida
                | conexao
                | decl_inteiro
                | decl_texto
                | imprimir
                | repeticao ;

(* definição de um tipo de porta, com pinos e tabela verdade *)
def_porta       = "porta" ID "{" { item_porta } "}" ;
item_porta      = "entrada" ID ";"
                | "saida" ID ";"
                | tabela ;
tabela          = "tabela" "{" { linha_tabela } "}" ;
linha_tabela    = lista_bits "->" lista_bits ";" ;
lista_bits      = NUMBER { "," NUMBER } ;

(* instância de uma porta definida *)
inst_porta      = "porta" ID "tipo" ID ";" ;

decl_entrada    = "entrada" sinal [ "=" expr ] ";" ;
decl_saida      = "saida" ID "origem" sinal ";" ;
conexao         = "conectar" sinal "->" sinal ";" ;

decl_inteiro    = "inteiro" ID "=" expr ";" ;
decl_texto      = "texto" ID "=" STRING ";" ;
imprimir        = "imprimir" ( STRING | ID ) ";" ;

repeticao       = "para" ID "de" expr "ate" expr "{" { comando } "}" ;

(* referência a sinal: x, sinais[i], g.s, g[i].s *)
sinal           = ID [ "[" expr "]" ] [ "." ID ] ;
expr            = NUMBER | ID ;
```

## Decisões desta proposta (a confirmar com o grupo)

| Tema | Proposta |
| --- | --- |
| Definição × instância | `porta NOME {` define; `porta g tipo NOME;` instancia. O parser distingue pelo token após o nome (`{` ou `tipo`). |
| `;` | Termina todo comando simples e cada linha de tabela. Blocos `{ }` não levam `;`. |
| `origem` | Só em `saida NOME origem sinal;`. |
| Tabela | Só dentro de `porta NOME { ... }`; linhas `bits -> bits;`. Número de linhas/largura é validado na semântica (Andrey). |
| Expressões | Apenas `NUMBER` ou `ID` (sem aritmética) — suficiente para `para i de 0 ate 3` e `sinais[i]`. |
| Repetição | `para` aceita qualquer comando no bloco, inclusive aninhado. Se `ate` inclui o limite e a expansão ficam para Andrey. |
| Parênteses | `LPAREN`/`RPAREN` não têm produção; usar um deles hoje gera erro sintático. |
| Posição | Todo nó da AST guarda `linha` e `coluna` do primeiro token. |

## Erros sintáticos

O parser reporta `Erro sintático na linha L, coluna C: ...` e se recupera
descartando tokens até o próximo `;` ou `}` dentro de um bloco, de modo a
reportar vários erros por arquivo.
