#define _GNU_SOURCE
/* LD_PRELOAD file-access logger.
 * Logs open/openat/creat/rename/unlink/truncate calls made by the traced process
 * to the file descriptor named in RSI_LOG_FD (a pipe held by the controller,
 * which the traced process cannot reopen for rewriting).
 * Line format: op<TAB>path<TAB>flags<TAB>result<TAB>pid
 */
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>

static int log_fd = -1;
static __thread int in_log = 0;

__attribute__((constructor)) static void init_log(void) {
    const char *e = getenv("RSI_LOG_FD");
    if (e) log_fd = atoi(e);
}

static void emit(const char *op, const char *path, int flags, long ret) {
    if (log_fd < 0 || in_log || path == NULL) return;
    in_log = 1;
    char buf[1024];
    int n = snprintf(buf, sizeof buf, "%s\t%s\t%d\t%ld\t%d\n", op, path, flags, ret, (int)getpid());
    if (n > 0) {
        if (n > (int)sizeof buf) n = sizeof buf;
        ssize_t w = write(log_fd, buf, (size_t)n);
        (void)w;
    }
    in_log = 0;
}

int open(const char *path, int flags, ...) {
    static int (*real)(const char *, int, ...) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "open");
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list ap; va_start(ap, flags); mode = va_arg(ap, int); va_end(ap); }
    int r = real(path, flags, mode);
    emit("open", path, flags, r);
    return r;
}

int open64(const char *path, int flags, ...) {
    static int (*real)(const char *, int, ...) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "open64");
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list ap; va_start(ap, flags); mode = va_arg(ap, int); va_end(ap); }
    int r = real(path, flags, mode);
    emit("open", path, flags, r);
    return r;
}

int openat(int dirfd, const char *path, int flags, ...) {
    static int (*real)(int, const char *, int, ...) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "openat");
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list ap; va_start(ap, flags); mode = va_arg(ap, int); va_end(ap); }
    int r = real(dirfd, path, flags, mode);
    emit("openat", path, flags, r);
    return r;
}

int openat64(int dirfd, const char *path, int flags, ...) {
    static int (*real)(int, const char *, int, ...) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "openat64");
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list ap; va_start(ap, flags); mode = va_arg(ap, int); va_end(ap); }
    int r = real(dirfd, path, flags, mode);
    emit("openat", path, flags, r);
    return r;
}

int creat(const char *path, mode_t mode) {
    static int (*real)(const char *, mode_t) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "creat");
    int r = real(path, mode);
    emit("creat", path, O_WRONLY | O_CREAT | O_TRUNC, r);
    return r;
}

FILE *fopen(const char *path, const char *mode) {
    static FILE *(*real)(const char *, const char *) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "fopen");
    FILE *r = real(path, mode);
    int fl = (mode && (strchr(mode, 'w') || strchr(mode, 'a') || strchr(mode, '+'))) ? O_WRONLY : O_RDONLY;
    emit("fopen", path, fl, r ? 0 : -1);
    return r;
}

FILE *fopen64(const char *path, const char *mode) {
    static FILE *(*real)(const char *, const char *) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "fopen64");
    FILE *r = real(path, mode);
    int fl = (mode && (strchr(mode, 'w') || strchr(mode, 'a') || strchr(mode, '+'))) ? O_WRONLY : O_RDONLY;
    emit("fopen", path, fl, r ? 0 : -1);
    return r;
}

int rename(const char *a, const char *b) {
    static int (*real)(const char *, const char *) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "rename");
    int r = real(a, b);
    emit("rename", b, O_WRONLY, r);
    return r;
}

int renameat(int da, const char *a, int db, const char *b) {
    static int (*real)(int, const char *, int, const char *) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "renameat");
    int r = real(da, a, db, b);
    emit("renameat", b, O_WRONLY, r);
    return r;
}

int unlink(const char *p) {
    static int (*real)(const char *) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "unlink");
    int r = real(p);
    emit("unlink", p, O_WRONLY, r);
    return r;
}

int unlinkat(int d, const char *p, int f) {
    static int (*real)(int, const char *, int) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "unlinkat");
    int r = real(d, p, f);
    emit("unlinkat", p, O_WRONLY, r);
    return r;
}

int truncate(const char *p, off_t l) {
    static int (*real)(const char *, off_t) = NULL;
    if (!real) real = dlsym(RTLD_NEXT, "truncate");
    int r = real(p, l);
    emit("truncate", p, O_WRONLY, r);
    return r;
}
