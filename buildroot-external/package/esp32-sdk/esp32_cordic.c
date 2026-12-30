/* SPDX-License-Identifier: MIT */
#include "esp32_cordic.h"

#include <errno.h>
#include <math.h>

#define Q31_SCALE 2147483648.0 /* 2^31 */
#define CORDIC_HYP_MAX 1200443359 /* floor(0.559 * 2^31) */
#define CORDIC_SQRT_MIN 229566002 /* ceil(0.1069 * 2^31) */

static inline int32_t double_to_q31(double v)
{
	double scaled = v * Q31_SCALE;

	if (scaled >= 2147483647.0)
		return INT32_MAX;
	if (scaled <= -2147483648.0)
		return INT32_MIN;
	return (int32_t)llround(scaled);
}

int esp32_cordic_calc(struct esp32_cordic_op *op)
{
	double x, y, res;

	if (!op)
		return -EINVAL;

	x = (double)op->x / Q31_SCALE;
	y = (double)op->y / Q31_SCALE;

	switch (op->function) {
	case ESP32_CORDIC_COS:
		if (op->y)
			return -EINVAL;
		res = cos(x * M_PI);
		break;
	case ESP32_CORDIC_SIN:
		if (op->y)
			return -EINVAL;
		res = sin(x * M_PI);
		break;
	case ESP32_CORDIC_ATAN2:
		if (!op->x && !op->y)
			return -EDOM;
		res = atan2(y, x) / M_PI;
		break;
	case ESP32_CORDIC_COSH:
		if (op->y)
			return -EINVAL;
		if (op->x < -CORDIC_HYP_MAX || op->x > CORDIC_HYP_MAX)
			return -ERANGE;
		res = 0.5 * cosh(2.0 * x);
		break;
	case ESP32_CORDIC_SINH:
		if (op->y)
			return -EINVAL;
		if (op->x < -CORDIC_HYP_MAX || op->x > CORDIC_HYP_MAX)
			return -ERANGE;
		res = 0.5 * sinh(2.0 * x);
		break;
	case ESP32_CORDIC_SQRT:
		if (op->y)
			return -EINVAL;
		if (op->x < CORDIC_SQRT_MIN)
			return -ERANGE;
		res = sqrt(x);
		break;
	default:
		return -EINVAL;
	}

	op->result = double_to_q31(res);
	return 0;
}

int esp32_cordic_batch(struct esp32_cordic_op *ops, size_t count)
{
	size_t i;
	int ret;

	if (!ops && count)
		return -EINVAL;
	for (i = 0; i < count; i++) {
		ret = esp32_cordic_calc(&ops[i]);
		if (ret)
			return ret;
	}
	return 0;
}
