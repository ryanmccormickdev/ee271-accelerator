`include "defines.sv"

module buffer #(
    parameter int LAT = 2    // cycles a PE takes from "operands arrive" to "accumulator updated"
) (
    // Clock and Reset
    input wire clk,
    input wire rst_n,

    // Input Instruction
    input buf_inst_t    buf_inst,
    input logic         buf_inst_valid,

    // Outputs
    output logic [`MEM0_BITWIDTH-1:0] matrix_data,
    output logic [`MEM1_BITWIDTH-1:0] vector_data,
    input  logic [`MEM2_BITWIDTH-1:0] output_data
);

    // START IMPLEMENTATION

    // Reads return data one cycle later, so keep last cycle's vector offset/mode (to pick the
    // element out of the returned word) and whether last cycle was a WRITE.
    logic [`BUF_MEMB_OFFSET_BITWIDTH-1:0] memb_q;
    logic [`BUF_MODE_BITWIDTH-1:0]        mode_q;

    always_ff @(posedge clk, negedge rst_n) begin
        if (!rst_n) begin
            memb_q <= '0;
            mode_q <= '0;
        end else begin
            memb_q <= buf_inst.memb_offset;
            mode_q <= buf_inst.mode;
        end
    end

    // A WRITE waits in a row of registers until the PEs' OUT results reach output_data:
    // 1 + LAT cycles after the WRITE is on buf_inst.
    localparam int AW = `MEM2_ADDR_WIDTH;

    logic [LAT:0]          wr_pipe;
    logic [AW*(LAT+1)-1:0] wr_addr_pipe;   // stage k is bits [AW*k +: AW]
    logic                  wr_pending;
    logic [AW-1:0]         wr_addr;

    always_ff @(posedge clk, negedge rst_n) begin
        if (!rst_n) begin
            wr_pipe      <= '0;
            wr_addr_pipe <= '0;
        end else begin
            wr_pipe      <= {wr_pipe[LAT-1:0], buf_inst_valid && (buf_inst.opcode == `BUF_WRITE)};
            wr_addr_pipe <= {wr_addr_pipe[AW*LAT-1:0], buf_inst.mema_offset};
        end
    end

    assign wr_pending = wr_pipe[LAT];
    assign wr_addr    = wr_addr_pipe[AW*LAT +: AW];

    array #(
        .DW(`MEM0_BITWIDTH),
        .NW(`MEM0_DEPTH),
        .AW(`MEM0_ADDR_WIDTH)
    ) u_matrix_mem (
        .clk(clk),
        .cen('0),
        .wen('1),
        .gwen('1),
        .a(buf_inst.mema_offset),
        .d(),
        .q(matrix_data)
    );

    // The vector side. This cycle's element number and mode give the MEM1 word address. The word
    // comes back a cycle later, and last cycle's element number and mode pick the element out of
    // it and copy it into every lane. (Same job as the staff's vector_decoder, without its latches.)
    logic [`MEM1_ADDR_WIDTH-1:0] mem1_addr;
    logic [`MEM1_BITWIDTH-1:0]   mem1_word;

    always_comb begin
        case (buf_inst.mode)
            `MODE_INT8:  mem1_addr = buf_inst.memb_offset[15:2];
            `MODE_INT16: mem1_addr = buf_inst.memb_offset[14:1];
            default:     mem1_addr = buf_inst.memb_offset[13:0];
        endcase
    end

    always_comb begin
        case (mode_q)
            `MODE_INT8:
                case (memb_q[1:0])
                    2'd0: vector_data = {4{mem1_word[7:0]}};
                    2'd1: vector_data = {4{mem1_word[15:8]}};
                    2'd2: vector_data = {4{mem1_word[23:16]}};
                    2'd3: vector_data = {4{mem1_word[31:24]}};
                endcase
            `MODE_INT16: vector_data = memb_q[0] ? {2{mem1_word[31:16]}} : {2{mem1_word[15:0]}};
            default:     vector_data = mem1_word;
        endcase
    end

    array #(
        .DW(`MEM1_BITWIDTH),
        .NW(`MEM1_DEPTH),
        .AW(`MEM1_ADDR_WIDTH)
    ) u_vector_mem (
        .clk(clk),
        .cen('0),
        .wen('1),
        .gwen('1),
        .a(mem1_addr),
        .d(),
        .q(mem1_word)
    );

    // Write when the delayed WRITE comes out of its row of registers.
    logic write_control_n;
    assign write_control_n = ~wr_pending;
    array #(
        .DW(`MEM2_BITWIDTH),
        .NW(`MEM2_DEPTH),
        .AW(`MEM2_ADDR_WIDTH),
        .INITIALIZE_MEMORY(1)
    ) u_output_mem (
        .clk(clk),
        .cen('0),
        .wen('0),
        .gwen(write_control_n),
        .a(wr_addr),
        .d(output_data),
        .q()
    );


    // END IMPLEMENTATION


endmodule
