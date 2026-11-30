#ifndef __PROCESSING_ELEMENT_H__
#define __PROCESSING_ELEMENT_H__

#pragma once

#include <systemc.h>
#include <nvhls_connections.h>
#include <nvhls_int.h>
#include "../Spec.h"
#include "../InstructionSpec.h"

using namespace nvhls;

SC_MODULE(ProcessingElement)
{
    sc_in<bool> clk;
    sc_in<bool> rst;

    Connections::In<spec::Instruction::ProcessingElementInstruction::Packed_t> pe_inst_in;
    Connections::In<spec::VectorType> vector_input;
    Connections::In<spec::VectorType> matrix_input;
    Connections::Out<spec::VectorType> vector_output;

    spec::AccumVectorType accumulation_register;


    SC_HAS_PROCESS(ProcessingElement);
    ProcessingElement(sc_module_name name)
        : sc_module(name),
          clk("clk"),
          rst("rst"),
          pe_inst_in("pe_inst_in"),
          vector_input("vector_input"),
          matrix_input("matrix_input"),
          vector_output("vector_output")

    {
        SC_THREAD(run);
        sensitive << clk.pos();
        async_reset_signal_is(rst, false);
    }

    //////////////// START IMPLEMENTATION HERE (helpers used by run) ////////////////
    typedef NVUINTW(spec::Instruction::ProcessingElementInstructionConfiguration::MODE_BITWIDTH)  Mode_t;
    typedef NVUINTW(spec::Instruction::ProcessingElementInstructionConfiguration::VALUE_BITWIDTH) Value_t;
    typedef NVINTW(64)  Wide_t;     // one accumulator lane, sign-extended to 64 bits
    typedef NVUINTW(64) UWide_t;

    enum { kModeInt8 = 0, kModeInt16 = 1 };   // the mode field, as spec::Instruction::Mode::opcode() encodes it

    // A word holds N lanes of W bits (4 x 8, 2 x 16 or 1 x 32); lane k is bits [W*k +: W].
    // The accumulator holds the same N lanes at twice the width: lane k is bits [2W*k +: 2W].

    // MAC: every accumulator lane += vector lane * matrix lane (signed, wrapping at 2W bits).
    // PASS: every accumulator lane = the sign-extended vector lane.
    template <unsigned int W, unsigned int N>
    static spec::AccumVectorType mac_lanes(spec::AccumVectorType acc, spec::VectorType v, spec::VectorType m, bool pass) {
        spec::AccumVectorType result = acc;
        #pragma hls_unroll yes
        for (unsigned int k = 0; k < N; k++) {
            NVINTW(W)     a    = nvhls::get_slc<W>(v, W * k);
            NVINTW(W)     b    = nvhls::get_slc<W>(m, W * k);
            NVINTW(2 * W) lane = nvhls::get_slc<2 * W>(acc, 2 * W * k);
            NVINTW(2 * W) next;
            if (pass) next = a;
            else      next = lane + a * b;
            result.set_slc(2 * W * k, next);
        }
        return result;
    }

    // RND: every accumulator lane = lane / 2^shift, rounded to nearest, ties to even.
    // After the arithmetic shift, add 1 if the part shifted out is more than half (round bit and
    // sticky), or exactly half and the result is odd.
    template <unsigned int W, unsigned int N>
    static spec::AccumVectorType rnd_lanes(spec::AccumVectorType acc, Value_t shift) {
        spec::AccumVectorType result = acc;
        #pragma hls_unroll yes
        for (unsigned int k = 0; k < N; k++) {
            NVINTW(2 * W) lane = nvhls::get_slc<2 * W>(acc, 2 * W * k);
            Wide_t x = lane;                    // sign-extended, so one formula serves every lane width
            Wide_t q = x >> shift;              // arithmetic shift right
            bool round_bit = false;             // the first bit shifted out
            bool sticky    = false;             // any bit below it is 1
            if (shift != 0) {
                Value_t below = shift - 1;
                Wide_t  from_round_bit = x >> below;
                round_bit = from_round_bit[0];
                UWide_t one = 1;
                UWide_t low_mask = (one << below) - 1;
                UWide_t low_bits = UWide_t(x) & low_mask;
                sticky = (low_bits != 0);
            }
            bool odd = q[0];
            if (round_bit && (sticky || odd)) q = q + 1;
            NVINTW(2 * W) next = q;
            result.set_slc(2 * W * k, next);
        }
        return result;
    }

    // OUT: every accumulator lane (2W bits, signed) clamped into a W-bit signed output lane.
    template <unsigned int W, unsigned int N>
    static spec::VectorType out_lanes(spec::AccumVectorType acc) {
        const long long hi = (1LL << (W - 1)) - 1;
        const long long lo = -(1LL << (W - 1));
        spec::VectorType result = 0;
        #pragma hls_unroll yes
        for (unsigned int k = 0; k < N; k++) {
            NVINTW(2 * W) lane = nvhls::get_slc<2 * W>(acc, 2 * W * k);
            NVINTW(W) clamped;
            if (lane > hi)      clamped = hi;
            else if (lane < lo) clamped = lo;
            else                clamped = lane;
            result.set_slc(W * k, clamped);
        }
        return result;
    }
    //////////////// END IMPLEMENTATION HERE (helpers used by run) ////////////////

    void run()
    {
        pe_inst_in.Reset();
        vector_input.Reset();
        matrix_input.Reset();
        vector_output.Reset();

        accumulation_register = 0;

        wait();

        while (1) {
            wait();


            //////////////// START IMPLEMENTATION HERE ////////////////
            // One instruction per pass. Pop() blocks until the controller sends one.
            spec::Instruction::ProcessingElementInstruction pe_inst(pe_inst_in.Pop());
            const Mode_t  mode  = pe_inst.mode();     // 0 = INT8, 1 = INT16, anything else = INT32
            const Value_t value = pe_inst.value();    // sub-opcode, or the shift amount for RND

            if (pe_inst.opcode() == spec::Instruction::PEI::RND) {
                // Divide every accumulator lane by 2^value, rounding to nearest, ties to even.
                if (mode == kModeInt8)       accumulation_register = rnd_lanes<8, 4>(accumulation_register, value);
                else if (mode == kModeInt16) accumulation_register = rnd_lanes<16, 2>(accumulation_register, value);
                else                         accumulation_register = rnd_lanes<32, 1>(accumulation_register, value);

            } else if (pe_inst.opcode() == spec::Instruction::PEI::NO_VALUE) {
                if (value == spec::Instruction::PEI::MAC || value == spec::Instruction::PEI::PASS) {
                    // Only MAC and PASS come with operands: the buffer pushes one matrix word and one
                    // vector word to this PE for each of them (in this order), so both Pops return.
                    const spec::VectorType m = matrix_input.Pop();
                    const spec::VectorType v = vector_input.Pop();
                    const bool pass = (value == spec::Instruction::PEI::PASS);
                    if (mode == kModeInt8)       accumulation_register = mac_lanes<8, 4>(accumulation_register, v, m, pass);
                    else if (mode == kModeInt16) accumulation_register = mac_lanes<16, 2>(accumulation_register, v, m, pass);
                    else                         accumulation_register = mac_lanes<32, 1>(accumulation_register, v, m, pass);

                } else if (value == spec::Instruction::PEI::OUT) {
                    // Clamp every accumulator lane into an output lane and send the word to the buffer.
                    // Push() blocks until the buffer takes it (its WRITE pops one word from every PE).
                    spec::VectorType out;
                    if (mode == kModeInt8)       out = out_lanes<8, 4>(accumulation_register);
                    else if (mode == kModeInt16) out = out_lanes<16, 2>(accumulation_register);
                    else                         out = out_lanes<32, 1>(accumulation_register);
                    vector_output.Push(out);

                } else if (value == spec::Instruction::PEI::CLR) {
                    accumulation_register = 0;
                }
                // NOP (and any other value): nothing to do
            }
            //////////////// END IMPLEMENTATION HERE ////////////////
        }
    }
};
#endif // ___PROCESSING_ELEMENT_H__