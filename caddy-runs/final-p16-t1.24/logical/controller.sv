`include "defines.sv"

module controller #(
    parameter int LAT = 2    // cycles a PE takes from "operands arrive" to "accumulator updated"
) (

    // Clock and Reset
    input wire clk,
    input wire rst_n,

    // Input Instruction
    input  instruction_t inst,
    input  logic         inst_valid,
    output logic         inst_exec_begins,

    // Output Instructions to PEs/Buffer
    output pe_inst_t     pe_inst,
    output logic         pe_inst_valid,
    output buf_inst_t    buf_inst,
    output logic         buf_inst_valid,

    // The PE half of the instruction whose operands the PEs are multiplying this cycle
    output pe_inst_t     opd_inst,
    output logic         opd_valid

);

    typedef enum {IDLE, EXECUTING} fsm_t;
    fsm_t state;

    // START IMPLEMENTATION

    // cur is the instruction being executed. Each repetition steps its offsets and counts its
    // count down; the repetition with count 0 is the last.
    instruction_t cur;
    logic         last_rep;

    assign last_rep         = (state == EXECUTING) && (cur.count == '0);
    assign inst_exec_begins = inst_valid && ((state == IDLE) || last_rep);  // no gap between instructions

    always_ff @(posedge clk, negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            cur   <= '0;
        end else if (inst_exec_begins) begin
            state <= EXECUTING;
            cur   <= inst;
        end else if (last_rep) begin
            state <= IDLE;
        end else if (state == EXECUTING) begin
            cur.count                       <= cur.count - 1'b1;
            cur.buf_instruction.mema_offset <= cur.buf_instruction.mema_offset + cur.mema_inc;
            cur.buf_instruction.memb_offset <= cur.buf_instruction.memb_offset + cur.memb_inc;
        end
    end

    assign buf_inst       = cur.buf_instruction;
    assign buf_inst_valid = (state == EXECUTING);

    // The PE half travels down a row of registers, one per cycle. Stage 0 is the cycle the buffer's
    // read data arrives at the PEs (opd_inst: the PEs register their operands and decode the mode).
    // Stage LAT is the cycle the PEs act on the instruction (add the product, CLR, OUT, ...). The PEs
    // get it one cycle early, at stage LAT-1, and register their own decoded copy: that way no path
    // from these registers crosses into a PE and on through its arithmetic in the same cycle.
    localparam int PW = `PE_OPCODE_BITWIDTH + `PE_MODE_BITWIDTH + `PE_VALUE_BITWIDTH;

    logic [PW*(LAT+1)-1:0] pe_pipe;     // stage k is bits [PW*k +: PW]
    logic [LAT:0]          pe_vld_pipe;

    always_ff @(posedge clk, negedge rst_n) begin
        if (!rst_n) begin
            pe_pipe     <= '0;
            pe_vld_pipe <= '0;
        end else begin
            pe_pipe     <= {pe_pipe[PW*LAT-1:0], cur.pe_instruction};
            pe_vld_pipe <= {pe_vld_pipe[LAT-1:0], buf_inst_valid};
        end
    end

    assign opd_inst      = pe_pipe[PW*0 +: PW];
    assign opd_valid     = pe_vld_pipe[0];
    assign pe_inst       = pe_pipe[PW*(LAT-1) +: PW];
    assign pe_inst_valid = pe_vld_pipe[LAT-1];

    // END IMPLEMENTATION

endmodule
