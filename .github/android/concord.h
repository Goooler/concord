#ifndef CONCORD_ANDROID_H
#define CONCORD_ANDROID_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Callbacks may run on any core thread. Keep context alive until release, if provided. */
typedef void (*ConcordRelease)(void *context);
typedef struct ConcordPlatformHost {
    void *context;
    bool (*protect)(void *context, int32_t fd);
    /* Addresses are NUL-terminated host:port strings. Return -1 for an unknown owner. */
    int32_t (*resolve_uid)(void *context, int32_t protocol, const char *source, const char *target);
    /* Return the UTF-8 byte count, 0 if unknown, or the required capacity to retry. */
    size_t (*resolve_package)(void *context, int32_t uid, uint8_t *buffer, size_t capacity);
    ConcordRelease release;
} ConcordPlatformHost;

/* Called once per process. The optional thread hook and its context live for the process. */
int32_t concord_start(void (*on_thread_start)(void *context), void *context);
/* Copies the host. Pass NULL to clear it. Both functions return 0 on success. */
int32_t concord_set_platform_host(const ConcordPlatformHost *host);

/* The message is borrowed for this call only. Return false to end the session. */
typedef bool (*ConcordDeliver)(void *context, const uint8_t *data, size_t len);
/* Returns 0 on failure. The optional release callback also runs on failure. */
uint64_t concord_open_callback(ConcordDeliver deliver, void *context, ConcordRelease release);
/* Returns 0 when the session is gone. */
int32_t concord_send(uint64_t session, const uint8_t *data, size_t len);
void concord_close(uint64_t session);
/* Transfers ownership even on failure (handle 0). Pass the handle to tun.start. */
uint64_t concord_adopt_fd(int32_t fd);

int32_t concord_init_dart_api(const void *data);
uint64_t concord_open(int64_t port);

#ifdef __cplusplus
}
#endif
#endif
