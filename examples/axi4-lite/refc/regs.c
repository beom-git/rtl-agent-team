#include "regs.h"

int access_reg(uint32_t bank[4], int write, unsigned addr, unsigned strb, uint32_t *data) {
    if (addr >= 16 || (addr & 3)) {
        if (!write) *data = 0;
        return 2;
    }
    unsigned index = addr / 4;
    if (write) {
        uint32_t mask = 0;
        for (unsigned lane = 0; lane < 4; ++lane)
            if (strb & (1u << lane)) mask |= UINT32_C(255) << (8 * lane);
        bank[index] = (bank[index] & ~mask) | (*data & mask);
    } else {
        *data = bank[index];
    }
    return 0;
}
