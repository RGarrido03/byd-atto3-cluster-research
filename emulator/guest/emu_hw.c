/*
 * LD_PRELOAD hardware shim for the BYD cluster emulator (ARM32).
 *
 * Replaces the ARK1680-only devices used by Launcher with host-controlled
 * stubs:
 *   /dev/i2c-0/1/2         cluster MCU on addr 0x77 (frames 0x00..0x0f)
 *   /dev/ark_i2c_mcu       screen/mode ioctl 0x4004aa00 -> 2
 *   /dev/ark_jpeg          JPEG animation ioctls (0x4004e00d/0f/10) -> 0
 *   /dev/xs508             encryption device ioctl 0x6011 -> success
 *   /proc/display          read() returns 5 zero bytes
 *
 * MCU frames are read from /mnt/host/frames.bin (16 * 9 bytes, data +
 * additive checksum).  UI -> MCU writes are appended to
 * /mnt/host/i2c_writes.log.
 */
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdint.h>
#include <stddef.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <errno.h>

#define FRAMES_PATH "/mnt/host/frames.bin"
#define WRITES_PATH "/mnt/host/i2c_writes.log"

#define FD_KIND_NORMAL 0
#define FD_KIND_I2C    1
#define FD_KIND_MCU    2
#define FD_KIND_JPEG   3
#define FD_KIND_XS508  4
#define FD_KIND_DISPLAY 5
#define FD_MAX 1024

static int fd_kind[FD_MAX];

#define I2C_M_RD 0x0001
#define I2C_RDWR 0x0707
#define IOCTL_MCU_QUERY 0x4004aa00UL
#define IOCTL_JPEG_GET_STATUS 0x4004e00fUL
#define IOCTL_JPEG_GET_STATUS2 0x4004e010UL
#define IOCTL_JPEG_START 0x4004e00dUL
#define IOCTL_XS508_ENCRYPT 0x6011UL

struct i2c_msg {
    uint16_t addr;
    uint16_t flags;
    uint16_t len;
    uint8_t *buf;
};

struct i2c_rdwr_ioctl_data {
    struct i2c_msg *msgs;
    uint32_t nmsgs;
};

static int streq(const char *a, const char *b)
{
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}

static int is_i2c_path(const char *p)
{
    return streq(p, "/dev/i2c-0") || streq(p, "/dev/i2c-1") ||
           streq(p, "/dev/i2c-2");
}

static int path_kind(const char *p)
{
    if (is_i2c_path(p)) return FD_KIND_I2C;
    if (streq(p, "/dev/ark_i2c_mcu")) return FD_KIND_MCU;
    if (streq(p, "/dev/ark_jpeg")) return FD_KIND_JPEG;
    if (streq(p, "/dev/xs508")) return FD_KIND_XS508;
    if (streq(p, "/proc/display")) return FD_KIND_DISPLAY;
    return FD_KIND_NORMAL;
}

static void remember_fd(int fd, int kind)
{
    if (fd >= 0 && fd < FD_MAX) fd_kind[fd] = kind;
}

static int open_fake(void)
{
    long fd = syscall(SYS_openat, AT_FDCWD, "/dev/null", O_RDWR | O_CLOEXEC, 0);
    return (int)fd;
}

static int open_common(const char *path, int flags, mode_t mode)
{
    int kind = path_kind(path);
    if (kind != FD_KIND_NORMAL) {
        int fd = open_fake();
        if (fd >= 0) remember_fd(fd, kind);
        return fd;
    }
    return (int)syscall(SYS_openat, AT_FDCWD, path, flags, mode);
}

int open(const char *path, int flags, ...)
{
    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap; va_start(ap, flags); mode = va_arg(ap, mode_t); va_end(ap);
    }
    return open_common(path, flags, mode);
}

int open64(const char *path, int flags, ...)
{
    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap; va_start(ap, flags); mode = va_arg(ap, mode_t); va_end(ap);
    }
    return open_common(path, flags, mode);
}

int openat(int dirfd, const char *path, int flags, ...)
{
    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap; va_start(ap, flags); mode = va_arg(ap, mode_t); va_end(ap);
    }
    if (dirfd == AT_FDCWD && path[0] == '/') return open_common(path, flags, mode);
    return (int)syscall(SYS_openat, dirfd, path, flags, mode);
}

int openat64(int dirfd, const char *path, int flags, ...)
{
    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE)) {
        va_list ap; va_start(ap, flags); mode = va_arg(ap, mode_t); va_end(ap);
    }
    if (dirfd == AT_FDCWD && path[0] == '/') return open_common(path, flags, mode);
    return (int)syscall(SYS_openat, dirfd, path, flags, mode);
}

int access(const char *path, int mode)
{
    int kind = path_kind(path);
    if (kind != FD_KIND_NORMAL) return 0;
    return (int)syscall(SYS_faccessat, AT_FDCWD, path, mode, 0);
}

int close(int fd)
{
    if (fd >= 0 && fd < FD_MAX) fd_kind[fd] = FD_KIND_NORMAL;
    return (int)syscall(SYS_close, fd);
}

static void default_frames(uint8_t frames[16][9])
{
    int i, j;
    for (i = 0; i < 16; i++) {
        for (j = 0; j < 9; j++) frames[i][j] = 0;
        frames[i][8] = (uint8_t)i; /* checksum = id + sum(data) */
    }
}

static void load_frames(uint8_t frames[16][9])
{
    uint8_t buf[16 * 9];
    long fd, n;
    default_frames(frames);
    fd = syscall(SYS_openat, AT_FDCWD, FRAMES_PATH, O_RDONLY | O_CLOEXEC, 0);
    if (fd < 0) return;
    n = syscall(SYS_read, (int)fd, buf, sizeof(buf));
    syscall(SYS_close, (int)fd);
    if (n == (long)sizeof(buf)) {
        int i, j;
        for (i = 0; i < 16; i++)
            for (j = 0; j < 9; j++) frames[i][j] = buf[i * 9 + j];
    }
}

static void append_write_log(const uint8_t *msg, uint16_t len)
{
    static const char hex[] = "0123456789abcdef";
    char line[128];
    int p = 0, i;
    long fd;
    line[p++] = 'W'; line[p++] = ' ';
    for (i = 0; i < (int)len && i < 12; i++) {
        line[p++] = hex[(msg[i] >> 4) & 0xf];
        line[p++] = hex[msg[i] & 0xf];
        if (i + 1 < (int)len) line[p++] = ' ';
    }
    line[p++] = '\n';
    fd = syscall(SYS_openat, AT_FDCWD, WRITES_PATH,
                 O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0644);
    if (fd >= 0) {
        syscall(SYS_write, (int)fd, line, p);
        syscall(SYS_close, (int)fd);
    }
}

static int i2c_rdwr_ioctl(struct i2c_rdwr_ioctl_data *data)
{
    uint8_t frames[16][9];
    uint32_t i;
    if (!data || !data->msgs) { errno = EINVAL; return -1; }
    load_frames(frames);
    for (i = 0; i < data->nmsgs; i++) {
        struct i2c_msg *m = &data->msgs[i];
        if (m->flags & I2C_M_RD) {
            uint8_t id = 0;
            /* ReadFrame uses write(id) followed by read(9).  Find the id in
             * the preceding write message, or default to message index. */
            if (i > 0 && data->msgs[i - 1].len >= 1 && data->msgs[i - 1].buf)
                id = data->msgs[i - 1].buf[0];
            else
                id = (uint8_t)i;
            if (id < 16 && m->buf) {
                uint16_t n = m->len < 9 ? m->len : 9;
                uint16_t j;
                for (j = 0; j < n; j++) m->buf[j] = frames[id][j];
            }
        } else {
            if (m->len >= 2 && m->buf) append_write_log(m->buf, m->len);
        }
    }
    return (int)data->nmsgs;
}

int ioctl(int fd, unsigned long request, ...)
{
    va_list ap;
    void *arg;
    int kind;
    va_start(ap, request);
    arg = va_arg(ap, void *);
    va_end(ap);
    kind = (fd >= 0 && fd < FD_MAX) ? fd_kind[fd] : FD_KIND_NORMAL;
    if (kind == FD_KIND_I2C) {
        if (request == I2C_RDWR) return i2c_rdwr_ioctl((struct i2c_rdwr_ioctl_data *)arg);
        return 0; /* I2C_SLAVE_FORCE, timeout, retries, tenbit, ... */
    }
    if (kind == FD_KIND_MCU) {
        if (request == IOCTL_MCU_QUERY && arg) *(int *)arg = 2;
        return 0;
    }
    if (kind == FD_KIND_JPEG) {
        if ((request == IOCTL_JPEG_GET_STATUS ||
             request == IOCTL_JPEG_GET_STATUS2) && arg) *(int *)arg = 0;
        return 0;
    }
    if (kind == FD_KIND_XS508) {
        return 0;
    }
    return (int)syscall(SYS_ioctl, fd, request, arg);
}

ssize_t read(int fd, void *buf, size_t count)
{
    int kind = (fd >= 0 && fd < FD_MAX) ? fd_kind[fd] : FD_KIND_NORMAL;
    if (kind == FD_KIND_DISPLAY) {
        size_t n = count < 5 ? count : 5;
        size_t i;
        if (!buf) return -1;
        for (i = 0; i < n; i++) ((uint8_t *)buf)[i] = 0;
        return (ssize_t)n;
    }
    if (kind != FD_KIND_NORMAL) return 0;
    return (ssize_t)syscall(SYS_read, fd, buf, count);
}

ssize_t write(int fd, const void *buf, size_t count)
{
    int kind = (fd >= 0 && fd < FD_MAX) ? fd_kind[fd] : FD_KIND_NORMAL;
    if (kind != FD_KIND_NORMAL) return (ssize_t)count;
    return (ssize_t)syscall(SYS_write, fd, buf, count);
}
