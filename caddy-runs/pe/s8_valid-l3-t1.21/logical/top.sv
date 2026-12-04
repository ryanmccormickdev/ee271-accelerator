`include "defines.sv"

module top(

    // Clock and Reset Inputs
    input wire clk,
    input wire rst_n,

    // Controls How Many Instructions Will be Executed
    input logic [`IMEM_ADDR_WIDTH-1:0] instruction_count
);

    // Top Level Signals
    instruction_t inst;
    wire          inst_valid;
    wire          inst_exec_begins;

    instruction_memory u_instruction_memory (
        .clk(clk),
        .rst_n(rst_n),
        .inst(inst),
        .inst_valid(inst_valid),
        .advance_pointer(inst_exec_begins),
        .instruction_count(instruction_count)
    );

    // START IMPLEMENTATION

    // Cycles a PE takes from "operands arrive" to "accumulator updated". The controller delays
    // the PE half of each instruction by this much, and the buffer delays each WRITE by this much.
    localparam int LAT = 3;

    pe_inst_t                  pe_inst;
    logic                      pe_inst_valid;
    buf_inst_t                 buf_inst;
    logic                      buf_inst_valid;
    logic [`MEM0_BITWIDTH-1:0] matrix_data;
    logic [`MEM1_BITWIDTH-1:0] vector_data;
    logic [`MEM2_BITWIDTH-1:0] output_data;
    pe_inst_t                  opd_inst;
    logic                      opd_valid;

    controller #(.LAT(LAT)) u_controller (
        .clk(clk),
        .rst_n(rst_n),
        .inst(inst),
        .inst_valid(inst_valid),
        .inst_exec_begins(inst_exec_begins),
        .pe_inst(pe_inst),
        .pe_inst_valid(pe_inst_valid),
        .buf_inst(buf_inst),
        .buf_inst_valid(buf_inst_valid),
        .opd_inst(opd_inst),
        .opd_valid(opd_valid)
    );

    buffer #(.LAT(LAT)) u_buffer (
        .clk(clk),
        .rst_n(rst_n),
        .buf_inst(buf_inst),
        .buf_inst_valid(buf_inst_valid),
        .matrix_data(matrix_data),
        .vector_data(vector_data),
        .output_data(output_data)
    );

    // PE i gets the i-th 32-bit slice (from the left) of matrix_data and drives the same slice of output_data.
    genvar i;
    generate
        for (i = 0; i < `PE_COUNT; i++) begin : g_pe
            processing_element #(.LAT(LAT)) u_pe (
                .clk(clk),
                .rst_n(rst_n),
                .pe_inst(pe_inst),
                .pe_inst_valid(pe_inst_valid),
                .opd_inst(opd_inst),
                .opd_valid(opd_valid),
                .vector_input(vector_data),
                .matrix_input(matrix_data[`PE_INPUT_BITWIDTH*(`PE_COUNT-1-i) +: `PE_INPUT_BITWIDTH]),
                .vector_output(output_data[`PE_OUTPUT_BITWIDTH*(`PE_COUNT-1-i) +: `PE_OUTPUT_BITWIDTH])
            );
        end
    endgenerate

    // END IMPLEMENTATION


endmodule
