#include "Vaxi_lite_top_wrapper.h"
#include "verilated_cov.h"
#include "../refc/regs.h"
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <random>
#include <string>

// A pin-level scoreboard. Track accepted halves, never internal RTL state.
struct bench {
    Vaxi_lite_top_wrapper dut;
    uint32_t bank[4]{};
    uint32_t data = 0, expected = 0;
    int addr = -1, mask = -1, b = -1, r = -1;
    unsigned cycle = 0, writes = 0, reads = 0, masks = 0;
    std::map<std::string, unsigned> hits;
    bool aw_fire = false, w_fire = false, ar_fire = false;

    void check(bool ok, const char *what) {
        if (!ok) {
            std::cerr << "FAIL cycle=" << cycle << " " << what << '\n';
            std::exit(1);
        }
    }

    void outputs() {
        check(dut.o_awready == (addr < 0 && b < 0), "AWREADY");
        check(dut.o_wready == (mask < 0 && b < 0), "WREADY");
        check(dut.o_arready == (r < 0), "ARREADY");
        check(dut.o_bvalid == (b >= 0), "BVALID");
        check(dut.o_rvalid == (r >= 0), "RVALID");
        if (b >= 0) check(dut.o_bresp == b, "BRESP");
        if (r >= 0) {
            check(dut.o_rresp == r, "RRESP");
            check(dut.o_rdata == expected, "RDATA");
        }
    }

    // Negative address or mask means no VALID on that request channel.
    void tick(int aw = -1, int strobe = -1, uint32_t value = 0, int ar = -1,
              bool br = true, bool rr = true, unsigned prot = 0) {
        ++cycle;
        dut.clk = 0;
        dut.i_awvalid = aw >= 0;
        dut.i_awaddr = aw;
        dut.i_awprot = prot & 7;
        dut.i_wvalid = strobe >= 0;
        dut.i_wstrb = strobe;
        dut.i_wdata = value;
        dut.i_arvalid = ar >= 0;
        dut.i_araddr = ar;
        dut.i_arprot = prot >> 3 & 7;
        dut.i_bready = br;
        dut.i_rready = rr;
        dut.eval();
        outputs();
        aw_fire = aw >= 0 && dut.o_awready;
        w_fire = strobe >= 0 && dut.o_wready;
        ar_fire = ar >= 0 && dut.o_arready;
        if (b >= 0 && !br) ++hits["b_stall"];
        if (r >= 0 && !rr) ++hits["r_stall"];
        if (br) b = -1;
        if (rr) r = -1;
        if (ar_fire) {
            r = access_reg(bank, 0, ar, 0, &expected);
            ++hits[r ? "bad_read" : "read"];
            ++reads;
        }
        if (aw_fire) addr = aw;
        if (w_fire) {
            data = value;
            mask = strobe;
        }
        if (addr >= 0 && mask >= 0) {
            ++hits[aw_fire ? (w_fire ? "paired" : "w_first") : "aw_first"];
            b = access_reg(bank, 1, addr, mask, &data);
            if (b) ++hits["bad_write"];
            if (!b && ar_fire && addr == ar) ++hits["collision"];
            ++writes;
            addr = mask = -1;
        }
        dut.clk = 1;
        dut.eval();
        outputs();
    }

    void reset() {
        dut.clk = 0;
        dut.rst_n = 1;
        dut.eval();
        dut.rst_n = 0;
        dut.eval();  // No rising clock edge since reset assertion.
        for (auto &word : bank) word = 0;
        addr = mask = b = r = -1;
        outputs();
        dut.i_awvalid = dut.i_wvalid = dut.i_arvalid = 0;
        dut.clk = 1;
        dut.eval();
        dut.clk = 0;
        dut.eval();
        dut.rst_n = 1;
        dut.eval();
        for (int i = 0; i < 16; i += 4) read(i);
        ++hits["reset"];
    }

    void read(int a) {
        tick(-1, -1, 0, a);
        tick();
    }

    void directed() {
        reset();
        tick(0);
        reset();
        tick(-1, 15, 0x55555555);
        reset();
        tick(0, 15, 0xffffffff, 0);
        tick(-1, -1, 0, -1, false, false);
        reset();
        for (int a = 0; a < 16; a += 4) {
            for (int m = 0; m < 16; ++m) {
                tick(a, 15, 0x12345678);
                tick();
                if (m % 2) {
                    tick(a);
                    tick();
                    tick(-1, m, 0xedcba987, a);
                } else {
                    tick(-1, m, 0xedcba987);
                    tick();
                    tick(a, -1, 0, a);
                }
                for (int i = 0; i < 4; ++i) tick(-1, -1, 0, -1, false, false);
                tick();
                read(a);
                masks |= 1u << m;
                ++hits["masked"];
            }
        }
        for (int a = 0; a < 256; ++a) {
            if (a < 16 && a % 4 == 0) continue;
            tick(a, 15, 0, a);
            tick();
            for (int i = 0; i < 16; i += 4) read(i);
        }
        for (int i = 0; i < 32; ++i) {
            tick(4, 15, i, 4);
            check(aw_fire && w_fire && ar_fire, "issue interval");
            tick(4, 15, i + 1, 4);
            check(!aw_fire && !w_fire && !ar_fire, "retirement");
            ++hits["cadence"];
        }
        // Complete the held request from the last retirement cycle.
        tick(4, 15, 32, 4);
        tick();
        read(4);
    }

    void random_traffic(unsigned seed) {
        std::mt19937 rng(seed);
        int aw = -1, ar = -1, strobe = -1;
        unsigned awprot = 0, arprot = 0;
        uint32_t value = 0;
        auto address = [&]() -> int { return rng() % 3 ? rng() & 12 : rng() & 255; };
        for (unsigned i = 0; i < 20000; ++i) {
            if (aw < 0 && rng() % 2) { aw = address(); awprot = rng() & 7; }
            if (ar < 0 && rng() % 2) { ar = address(); arprot = rng() & 7; }
            if (strobe < 0 && rng() % 2) { strobe = rng() & 15; value = rng(); }
            bool br = rng() % 2, rr = rng() % 2;
            tick(aw, strobe, value, ar, br, rr, awprot | (arprot << 3));
            if (aw_fire) aw = -1;
            if (w_fire) strobe = -1;
            if (ar_fire) ar = -1;
        }
        // Finish pending traffic. Supply only the missing half of a final write.
        for (int i = 0; i < 8; ++i) {
            if (addr >= 0 && strobe < 0) strobe = 15;
            if (mask >= 0 && aw < 0) aw = 0;
            tick(aw, strobe, value, ar, true, true, awprot | (arprot << 3));
            if (aw_fire) aw = -1;
            if (w_fire) strobe = -1;
            if (ar_fire) ar = -1;
        }
        check(addr < 0 && mask < 0 && b < 0 && r < 0 && aw < 0 && ar < 0 && strobe < 0,
              "drain");
        for (int i = 0; i < 16; i += 4) read(i);
    }
};

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    unsigned seed = 0;
    const std::string prefix = "+verilator+seed+";
    for (int i = 1; i < argc; ++i) {
        std::string arg(argv[i]);
        if (arg.find(prefix) == 0) seed = std::stoul(arg.substr(prefix.size()));
    }
    bench tb;
    tb.check(seed != 0, "seed");
    tb.directed();
    tb.random_traffic(seed);
    tb.check(tb.masks == 0xffff && tb.hits.size() == 12, "functional coverage");
    tb.dut.final();
    VerilatedCov::write("coverage.dat");
    for (const auto &hit : tb.hits)
        std::cout << "RAT_CHECK_POINT axi." << hit.first << ' ' << hit.second << " 0\n";
    std::cout << "AXI_RESULT seed=" << seed << " cycles=" << tb.cycle
              << " reads=" << tb.reads << " writes=" << tb.writes << " masks=16\nRAT_SIM_PASS\n";
    return 0;
}
