/* SPDX-License-Identifier: MIT */
#ifndef ESP32_CORDIC_SDK_H
#define ESP32_CORDIC_SDK_H

#include <stddef.h>
#include <stdint.h>

/*
 * Userspace Q1.31 math SDK replacing the removed /dev/esp32s31-cordic
 * kernel miscdevice.
 *
 * On ESP32-S31, when cordic@2039b000 is bound via uio_pdrv_genirq (with
 * ESP32S31_CLK_CORDIC enabled by the clock tree as CLK_IS_CRITICAL), this
 * library mmaps the CORDIC register aperture directly in userspace and
 * serializes multi-process access with a process-shared robust pthread
 * mutex in /tmp/.esp32_cordic.shm (falling back to software if the
 * shared lock cannot be initialized so all hardware callers use one
 * locking protocol).
 *
 * When no hardware CORDIC UIO device is present (e.g. ESP32-P4, which has
 * no CORDIC block), it falls back to single-precision float math executed
 * on the hardware RV32F FPU.
 */
enum esp32_cordic_func {
	ESP32_CORDIC_COS   = 0,
	ESP32_CORDIC_SIN   = 1,
	ESP32_CORDIC_ATAN2 = 2,
	ESP32_CORDIC_COSH  = 5,
	ESP32_CORDIC_SINH  = 6,
	ESP32_CORDIC_SQRT  = 9,
};

struct esp32_cordic_op {
	uint32_t function;
	int32_t x;
	int32_t y;
	int32_t result;
};

int esp32_cordic_calc(struct esp32_cordic_op *op);
int esp32_cordic_batch(struct esp32_cordic_op *ops, size_t count);
const char *esp32_cordic_backend(void);

#endif /* ESP32_CORDIC_SDK_H */
