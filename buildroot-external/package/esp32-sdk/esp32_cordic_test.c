/* SPDX-License-Identifier: MIT */
#include "esp32_cordic.h"

#include <math.h>
#include <stdio.h>
#include <time.h>

static int check(const char *name, uint32_t fn, double x, double y, double expected)
{
	struct esp32_cordic_op op = {
		.function = fn,
		.x = (int32_t)llround(x * 2147483648.0),
		.y = (int32_t)llround(y * 2147483648.0),
	};
	int ret = esp32_cordic_calc(&op);
	double got = (double)op.result / 2147483648.0;
	double err = fabs(got - expected);

	printf("%-8s ret=%d got=%.7f exp=%.7f err=%.2e\n", name, ret, got, expected, err);
	return (ret != 0 || err > 1e-4) ? 1 : 0;
}

int main(void)
{
	int fail = 0;
	struct timespec t0, t1;
	struct esp32_cordic_op op = { .function = ESP32_CORDIC_SIN, .x = 0x20000000 };
	struct esp32_cordic_op batch[64];
	int i;

	printf("backend: %s\n", esp32_cordic_backend());
	fail |= check("sin",   ESP32_CORDIC_SIN,   0.25, 0.0, sin(0.25 * M_PI));
	fail |= check("cos",   ESP32_CORDIC_COS,   0.25, 0.0, cos(0.25 * M_PI));
	fail |= check("atan2", ESP32_CORDIC_ATAN2, 0.5,  0.5, atan2(0.5, 0.5) / M_PI);
	fail |= check("sinh",  ESP32_CORDIC_SINH,  0.25, 0.0, 0.5 * sinh(0.5));
	fail |= check("cosh",  ESP32_CORDIC_COSH,  0.25, 0.0, 0.5 * cosh(0.5));
	fail |= check("sqrt",  ESP32_CORDIC_SQRT,  0.25, 0.0, 0.5);

	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < 10000; i++)
		esp32_cordic_calc(&op);
	clock_gettime(CLOCK_MONOTONIC, &t1);
	double us = (t1.tv_sec - t0.tv_sec) * 1e6 + (t1.tv_nsec - t0.tv_nsec) / 1e3;
	printf("10000 Q31 sin ops (single): %.1f us (%.2f us/op)\n", us, us / 10000.0);

	for (i = 0; i < 64; i++)
		batch[i] = op;
	clock_gettime(CLOCK_MONOTONIC, &t0);
	for (i = 0; i < 156; i++)
		esp32_cordic_batch(batch, 64);
	clock_gettime(CLOCK_MONOTONIC, &t1);
	us = (t1.tv_sec - t0.tv_sec) * 1e6 + (t1.tv_nsec - t0.tv_nsec) / 1e3;
	printf("9984 Q31 sin ops (batch64): %.1f us (%.2f us/op)\n", us, us / 9984.0);

	printf("esp32-cordic-sdk: %s\n", fail ? "FAIL" : "PASS");
	return fail;
}
