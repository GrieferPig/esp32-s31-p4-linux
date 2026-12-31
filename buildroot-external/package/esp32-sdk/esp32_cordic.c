/* SPDX-License-Identifier: MIT */
#define _DEFAULT_SOURCE
#include "esp32_cordic.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#define CORDIC_REG_CFG		0x00
#define CORDIC_REG_ARG1		0x04
#define CORDIC_REG_ARG2		0x08
#define CORDIC_REG_RES1		0x0c
#define CORDIC_REG_RES2		0x10

#define CORDIC_PREC_SHIFT	4
#define CORDIC_SCALE_SHIFT	8
#define CORDIC_TWO_RESULTS	(1U << 19)
#define CORDIC_TWO_ARGS		(1U << 20)
#define CORDIC_Q31		((1U << 21) | (1U << 22))
#define CORDIC_START		(1U << 29)
#define CORDIC_READY		(1U << 31)

#define CORDIC_PREC_12		2U
#define CORDIC_PREC_24		5U
#define CORDIC_MMIO_SIZE	0x1000U
#define CORDIC_POLL_LIMIT	100000U

#define Q31_SCALE_F		2147483648.0f /* 2^31 */
#define PI_F			3.14159265358979323846f
#define CORDIC_HYP_MAX		1200443359 /* floor(0.559 * 2^31) */
#define CORDIC_SQRT_MIN		229566002  /* ceil(0.1069 * 2^31) */

#define CORDIC_LOCK_MAGIC	0x434f5244U
#define CORDIC_LOCK_PATH	"/tmp/.esp32_cordic.shm"

struct cordic_shm_lock {
	uint32_t magic;
	pthread_mutex_t mtx;
};

static int g_uio_fd = -1;
static volatile uint32_t *g_regs;
static struct cordic_shm_lock *g_shm;
static pthread_once_t g_init_once = PTHREAD_ONCE_INIT;

static bool esp32_cordic_init_shm_lock(void)
{
	int fd;
	struct stat st;
	void *p;
	bool ok = false;

	/*
	 * All hardware callers must share the same synchronization object so no
	 * process can access CORDIC registers under an independent lock.
	 */
	fd = open(CORDIC_LOCK_PATH, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0666);
	if (fd < 0)
		return false;
	if (flock(fd, LOCK_EX) < 0) {
		close(fd);
		return false;
	}
	if (fstat(fd, &st) < 0 || !S_ISREG(st.st_mode))
		goto out_unlock;
	/* Override process umask so unprivileged processes can share the lock. */
	(void)fchmod(fd, 0666);
	if (st.st_size < (off_t)sizeof(*g_shm)) {
		if (ftruncate(fd, sizeof(*g_shm)) < 0)
			goto out_unlock;
	}
	p = mmap(NULL, sizeof(*g_shm), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	if (p != MAP_FAILED) {
		struct cordic_shm_lock *shm = p;

		if (__atomic_load_n(&shm->magic, __ATOMIC_ACQUIRE) != CORDIC_LOCK_MAGIC) {
			pthread_mutexattr_t attr;

			if (pthread_mutexattr_init(&attr) == 0) {
				if (pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED) == 0 &&
				    pthread_mutexattr_setrobust(&attr, PTHREAD_MUTEX_ROBUST) == 0 &&
				    pthread_mutex_init(&shm->mtx, &attr) == 0)
					__atomic_store_n(&shm->magic, CORDIC_LOCK_MAGIC, __ATOMIC_RELEASE);
				pthread_mutexattr_destroy(&attr);
			}
		}
		if (__atomic_load_n(&shm->magic, __ATOMIC_ACQUIRE) == CORDIC_LOCK_MAGIC) {
			g_shm = shm;
			ok = true;
		} else {
			munmap(p, sizeof(*g_shm));
		}
	}
out_unlock:
	flock(fd, LOCK_UN);
	close(fd);
	return ok;
}

static int esp32_cordic_lock(void)
{
	int rc;

	if (!g_shm)
		return -ENOLCK;
	rc = pthread_mutex_lock(&g_shm->mtx);
	if (rc == EOWNERDEAD) {
		rc = pthread_mutex_consistent(&g_shm->mtx);
		if (rc) {
			pthread_mutex_unlock(&g_shm->mtx);
			return -rc;
		}
	}
	return rc ? -rc : 0;
}

static void esp32_cordic_unlock(void)
{
	if (g_shm)
		pthread_mutex_unlock(&g_shm->mtx);
}

static inline void mmio_write(uint32_t off, uint32_t val)
{
	g_regs[off >> 2] = val;
}

static inline uint32_t mmio_read(uint32_t off)
{
	return g_regs[off >> 2];
}

static bool uio_is_cordic(const char *uio_name)
{
	char path[320], buf[128];
	int fd;
	ssize_t n;

	snprintf(path, sizeof(path), "/sys/class/uio/%s/device/of_node/compatible", uio_name);
	fd = open(path, O_RDONLY);
	if (fd >= 0) {
		n = read(fd, buf, sizeof(buf) - 1);
		close(fd);
		if (n > 0) {
			buf[n] = '\0';
			if (strstr(buf, "espressif,esp32s31-cordic"))
				return true;
		}
	}

	snprintf(path, sizeof(path), "/sys/class/uio/%s/name", uio_name);
	fd = open(path, O_RDONLY);
	if (fd >= 0) {
		n = read(fd, buf, sizeof(buf) - 1);
		close(fd);
		if (n > 0) {
			buf[n] = '\0';
			if (strstr(buf, "cordic"))
				return true;
		}
	}

	return false;
}

static void esp32_cordic_init_once(void)
{
	DIR *dir;
	struct dirent *de;

	dir = opendir("/sys/class/uio");
	if (!dir)
		return;

	while ((de = readdir(dir)) != NULL) {
		char devpath[272];
		void *map;
		int fd;

		if (strncmp(de->d_name, "uio", 3) != 0)
			continue;
		if (!uio_is_cordic(de->d_name))
			continue;

		snprintf(devpath, sizeof(devpath), "/dev/%s", de->d_name);
		fd = open(devpath, O_RDWR | O_CLOEXEC);
		if (fd < 0)
			continue;

		map = mmap(NULL, CORDIC_MMIO_SIZE, PROT_READ | PROT_WRITE,
			   MAP_SHARED, fd, 0);
		if (map == MAP_FAILED) {
			close(fd);
			continue;
		}

		if (!esp32_cordic_init_shm_lock()) {
			munmap(map, CORDIC_MMIO_SIZE);
			close(fd);
			break;
		}

		g_uio_fd = fd;
		g_regs = (volatile uint32_t *)map;
		break;
	}
	closedir(dir);
}

static void esp32_cordic_init(void)
{
	pthread_once(&g_init_once, esp32_cordic_init_once);
}

const char *esp32_cordic_backend(void)
{
	esp32_cordic_init();
	return g_regs ? "hw-uio" : "sw-rv32f";
}

static int esp32_cordic_config(const struct esp32_cordic_op *op, uint32_t *cfg)
{
	uint32_t mode = CORDIC_Q31 | CORDIC_TWO_RESULTS |
			(CORDIC_PREC_24 << CORDIC_PREC_SHIFT);

	switch (op->function) {
	case ESP32_CORDIC_COS:
	case ESP32_CORDIC_SIN:
		break;
	case ESP32_CORDIC_ATAN2:
		if (!op->x && !op->y)
			return -EDOM;
		mode |= CORDIC_TWO_ARGS;
		break;
	case ESP32_CORDIC_COSH:
	case ESP32_CORDIC_SINH:
		if (op->x < -CORDIC_HYP_MAX || op->x > CORDIC_HYP_MAX)
			return -ERANGE;
		mode |= (1U << CORDIC_SCALE_SHIFT);
		break;
	case ESP32_CORDIC_SQRT:
		if (op->x < CORDIC_SQRT_MIN)
			return -ERANGE;
		mode &= ~(0xfU << CORDIC_PREC_SHIFT);
		mode |= (CORDIC_PREC_12 << CORDIC_PREC_SHIFT);
		break;
	default:
		return -EINVAL;
	}

	if (!(mode & CORDIC_TWO_ARGS) && op->y)
		return -EINVAL;

	*cfg = mode | (op->function & 0xfU);
	return 0;
}

static int esp32_cordic_calc_hw(struct esp32_cordic_op *ops, size_t count)
{
	size_t i;
	int ret = 0;

	ret = esp32_cordic_lock();
	if (ret)
		return ret;

	for (i = 0; i < count; i++) {
		uint32_t cfg, poll;

		ret = esp32_cordic_config(&ops[i], &cfg);
		if (ret)
			break;

		mmio_write(CORDIC_REG_CFG, cfg);
		mmio_write(CORDIC_REG_ARG1, (uint32_t)ops[i].x);
		if (cfg & CORDIC_TWO_ARGS)
			mmio_write(CORDIC_REG_ARG2, (uint32_t)ops[i].y);
		mmio_write(CORDIC_REG_CFG, cfg | CORDIC_START);

		for (poll = 0; poll < CORDIC_POLL_LIMIT; poll++) {
			if (mmio_read(CORDIC_REG_CFG) & CORDIC_READY)
				break;
		}
		if (poll == CORDIC_POLL_LIMIT) {
			ret = -ETIMEDOUT;
			break;
		}

		ops[i].result = (int32_t)mmio_read(CORDIC_REG_RES1);
		(void)mmio_read(CORDIC_REG_RES2);
	}

	esp32_cordic_unlock();
	return ret;
}

static inline int32_t float_to_q31(float v)
{
	float scaled = v * Q31_SCALE_F;

	if (scaled >= 2147483520.0f) /* largest float < 2^31 */
		return INT32_MAX;
	if (scaled <= -2147483648.0f)
		return INT32_MIN;
	return (int32_t)lrintf(scaled);
}

static int esp32_cordic_calc_sw(struct esp32_cordic_op *op)
{
	float x, y, res;

	x = (float)op->x / Q31_SCALE_F;
	y = (float)op->y / Q31_SCALE_F;

	switch (op->function) {
	case ESP32_CORDIC_COS:
		if (op->y)
			return -EINVAL;
		res = cosf(x * PI_F);
		break;
	case ESP32_CORDIC_SIN:
		if (op->y)
			return -EINVAL;
		res = sinf(x * PI_F);
		break;
	case ESP32_CORDIC_ATAN2:
		if (!op->x && !op->y)
			return -EDOM;
		res = atan2f(y, x) / PI_F;
		break;
	case ESP32_CORDIC_COSH:
		if (op->y)
			return -EINVAL;
		if (op->x < -CORDIC_HYP_MAX || op->x > CORDIC_HYP_MAX)
			return -ERANGE;
		res = 0.5f * coshf(2.0f * x);
		break;
	case ESP32_CORDIC_SINH:
		if (op->y)
			return -EINVAL;
		if (op->x < -CORDIC_HYP_MAX || op->x > CORDIC_HYP_MAX)
			return -ERANGE;
		res = 0.5f * sinhf(2.0f * x);
		break;
	case ESP32_CORDIC_SQRT:
		if (op->y)
			return -EINVAL;
		if (op->x < CORDIC_SQRT_MIN)
			return -ERANGE;
		res = sqrtf(x);
		break;
	default:
		return -EINVAL;
	}

	op->result = float_to_q31(res);
	return 0;
}

int esp32_cordic_batch(struct esp32_cordic_op *ops, size_t count)
{
	size_t i;
	int ret;

	if (!ops && count)
		return -EINVAL;
	if (!count)
		return 0;

	esp32_cordic_init();
	if (g_regs)
		return esp32_cordic_calc_hw(ops, count);

	for (i = 0; i < count; i++) {
		ret = esp32_cordic_calc_sw(&ops[i]);
		if (ret)
			return ret;
	}
	return 0;
}

int esp32_cordic_calc(struct esp32_cordic_op *op)
{
	if (!op)
		return -EINVAL;
	return esp32_cordic_batch(op, 1);
}
