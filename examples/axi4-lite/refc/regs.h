#ifndef AXI_LITE_REGS_H
#define AXI_LITE_REGS_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
// The caller supplies four zero-initialized words. Return AXI RESP.
int access_reg(uint32_t bank[4], int write, unsigned addr, unsigned strb, uint32_t *data);
#ifdef __cplusplus
}
#endif
#endif
