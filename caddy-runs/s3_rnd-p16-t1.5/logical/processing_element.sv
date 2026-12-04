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

    // Stage 2: one product per lane, packed the way acc is. For PASS, the sign-extended vector
    // lanes take the products' place.
    logic [`PE_ACCUMULATION_BITWIDTH-1:0] prod, prod_q;
    logic                                 is_pass;

    assign is_pass = (mul_inst.opcode == `PE_PASS_OPCODE) && (mul_inst.value == `PE_PASS_VALUE);

    always_comb begin
        prod = '0;
        case (mul_inst.mode)
            `MODE_INT8:  for (int k = 0; k < 4; k++)
                             prod[16*k +: 16] = is_pass ? 16'($signed(v_q[8*k +: 8]))
                                                        : $signed(v_q[8*k +: 8]) * $signed(m_q[8*k +: 8]);
            `MODE_INT16: for (int k = 0; k < 2; k++)
                             prod[32*k +: 32] = is_pass ? 32'($signed(v_q[16*k +: 16]))
                                                        : $signed(v_q[16*k +: 16]) * $signed(m_q[16*k +: 16]);
            `MODE_INT32: prod = is_pass ? 64'($signed(v_q)) : $signed(v_q) * $signed(m_q);
            default: ;
        endcase
    end

    always_ff @(posedge clk)
        prod_q <= prod;

    // RND: every lane of x becomes lane / 2^s, rounded to nearest, ties to even. One copy of this
    // logic serves all three modes. x is four 16-bit segments; a lane is 1, 2 or 4 segments.
    function automatic logic [63:0] round_lanes(input logic [63:0] x, input logic [1:0] mode, input logic [4:0] s);
        logic        is8, is16;
        logic [3:0]  sgn;        // per segment: the sign bit of the lane it belongs to
        logic [3:0]  first;      // per segment: it is the lowest segment of its lane
        logic [63:0] v, w;       // the value being shifted
        logic [31:0] low;        // the low 32 bits of a lane, sign-extended if the lane is 16 bits
        logic [3:0]  rb, st, up; // per lane (at its lowest segment): round bit, sticky bit, round up
        logic        c;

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

        // Add 1 to each lane that rounds up. The carry stops at the top of a lane.
        c = 1'b0;
        for (int j = 0; j < 4; j++)
            {c, round_lanes[16*j +: 16]} = {1'b0, v[16*j +: 16]} + 17'((first[j] ? up[j] : c));
    endfunction

    always_comb begin
        acc_next = acc;
        out_next = out;
        if (pe_inst_valid && pe_inst.opcode == `PE_RND_OPCODE) begin
            acc_next = round_lanes(acc, pe_inst.mode, pe_inst.value);
        end else if (pe_inst_valid && pe_inst.opcode == `PE_MAC_OPCODE) begin
            case (pe_inst.value)
                `PE_MAC_VALUE: case (pe_inst.mode)
                    `MODE_INT8:  for (int k = 0; k < 4; k++)
                                     acc_next[16*k +: 16] = acc[16*k +: 16] + prod_q[16*k +: 16];
                    `MODE_INT16: for (int k = 0; k < 2; k++)
                                     acc_next[32*k +: 32] = acc[32*k +: 32] + prod_q[32*k +: 32];
                    `MODE_INT32: acc_next = acc + prod_q;
                    default: ;
                endcase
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
                `PE_PASS_VALUE: acc_next = prod_q;      // the sign-extended vector lanes, made in stage 2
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
