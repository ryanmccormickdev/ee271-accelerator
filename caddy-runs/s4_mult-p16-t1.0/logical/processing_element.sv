`include "defines.sv"

module processing_element #(
    parameter int LAT = 2    // this file is written for LAT = 2: one register stage for the operands, one for the products
) (

    // Clock and Reset Inputs
    input wire clk,
    input wire rst_n,

    // Input Instruction: the one to act on this cycle
    input pe_inst_t     pe_inst,
    input logic         pe_inst_valid,

    // The same instruction LAT-1 cycles earlier, when its operands are being multiplied
    input pe_inst_t     mul_inst,

    // Input Operands
    input logic [`PE_INPUT_BITWIDTH-1:0] vector_input,
    input logic [`PE_INPUT_BITWIDTH-1:0] matrix_input,

    // Output Operand
    output logic [`PE_OUTPUT_BITWIDTH-1:0] vector_output


);

    // START IMPLEMENTATION

    // Inputs and out hold 4x8 (INT8), 2x16 (INT16) or 1x32 (INT32) bit lanes; acc lanes are twice
    // as wide. Lane k of a w-bit split is bits [w*k +: w].
    logic [`PE_ACCUMULATION_BITWIDTH-1:0] acc, acc_next;
    logic [`PE_OUTPUT_BITWIDTH-1:0]       out, out_next;

    assign vector_output = out;

    // Stage 1: the operands, registered straight from the memories.
    logic [`PE_INPUT_BITWIDTH-1:0] m_q, v_q;

    always_ff @(posedge clk) begin
        m_q <= matrix_input;
        v_q <= vector_input;
    end

    // Stage 2: four multipliers do the work of seven. Each lane's operands are sign-extended to
    // the width of the multiplier that serves it; the low bits of the product are that lane's product.
    //
    //   multiplier   INT32          INT16     INT8
    //   p0, 32x32    the one lane   lane 0    lane 0
    //   p1, 16x16                   lane 1    lane 1
    //   p2,  8x8                              lane 2
    //   p3,  8x8                              lane 3
    //
    // PASS is done here too: the matrix operand is replaced by 1 in every lane, so the "product"
    // is the sign-extended vector lane.
    logic [`PE_ACCUMULATION_BITWIDTH-1:0] prod, prod_q;
    logic                                 mul8, mul16, is_pass;
    logic [`PE_INPUT_BITWIDTH-1:0]        va, mb;
    logic signed [31:0] a0, b0;
    logic signed [15:0] a1, b1;
    logic signed [7:0]  a2, b2, a3, b3;
    logic signed [63:0] p0;
    logic signed [31:0] p1;
    logic signed [15:0] p2, p3;

    assign mul8     = (mul_inst.mode == `MODE_INT8);
    assign mul16    = (mul_inst.mode == `MODE_INT16);
    assign is_pass = (mul_inst.opcode == `PE_PASS_OPCODE) && (mul_inst.value == `PE_PASS_VALUE);

    assign va = v_q;
    assign mb = !is_pass ? m_q : mul8 ? 32'h01010101 : mul16 ? 32'h00010001 : 32'h00000001;

    assign a0 = mul8 ? 32'($signed(va[7:0]))   : mul16 ? 32'($signed(va[15:0])) : va;
    assign b0 = mul8 ? 32'($signed(mb[7:0]))   : mul16 ? 32'($signed(mb[15:0])) : mb;
    assign a1 = mul8 ? 16'($signed(va[15:8]))  : va[31:16];
    assign b1 = mul8 ? 16'($signed(mb[15:8]))  : mb[31:16];
    assign a2 = va[23:16];
    assign b2 = mb[23:16];
    assign a3 = va[31:24];
    assign b3 = mb[31:24];

    assign p0 = a0 * b0;
    assign p1 = a1 * b1;
    assign p2 = a2 * b2;
    assign p3 = a3 * b3;

    assign prod = mul8  ? {p3, p2, p1[15:0], p0[15:0]} :
                  mul16 ? {p1, p0[31:0]}               : p0;

    always_ff @(posedge clk)
        prod_q <= prod;

    // x + y, lane by lane. One 67-bit adder: the 64 bits plus one extra bit between segments.
    // An extra bit of 1 (in x) lets a carry cross into the next segment; a 0 stops it there.
    function automatic logic [63:0] add_lanes(input logic [63:0] x, input logic [63:0] y, input logic [1:0] mode);
        logic        cross_inner, cross_middle;
        logic [66:0] sum;
        cross_inner  = (mode != `MODE_INT8);                              // segment 0 -> 1 and 2 -> 3
        cross_middle = (mode != `MODE_INT8) && (mode != `MODE_INT16);     // segment 1 -> 2
        sum = {x[63:48], cross_inner, x[47:32], cross_middle, x[31:16], cross_inner, x[15:0]}
            + {y[63:48], 1'b0,        y[47:32], 1'b0,         y[31:16], 1'b0,        y[15:0]};
        add_lanes = {sum[66:51], sum[49:34], sum[32:17], sum[15:0]};
    endfunction

    // RND: every lane of x becomes lane / 2^s, rounded to nearest, ties to even. One copy of this
    // logic serves all three modes. x is four 16-bit segments; a lane is 1, 2 or 4 segments.
    function automatic logic [63:0] round_lanes(input logic [63:0] x, input logic [1:0] mode, input logic [4:0] s);
        logic        is8, is16;
        logic [3:0]  sgn;        // per segment: the sign bit of the lane it belongs to
        logic [3:0]  first;      // per segment: it is the lowest segment of its lane
        logic [63:0] v, w;       // the value being shifted
        logic [31:0] low;        // the low 32 bits of a lane, sign-extended if the lane is 16 bits
        logic [3:0]  rb, st, up; // per lane (at its lowest segment): round bit, sticky bit, round up
        logic [63:0] one;        // a 1 at the lowest bit of each lane that rounds up

        is8   = (mode == `MODE_INT8);
        is16  = (mode == `MODE_INT16);
        first = is8 ? 4'b1111 : is16 ? 4'b0101 : 4'b0001;
        for (int j = 0; j < 4; j++)
            sgn[j] = is8 ? x[16*j + 15] : is16 ? x[32*(j/2) + 31] : x[63];

        // Arithmetic shift right by s, done as shifts by 1, 2, 4, 8, 16. A bit that would come
        // from above its own lane's top is the lane's sign bit instead.
        v = x;
        for (int b = 0; b < 5; b++) begin
            for (int i = 0; i < 64; i++) begin
                if (is8  ? ((i % 16) + (1 << b) < 16) :
                    is16 ? ((i % 32) + (1 << b) < 32) : (i + (1 << b) < 64))
                    w[i] = v[(i + (1 << b)) % 64];
                else
                    w[i] = sgn[i / 16];
            end
            if (s[b]) v = w;
        end

        // What was shifted out decides the rounding. Round bit: bit s-1 of the lane, the first bit
        // shifted out. Sticky bit: any bit below it is 1. Round up if the lost part is more than
        // half (round and sticky), or exactly half and the result is odd (ties to even).
        for (int j = 0; j < 4; j++) begin
            low = {(is8 ? {16{x[16*j + 15]}} : x[16*((j + 1) % 4) +: 16]), x[16*j +: 16]};
            rb[j] = 1'b0;
            st[j] = 1'b0;
            for (int i = 0; i < 31; i++) begin
                if (s == 5'(i + 1)) rb[j] = low[i];
                if (s >  5'(i + 1)) st[j] = st[j] | low[i];
            end
            up[j] = rb[j] && (st[j] || v[16*j]);
        end

        // Add 1 to each lane that rounds up.
        one = '0;
        for (int j = 0; j < 4; j++)
            one[16*j] = first[j] && up[j];
        round_lanes = add_lanes(v, one, mode);
    endfunction

    always_comb begin
        acc_next = acc;
        out_next = out;
        if (pe_inst_valid && pe_inst.opcode == `PE_RND_OPCODE) begin
            acc_next = round_lanes(acc, pe_inst.mode, pe_inst.value);
        end else if (pe_inst_valid && pe_inst.opcode == `PE_MAC_OPCODE) begin
            case (pe_inst.value)
                `PE_MAC_VALUE:  acc_next = add_lanes(acc, prod_q, pe_inst.mode);
                `PE_OUT_VALUE: case (pe_inst.mode)     // clamp each acc lane into an output lane
                    `MODE_INT8:  for (int k = 0; k < 4; k++)
                                     out_next[8*k +: 8] = ($signed(acc[16*k +: 16]) >  16'sd127) ? 8'h7f :
                                                          ($signed(acc[16*k +: 16]) < -16'sd128) ? 8'h80 : acc[16*k +: 8];
                    `MODE_INT16: for (int k = 0; k < 2; k++)
                                     out_next[16*k +: 16] = ($signed(acc[32*k +: 32]) >  32'sd32767) ? 16'h7fff :
                                                            ($signed(acc[32*k +: 32]) < -32'sd32768) ? 16'h8000 : acc[32*k +: 16];
                    `MODE_INT32: out_next = ($signed(acc) >  64'sd2147483647) ? 32'h7fffffff :
                                            ($signed(acc) < -64'sd2147483648) ? 32'h80000000 : acc[31:0];
                    default: ;
                endcase
                `PE_PASS_VALUE: acc_next = prod_q;      // the vector lanes times 1, made in stage 2
                `PE_CLR_VALUE: begin
                    acc_next = '0;
                    out_next = '0;
                end
                default: ;                              // NOP
            endcase
        end
    end

    always_ff @(posedge clk, negedge rst_n) begin
        if (!rst_n) begin
            acc <= '0;
            out <= '0;
        end else begin
            acc <= acc_next;
            out <= out_next;
        end
    end

    // END IMPLEMENTATION

endmodule
