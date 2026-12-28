#include "regs.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    uint32_t bank[4] = {0};
    uint32_t data = 0x12345678;
    assert(access_reg(bank, 1, 4, 15, &data) == 0);
    data = 0xaabbccdd;
    assert(access_reg(bank, 1, 4, 5, &data) == 0);
    assert(access_reg(bank, 1, 4, 0, &data) == 0);
    assert(bank[1] == 0x12bb56dd);
    for (unsigned addr = 0; addr < 256; ++addr) {
        int valid = addr == 0 || addr == 4 || addr == 8 || addr == 12;
        data = 0xffffffff;
        assert(access_reg(bank, 0, addr, 0, &data) == (valid ? 0 : 2));
        assert(data == (addr == 4 ? 0x12bb56ddu : 0));
        if (!valid) {
            data = 0xdeadbeef;
            assert(access_reg(bank, 1, addr, 15, &data) == 2);
            assert(!bank[0] && bank[1] == 0x12bb56dd && !bank[2] && !bank[3]);
        }
    }
    puts("PASS 256 read decodes, 252 rejected writes, full/partial/zero-mask sequence");
    return 0;
}
