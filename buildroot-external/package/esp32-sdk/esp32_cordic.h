/* SPDX-License-Identifier: MIT */
#ifndef ESP32_CORDIC_SDK_H
#define ESP32_CORDIC_SDK_H

#include <stddef.h>
#include <stdint.h>

/*
 * Userspace Q1.31 math SDK replacing the removed /dev/esp32s31-cordic
 * kernel miscdevice. Uses hardware RV32F/libm directly with zero syscall
 * overhead while preserving the exact Q1.31 input/output conventions.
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

#endif /* ESP32_CORDIC_SDK_H */
