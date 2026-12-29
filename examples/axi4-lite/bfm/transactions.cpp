#include <systemc>
#include <tlm_utils/simple_initiator_socket.h>
#include <tlm_utils/simple_target_socket.h>
#include "../refc/regs.h"

using namespace sc_core;
using namespace tlm;

static unsigned extra_delay = 0;

struct scratch : sc_module {
    tlm_utils::simple_target_socket<scratch> target{"target"};
    unsigned char bytes[16]{};

    SC_CTOR(scratch) {
        target.register_nb_transport_fw(this, &scratch::transport);
    }

    tlm_sync_enum transport(tlm_generic_payload &tx, tlm_phase &phase, sc_time &delay) {
        delay += sc_time(1 + extra_delay, SC_NS);
        if (phase == END_RESP) return TLM_COMPLETED;
        sc_assert(phase == BEGIN_REQ);
        unsigned a = tx.get_address();
        bool hit = a < sizeof(bytes) && a % 4 == 0;
        for (unsigned lane = 0; lane < 4; ++lane) {
            if (tx.is_read()) tx.get_data_ptr()[lane] = hit ? bytes[a + lane] : 0;
            else if (hit && tx.get_byte_enable_ptr()[lane])
                bytes[a + lane] = tx.get_data_ptr()[lane];
        }
        tx.set_response_status(hit ? TLM_OK_RESPONSE : TLM_ADDRESS_ERROR_RESPONSE);
        phase = BEGIN_RESP;
        return TLM_UPDATED;
    }
};

struct driver : sc_module {
    tlm_utils::simple_initiator_socket<driver> bus{"bus"};
    uint32_t bank[4]{};
    unsigned count = 0;

    SC_CTOR(driver) { SC_THREAD(exercise); }

    void transfer(bool write, unsigned addr, unsigned mask, uint32_t value) {
        unsigned char bytes[4], enables[4];
        for (unsigned i = 0; i < 4; ++i) {
            bytes[i] = value >> (8 * i);
            enables[i] = mask & (1u << i) ? 0xff : 0;
        }
        tlm_generic_payload tx;
        tx.set_command(write ? TLM_WRITE_COMMAND : TLM_READ_COMMAND);
        tx.set_address(addr);
        tx.set_data_ptr(bytes);
        tx.set_data_length(4);
        tx.set_streaming_width(4);
        tx.set_byte_enable_ptr(enables);
        tx.set_byte_enable_length(4);
        tlm_phase phase = BEGIN_REQ;
        sc_time delay = SC_ZERO_TIME;
        auto start = sc_time_stamp();
        auto status = bus->nb_transport_fw(tx, phase, delay);
        if (!count) {
            std::cout << (extra_delay ? "RAT_TIMING_FAULT " : "RAT_TIMING ")
                      << "response " << delay / sc_time(1, SC_NS) << std::endl;
        }
        wait(delay);
        int resp = access_reg(bank, write, addr, mask, &value);
        if (status != TLM_UPDATED || phase != BEGIN_RESP || delay != sc_time(1, SC_NS) ||
            tx.get_response_status() != (resp ? TLM_ADDRESS_ERROR_RESPONSE : TLM_OK_RESPONSE))
            SC_REPORT_FATAL("response", "unexpected status or latency");
        if (!write) for (unsigned i = 0; i < 4; ++i)
            if (bytes[i] != ((value >> (8 * i)) & 255)) SC_REPORT_FATAL("data", "C mismatch");
        phase = END_RESP;
        delay = SC_ZERO_TIME;
        status = bus->nb_transport_fw(tx, phase, delay);
        wait(delay);
        if (status != TLM_COMPLETED || sc_time_stamp() - start != sc_time(2, SC_NS))
            SC_REPORT_FATAL("issue", "unexpected interval");
        ++count;
    }

    void exercise() {
        for (unsigned addr = 0; addr < 256; ++addr) {
            transfer(false, addr, 15, 0);
            for (unsigned mask = 0; mask < 16; ++mask) {
                transfer(true, addr, mask, (addr * 17 + mask) * 0x10203041u);
                for (unsigned i = 0; i < 16; i += 4) transfer(false, i, 15, 0);
            }
        }
    }
};

int sc_main(int argc, char **) {
    extra_delay = argc > 1 ? 1 : 0;
    scratch target("target");
    driver master("master");
    master.bus.bind(target.target);
    sc_start();
    if (master.count != 20736) return 1;
    std::cout << "PASS " << master.count << " transactions, 0 mismatches, response=1 cycle, "
              << "issue=2 cycles, elapsed=" << sc_time_stamp() << '\n';
    return 0;
}
