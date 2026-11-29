module exemplo_and(
    input wire x,
    input wire y,
    output wire resultado
);
    wire \g.s ;
    assign \g.s  = (x & y);
    assign resultado = \g.s ;
endmodule
