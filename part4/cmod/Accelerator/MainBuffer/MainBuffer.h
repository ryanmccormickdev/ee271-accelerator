#ifndef __MAIN_BUFFER_H__
#define __MAIN_BUFFER_H__

#pragma once

#include <systemc.h>
#include <nvhls_connections.h>
#include <vector>

#include "../Spec.h"
#include "../InstructionSpec.h"

SC_MODULE(MainBuffer)
{
public:
        
    sc_in<bool> clk;
    sc_in<bool> rst;

    Connections::In<spec::Instruction::MemoryInstruction::Packed_t> buf_inst_in;
    Connections::In<spec::VectorType> output_data_in[spec::N_PE];

    Connections::Out<spec::VectorType> matrix_data_out[spec::N_PE];
    Connections::Out<spec::VectorType> vector_data_out[spec::N_PE];

    Connections::In<spec::VectorType> matrix_mem_write;
    Connections::In<NVUINTW(spec::kMemAddrWidth)> matrix_mem_write_addr;

    Connections::In<spec::VectorType> vector_mem_write;
    Connections::In<NVUINTW(spec::kMemAddrWidth)> vector_mem_write_addr;

    Connections::Out<spec::VectorType> output_mem_read;
    Connections::In<NVUINTW(spec::kMemAddrWidth)> output_mem_read_addr;

    spec::VectorType matrix_mem[spec::kMemDepth];
    spec::VectorType vector_mem[spec::kMemDepth];
    spec::VectorType output_mem[spec::kMemDepth];

    NVUINTW(spec::kMemAddrWidth) addr = 0;
        spec::VectorType data = 0;
    


    SC_HAS_PROCESS(MainBuffer);
    MainBuffer(sc_module_name name)
        : sc_module(name),
          clk("clk"),
          rst("rst")
    {
        for (unsigned i = 0; i < spec::kMemDepth; ++i) {
            matrix_mem[i] = 0;
            vector_mem[i] = 0;
            output_mem[i] = 0;
        }

        SC_THREAD(run);
        sensitive << clk.pos();
        async_reset_signal_is(rst, false);

    }

    void run() {
        buf_inst_in.Reset();
        matrix_mem_write.Reset();
        matrix_mem_write_addr.Reset();
        vector_mem_write.Reset();
        vector_mem_write_addr.Reset();
        output_mem_read_addr.Reset();
        output_mem_read.Reset();
        
        #pragma hls_unroll yes
        for (int i=0; i < spec::N_PE; i++) {
            output_data_in[i].Reset();
            matrix_data_out[i].Reset();
            vector_data_out[i].Reset(); // Reset all vector_data_out ports
        }
        
        wait();


        while(1) {
            wait();
            
            if (matrix_mem_write_addr.PopNB(addr)) {
                if (matrix_mem_write.PopNB(data)) {
                    matrix_mem[addr] = data;
                }
            }

            if (vector_mem_write_addr.PopNB(addr)) {
                if (vector_mem_write.PopNB(data)) {
                    vector_mem[addr] = data;
                }
            }

            if (output_mem_read_addr.PopNB(addr)) {
                output_mem_read.Push(output_mem[addr]);
            }

            
            spec::Instruction::MemoryInstruction::Packed_t inst_packed;
            if (buf_inst_in.PopNB(inst_packed)) {
                spec::Instruction::MemoryInstruction buf_inst(inst_packed);

                //////////////// START IMPLEMENTATION HERE ////////////////
                const NVUINTW(spec::Instruction::MemoryInstructionConfiguration::MODE_BITWIDTH) mode = buf_inst.mode();
                const NVUINTW(spec::Instruction::MemoryInstructionConfiguration::MEMA_OFFSET_BITWIDTH) mema_offset = buf_inst.mema_offset();
                const NVUINTW(spec::Instruction::MemoryInstructionConfiguration::MEMB_OFFSET_BITWIDTH) memb_offset = buf_inst.memb_offset();

                if (buf_inst.opcode() == spec::Instruction::MI::READ) {
                    // The vector operand. memb_offset counts vector ELEMENTS: in INT32 one element is a
                    // whole word; in INT16 a word holds 2 elements and in INT8 it holds 4, so the low
                    // bits of memb_offset pick the element inside the word and the rest pick the word.
                    // The chosen element is copied into every lane of the word sent to the PEs.
                    spec::VectorType vector_data = 0;
                    if (mode == 0) {            // INT8: 4 elements per word
                        NVUINTW(spec::kMemAddrWidth) word_addr = memb_offset >> spec::int8_vector_addr_bits;
                        NVUINTW(spec::int8_vector_addr_bits) element = memb_offset;      // keeps the low 2 bits
                        const spec::VectorType word = vector_mem[word_addr];
                        NVUINTW(8) piece = 0;
                        #pragma hls_unroll yes
                        for (int k = 0; k < 4; k++) {
                            if (element == k) piece = nvhls::get_slc<8>(word, 8 * k);
                        }
                        #pragma hls_unroll yes
                        for (int k = 0; k < 4; k++) {
                            vector_data.set_slc(8 * k, piece);
                        }
                    } else if (mode == 1) {     // INT16: 2 elements per word
                        NVUINTW(spec::kMemAddrWidth) word_addr = memb_offset >> spec::int16_vector_addr_bits;
                        NVUINTW(spec::int16_vector_addr_bits) element = memb_offset;     // keeps the low bit
                        const spec::VectorType word = vector_mem[word_addr];
                        NVUINTW(16) piece = 0;
                        #pragma hls_unroll yes
                        for (int k = 0; k < 2; k++) {
                            if (element == k) piece = nvhls::get_slc<16>(word, 16 * k);
                        }
                        #pragma hls_unroll yes
                        for (int k = 0; k < 2; k++) {
                            vector_data.set_slc(16 * k, piece);
                        }
                    } else {                    // INT32: one element per word
                        NVUINTW(spec::kMemAddrWidth) word_addr = memb_offset;
                        vector_data = vector_mem[word_addr];
                    }

                    // Every PE gets its own matrix word (N_PE consecutive words starting at
                    // mema_offset * N_PE) and the same vector word. Push() blocks until that PE takes it.
                    #pragma hls_unroll yes
                    for (int i = 0; i < spec::N_PE; i++) {
                        NVUINTW(spec::kMemAddrWidth) matrix_addr = mema_offset * spec::N_PE + i;
                        matrix_data_out[i].Push(matrix_mem[matrix_addr]);
                        vector_data_out[i].Push(vector_data);
                    }

                } else if (buf_inst.opcode() == spec::Instruction::MI::WRITE) {
                    // Take one output word from every PE (each Pop() blocks until that PE has done its
                    // OUT) and store them in N_PE consecutive words starting at mema_offset * N_PE.
                    #pragma hls_unroll yes
                    for (int i = 0; i < spec::N_PE; i++) {
                        NVUINTW(spec::kMemAddrWidth) output_addr = mema_offset * spec::N_PE + i;
                        output_mem[output_addr] = output_data_in[i].Pop();
                    }
                }
                // NOP: nothing to do
                //////////////// END IMPLEMENTATION HERE ////////////////
            }
        }
    }
};


#endif // __MAIN_BUFFER_H__