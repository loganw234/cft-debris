/* n_run.c - cft-debris DEBRIS-N: the program's driver with each segment's run split into calls of at most C lanes and a
 * device handle renewed after a slow call. DEBRIS-J's tests/j_run.c, copied, with the two additions of DEBRIS-N's
 * design (studies/DEBRIS-N-plan.md, "The driver is DEBRIS-J's, with two additions") and rate mode's calls file.
 *
 * cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-N, 2026-11-30, as a copy of
 * tests/j_run.c (DEBRIS-J's, cft-debris's own, MIT; itself DEBRIS-I's tests/i_run.c with four additions, from DEBRIS-D's
 * studies/debris-d/tools/seqrun.c and DEBRIS-G's tests/m1g.c, all cft-debris's own, MIT).
 *
 *   n_run run  --image IMG.cftp --runs RUNS.bin --init INIT.bin --lanes N --depth D --out PREFIX [options]
 *   n_run rate --image IMG.cftp --runs RUNS.bin --init INIT.bin --lanes N --depth D --out PREFIX [options]
 *   n_run load --image IMG.cftp [--image IMG2.cftp ...] --depth D --out PREFIX [--artifact A] [--expect-device NAME]
 *
 * j_run.c's own options, as it defines them: --artifact A, --expect-device NAME, --seg-steps S, --keep-every N,
 * --warmup-lanes W, --abort-ms M. DEBRIS-N's: --chunk C, --reopen-slow F, --reopen-every K (a test option), and
 * --median-ref-ms R (the guard).
 *
 * WHAT DIFFERS FROM j_run.c (j_run.c's header lists its own differences from i_run.c, (1) to (4), which stand; each
 * further change in this copy is one of these, and everything else is j_run.c's, line for line):
 *  (5) --chunk C (default 0: none). Each segment's cft_program_run_ex is split into calls of at most C lanes, in lane
 *      order: lanes [0, C), [C, 2C), ..., the last call taking the rest. Each call takes its own slice of every per-lane
 *      buffer: a (esz bytes a lane), scratch_in and scratch_out (n_scratch x esz a lane: cft.h, "LANE-MAJOR and dense"),
 *      deposits (max_deposits x esz a lane: cft.h, "Deposit i,d lands at index i * max_deposits + d"), counts (4 bytes a
 *      lane) and the lane flags (1 byte a lane); the bank is every call's whole bank. The segment's flags and bus are
 *      the OR of its calls' (cft.h: over the lanes a run owns, flags_out and bus_out are ORs of the lanes' bytes). Every
 *      call is a call: counted in "calls", timed, and held to --abort-ms. Without --chunk a segment is one call of all N
 *      lanes: j_run's call, argument for argument.
 *  (6) --reopen-slow F (default 0: none) and --reopen-every K (a test option; default 0: none). After a segment's call
 *      that takes more than F times the median of the process's first 16 timed calls (the mean of the 8th and 9th
 *      smallest; so no reopen follows a call before the 16th timed call, and the median stays the first 16's), or after
 *      every K-th segment call, the driver frees the program, closes the device, opens it again (the same artifact and
 *      depth; its stderr captured into PREFIX.open.<j>.txt for reopen j; its device line held to --expect-device and
 *      compared with the first open's, and its caps with the first's), loads the image again (its info held to the
 *      first load's) and makes the warm-up call again (the first W lanes, as at the start, discarded) before its next
 *      call. No reopen follows the run's last call. The free, close, open, load and warm-up all fall between the calls
 *      around them, so their time is inside the timed region's wall time. The warm-up after a reopen is a call: counted
 *      in "calls" (not in "timed_calls"), and held to --abort-ms like every call after the process's first.
 *  (7) the calls file, PREFIX.calls.tsv: in mode rate it is kept in memory and written after TIMED_DONE, with the
 *      records; in mode run it is written at the end. One row a call (kind "call"), a warm-up ("warmup") and a reopen
 *      ("reopen"), in the order they happened, with times in ns on the driver's monotonic clock (now_ns: CLOCK_MONOTONIC
 *      on Linux, QueryPerformanceCounter on Windows). Its columns are in its header lines. In mode run with --chunk or a
 *      reopen option, each segment's line also gives "calls K call_max_ns M" (call_ns is then the calls' sum) and each
 *      reopen prints a "reopen ..." line; with neither option every stdout line is j_run's.
 *  (8) a call over --abort-ms inside a split segment stops the driver at once: the segment's later calls are not made,
 *      its state is not carried and its record is not written (a "partial ..." line in mode run says so), while every
 *      mark of its finished calls is written. Without --chunk a segment is one call, so this never arises.
 *  (9) a stop at a reopen: a device whose name is not --expect-device's stops the driver with exit 5; an open, load or
 *      warm-up that fails, or a load whose info differs from the first's, with exit 2; a warm-up over --abort-ms with
 *      exit 6. Each stop comes after the timed region is closed and the records so far are written, with the provenance
 *      marked ABORTED and the reason.
 *  (10) --median-ref-ms R (default 0: none), the guard of --reopen-slow (the lead's ruling, 2026-11-30, before any card
 *      data): when the median of the process's first 16 timed calls is set, if it exceeds 1.3 x R ms the driver stops,
 *      exit 7, as the abort rule stops it (the timed region closed, the records so far written, the provenance ABORTED
 *      with both times). A chunk halved before the median is set would make every call about 1.9 times a full one, the
 *      median would take that value, and --reopen-slow would never fire; this stops such a run instead.
 *  Beside these, the program's name in its own messages is n_run; the first stdout line, the provenance and the REPORT
 *  lines add the options, the reopens and the calls file (REPORT lines after j_run's, never in place of one).
 *
 * RUNS.bin, INIT.bin, PREFIX.seg.bin, PREFIX.marks.bin, PREFIX.open.txt and PREFIX.prov.txt are j_run's (its header):
 * RUNS.bin (tests/i_vals.py writes it; little-endian): "DBIR", u32 version 1, u32 esz, u32 n_consts, u32 n_scratch
 * (the lane's state and lane params), u32 n_state, u32 nruns, u32 n_shared, then n_shared u32 scratch slots (the lane
 * params every lane shares: the run's data); then each run: u32 nseg, u32 t_slot, esz bytes (t's encoding at the run's
 * start), n_consts x esz bytes (the run's whole bank), n_shared x esz bytes (the shared lane params' values).
 * INIT.bin: N lanes x n_scratch x esz bytes, each lane's state and lane params at the first run's start (the lane's own
 * values, bc among them, are kept from it and rewritten at every run's start).
 * At each run's start the driver writes every lane param of every lane - the shared ones from the run, the lane's own
 * from INIT - whether or not its value changed; then it requires each lane's t to equal the run's start, bit for bit.
 * Each segment is one cft_program_run_ex (the image's REPEAT count is the segment's steps), or with --chunk one call a
 * slice of lanes.
 * Written: PREFIX.seg.bin (per kept segment: u32 run, u32 seg, then N x n_state x esz state bytes, then N lane bytes),
 *          PREFIX.marks.bin (per marked lane-segment: u32 run, u32 seg, u32 lane, then the lane's n_scratch x esz
 *          scratch at the segment's start - the boundary state before the mark - then its n_state x esz state after),
 *          PREFIX.open.txt (the first open's stderr), PREFIX.open.<j>.txt (reopen j's), PREFIX.calls.tsv (above),
 *          PREFIX.prov.txt (the provenance), and on stdout one line a segment in mode run:
 *          "seg <run> <seg> flags 0x.. bus 0x.. call_ns <ns> [calls <k> call_max_ns <ns>] marked <k> [lanes <i> ...]".
 * Lane byte (R23): [4:0] the IEEE flags, [5] deposit overflow, [6] strict range, [7] the mark.
 * Mode rate: the same runs, with the timed region between the release byte 'G' and TIMED_DONE, then REPORT lines; its
 * per-segment file and its calls file are written after the timed region (the states and the calls are kept in memory).
 */
#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <windows.h>
#define J_DUP _dup
#define J_DUP2 _dup2
#define J_CLOSE _close
#define J_FILENO _fileno
#else
#include <sched.h>
#include <time.h>
#include <unistd.h>
#define J_DUP dup
#define J_DUP2 dup2
#define J_CLOSE close
#define J_FILENO fileno
#endif
#include "cft.h"

static void die(const char *what) { fprintf(stderr, "n_run: %s\n", what); exit(2); }
static void die_st(const char *what, cft_status st)
{
    fprintf(stderr, "n_run: %s: %s (%d): %s\n", what, cft_strerror(st), (int)st, cft_last_error());
    exit(2);
}
static uint8_t *slurp(const char *path, size_t *len)
{
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(2); }
    fseek(f, 0, SEEK_END);
    long L = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *b = (uint8_t *)malloc(L > 0 ? (size_t)L : 1);
    if (!b) die("out of memory");
    if (L > 0 && fread(b, 1, (size_t)L, f) != (size_t)L) die("short read");
    fclose(f);
    *len = (size_t)L;
    return b;
}
static const char *opt(int argc, char **argv, const char *o, const char *def)
{
    for (int i = 1; i + 1 < argc; i++)
        if (!strcmp(argv[i], o)) return argv[i + 1];
    return def;
}
static const char *need(int argc, char **argv, const char *o)
{
    const char *v = opt(argc, argv, o, NULL);
    if (!v) { fprintf(stderr, "n_run: %s is required\n", o); exit(2); }
    return v;
}
static uint32_t rd32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }

/* ------------------------------------------------------------------ SHA-256 (DEBRIS-G's m1g.c's) */
typedef struct { uint32_t h[8]; uint64_t len; unsigned char buf[64]; size_t nb; } Sha;
static const uint32_t SK[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
    0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
    0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
#define ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))
static void sha_block(Sha *s, const unsigned char *p)
{
    uint32_t w[64], a, b, c, d, e, f, g, h;
    for (int i = 0; i < 16; i++)
        w[i] = ((uint32_t)p[4 * i] << 24) | ((uint32_t)p[4 * i + 1] << 16) | ((uint32_t)p[4 * i + 2] << 8) | p[4 * i + 3];
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = ROR(w[i - 15], 7) ^ ROR(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = ROR(w[i - 2], 17) ^ ROR(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    a = s->h[0]; b = s->h[1]; c = s->h[2]; d = s->h[3]; e = s->h[4]; f = s->h[5]; g = s->h[6]; h = s->h[7];
    for (int i = 0; i < 64; i++) {
        uint32_t S1 = ROR(e, 6) ^ ROR(e, 11) ^ ROR(e, 25), ch = (e & f) ^ (~e & g);
        uint32_t t1 = h + S1 + ch + SK[i] + w[i];
        uint32_t S0 = ROR(a, 2) ^ ROR(a, 13) ^ ROR(a, 22), mj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t t2 = S0 + mj;
        h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
    }
    s->h[0] += a; s->h[1] += b; s->h[2] += c; s->h[3] += d; s->h[4] += e; s->h[5] += f; s->h[6] += g; s->h[7] += h;
}
static void sha_init(Sha *s)
{
    static const uint32_t iv[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    memcpy(s->h, iv, sizeof iv);
    s->len = 0;
    s->nb = 0;
}
static void sha_add(Sha *s, const void *data, size_t n)
{
    const unsigned char *p = (const unsigned char *)data;
    s->len += n;
    while (n) {
        size_t k = 64 - s->nb < n ? 64 - s->nb : n;
        memcpy(s->buf + s->nb, p, k);
        s->nb += k; p += k; n -= k;
        if (s->nb == 64) { sha_block(s, s->buf); s->nb = 0; }
    }
}
static void sha_end(Sha *s, char out[65])
{
    uint64_t bits = s->len * 8;
    unsigned char pad = 0x80, z = 0, lb[8];
    sha_add(s, &pad, 1);
    while (s->nb != 56) sha_add(s, &z, 1);
    for (int i = 0; i < 8; i++) lb[i] = (unsigned char)(bits >> (56 - 8 * i));
    sha_add(s, lb, 8);
    for (int i = 0; i < 8; i++) snprintf(out + 8 * i, 9, "%08x", s->h[i]);
}
static void sha_mem(const void *p, size_t n, char out[65])
{
    Sha s;
    sha_init(&s);
    sha_add(&s, p, n);
    sha_end(&s, out);
}

/* (3) an output, hashed and counted as it is written */
typedef struct { FILE *f; Sha h; uint64_t bytes; } Out;
static void out_open(Out *o, const char *path)
{
    o->f = fopen(path, "wb");
    if (!o->f) { perror(path); die("cannot write the outputs"); }
    sha_init(&o->h);
    o->bytes = 0;
}
static void out_w(Out *o, const void *p, size_t n)
{
    if (n && fwrite(p, 1, n, o->f) != n) die("a write to an output failed");
    sha_add(&o->h, p, n);
    o->bytes += n;
}
static void out_close(Out *o, char hex[65])
{
    if (fflush(o->f) || ferror(o->f) || fclose(o->f)) die("an output could not be closed");
    o->f = NULL;
    sha_end(&o->h, hex);
}
/* (7) a line of text to an output */
static void out_s(Out *o, const char *s) { out_w(o, s, strlen(s)); }

/* ------------------------------------------------------------------ clocks (m1g.c's) */
static int64_t now_ns(void)
{
#ifdef _WIN32
    LARGE_INTEGER c, f;
    QueryPerformanceCounter(&c);
    QueryPerformanceFrequency(&f);
    int64_t sec = c.QuadPart / f.QuadPart, rem = c.QuadPart % f.QuadPart;
    return sec * 1000000000LL + rem * 1000000000LL / f.QuadPart;
#else
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (int64_t)t.tv_sec * 1000000000LL + t.tv_nsec;
#endif
}
static int64_t cpu_ns(void)
{
#ifdef _WIN32
    ULONG64 c = 0;
    QueryProcessCycleTime(GetCurrentProcess(), &c);
    return (int64_t)((double)c / 2.5);
#else
    struct timespec t;
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t)) abort();
    return (int64_t)t.tv_sec * 1000000000LL + t.tv_nsec;
#endif
}
static int which_cpu(void)
{
#ifdef __linux__
    return sched_getcpu();
#else
    return -1;
#endif
}
static void affinity_str(char *b, size_t n)
{
#ifdef __linux__
    cpu_set_t s;
    size_t o = 0;
    b[0] = 0;
    if (sched_getaffinity(0, sizeof s, &s)) { snprintf(b, n, "error"); return; }
    for (int i = 0; i < CPU_SETSIZE; i++)
        if (CPU_ISSET(i, &s)) o += (size_t)snprintf(b + o, n - o, "%s%d", o ? "," : "", i);
#else
    snprintf(b, n, "NA");
#endif
}
static int read_byte(int *eof)
{
    unsigned char b = 0;
#ifdef _WIN32
    int r = _read(0, &b, 1);
#else
    ssize_t r = read(0, &b, 1);
#endif
    *eof = (r != 1);
    return r == 1 ? (int)b : -1;
}

/* ------------------------------------------------------------------ (2) the device's identity */
static char g_open_txt[8192];   /* what the open wrote on stderr */
static char g_line[2048];       /* the "cft hip: <artifact> = ..." line, or "" */
static char g_name[256];        /* the device's name from that line, or "" */
static cft_caps g_caps;

/* Open the device with stderr captured into the file at cap_path (j_run: PREFIX.open.txt; (6) a reopen's
 * PREFIX.open.<j>.txt); copy it to the real stderr; find the device's line. */
static cft_status open_captured(const char *artifact, unsigned depth, const char *cap_path, cft_device **dev)
{
    FILE *cap = fopen(cap_path, "w+b");
    if (!cap) { perror(cap_path); die("cannot write the open's capture"); }
    fflush(stderr);
    int saved = J_DUP(2);
    if (saved < 0 || J_DUP2(J_FILENO(cap), 2) < 0) die("cannot capture stderr around the open");
    cft_open_args oa;
    memset(&oa, 0, sizeof oa);
    oa.struct_size = sizeof oa;
    oa.artifact = artifact;
    oa.scratch_depth = depth;
    cft_status st = cft_open_ex(&oa, dev);
    fflush(stderr);
    if (J_DUP2(saved, 2) < 0) die("cannot restore stderr after the open");
    J_CLOSE(saved);
    fflush(cap);
    long L = ftell(cap);
    if (L < 0) L = 0;
    if ((size_t)L >= sizeof g_open_txt) L = (long)sizeof g_open_txt - 1;
    rewind(cap);
    size_t got = fread(g_open_txt, 1, (size_t)L, cap);
    g_open_txt[got] = 0;
    fclose(cap);
    fputs(g_open_txt, stderr);
    fflush(stderr);
    g_line[0] = 0;
    g_name[0] = 0;
    if (artifact) {
        char head[300];
        snprintf(head, sizeof head, "cft hip: %s = ", artifact);
        const char *p = g_open_txt;
        while (p && *p) {
            const char *e = strchr(p, '\n');
            size_t n = e ? (size_t)(e - p) : strlen(p);
            if (n > strlen(head) && !strncmp(p, head, strlen(head))) {
                size_t k = n < sizeof g_line - 1 ? n : sizeof g_line - 1;
                memcpy(g_line, p, k);
                g_line[k] = 0;
                if (k && g_line[k - 1] == '\r') g_line[k - 1] = 0;
                const char *nm = g_line + strlen(head), *par = strstr(nm, " (");
                size_t m = par ? (size_t)(par - nm) : strlen(nm);
                if (m >= sizeof g_name) m = sizeof g_name - 1;
                memcpy(g_name, nm, m);
                g_name[m] = 0;
                break;
            }
            p = e ? e + 1 : NULL;
        }
    }
    return st;
}

/* After the open: the device line, the check against --expect-device (before any image loads), the caps. */
static void device_lines(cft_device *dev, const char *expect)
{
    printf("device %s\n", g_line[0] ? g_line : "none");
    fflush(stdout);
    if (expect && strcmp(g_name, expect)) {
        fprintf(stderr, "n_run: the device is \"%s\", not the expected \"%s\": stopped before any image loads\n",
                g_line[0] ? g_name : "(no device line: CFT_HIP_INFO=1 unset, or not a GPU handle)", expect);
        printf("DEVICE MISMATCH expected \"%s\" got \"%s\"\n", expect, g_name);
        fflush(stdout);
        exit(5);
    }
    memset(&g_caps, 0, sizeof g_caps);
    g_caps.struct_size = sizeof g_caps;
    cft_status st = cft_get_caps(dev, &g_caps);
    if (st != CFT_OK) die_st("cft_get_caps", st);
    printf("caps backend %s seq_features 0x%x max_scratch %u abi %u\n", g_caps.backend, g_caps.seq_features,
           g_caps.max_scratch, g_caps.abi_version);
    fflush(stdout);
}

static void prov_head(FILE *p, const char *mode, const char *artifact, unsigned depth)
{
    fprintf(p, "n_run provenance 1\nmode %s\nbuild_id %s\nartifact %s\ndevice %s\n", mode, cft_build_id(),
            artifact ? artifact : "none (the software executor)", g_line[0] ? g_line : "none");
    fprintf(p, "caps backend %s seq_features 0x%x max_scratch %u abi %u\ndepth %u\n", g_caps.backend,
            g_caps.seq_features, g_caps.max_scratch, g_caps.abi_version, depth);
}

static int mode_load(int argc, char **argv)
{
    const char *prefix = need(argc, argv, "--out"), *artifact = opt(argc, argv, "--artifact", NULL);
    const unsigned depth = (unsigned)strtoul(need(argc, argv, "--depth"), NULL, 10);
    cft_device *dev = NULL;
    char cpath[1024];
    snprintf(cpath, sizeof cpath, "%s.open.txt", prefix);
    cft_status st = open_captured(artifact, depth, cpath, &dev);
    if (st != CFT_OK) die_st("cft_open_ex", st);
    printf("n_run load build_id %s depth %u\n", cft_build_id(), depth);
    device_lines(dev, opt(argc, argv, "--expect-device", NULL));
    char path[1024];
    snprintf(path, sizeof path, "%s.prov.txt", prefix);
    FILE *pv = fopen(path, "wb");
    if (!pv) die("cannot write the provenance");
    prov_head(pv, "load", artifact, depth);
    int refused = 0, nimg = 0;
    for (int i = 1; i + 1 < argc; i++) {
        if (strcmp(argv[i], "--image")) continue;
        size_t len;
        uint8_t *img = slurp(argv[i + 1], &len);
        char sha[65];
        sha_mem(img, len, sha);
        cft_program *prog = NULL;
        st = cft_program_load(dev, img, len, &prog);
        nimg++;
        if (st != CFT_OK) {
            refused++;
            printf("load %s sha256 %s status %s (%d): %s\n", argv[i + 1], sha, cft_strerror(st), (int)st, cft_last_error());
            fprintf(pv, "load %s sha256 %s status %d\n", argv[i + 1], sha, (int)st);
        } else {
            cft_program_info info;
            memset(&info, 0, sizeof info);
            info.struct_size = sizeof info;
            st = cft_program_get_info(prog, &info);
            if (st != CFT_OK) die_st("cft_program_get_info", st);
            printf("load %s sha256 %s status CFT_OK insns %u consts %u scratch_in %u scratch_out %u scratch_used %u "
                   "esz %u\n", argv[i + 1], sha, info.n_insns, info.n_consts, info.n_scratch_in, info.n_scratch_out,
                   info.scratch_used, (unsigned)cft_format_size(info.format));
            fprintf(pv, "load %s sha256 %s status 0\n", argv[i + 1], sha);
            cft_program_free(prog);
        }
        fflush(stdout);
        free(img);
    }
    fprintf(pv, "images %d refused %d\nstatus DONE\n", nimg, refused);
    if (fclose(pv)) die("the provenance could not be closed");
    printf("REPORT images %d\nREPORT refused %d\nDONE\n", nimg, refused);
    fflush(stdout);
    cft_close(dev);
    return refused ? 3 : (nimg ? 0 : 2);
}

/* ------------------------------------------------------------------ (3)(6) the warm-up call */
typedef struct {
    const uint8_t *init, *R;
    size_t off0, esz, ncon, nsh, nruns, lane_b, warm;
    const uint32_t *shslot;
    uint32_t max_deposits;
} Warm;

/* j_run's warm-up, made a function so that a reopen can make it again: one segment of the first W lanes of INIT at the
 * first run's values written as at a run's start; its output discarded. Its status is returned; its start and wall
 * time (ns) and its flags and bus through the pointers. */
static cft_status warmup_call(cft_program *prog, const Warm *w, int64_t *t0_out, int64_t *ns_out, uint32_t *flags_out,
                              uint32_t *bus_out)
{
    const size_t warm = w->warm, esz = w->esz;
    const uint8_t *rr = w->R + w->off0;
    const uint8_t *bank0 = rr + 8 + esz, *shv0 = rr + 8 + esz + w->ncon * esz;
    const size_t wb = warm * w->lane_b;
    uint8_t *wcur = (uint8_t *)malloc(wb), *wout = (uint8_t *)calloc(wb, 1), *wlf = (uint8_t *)calloc(warm, 1);
    uint8_t *wA = (uint8_t *)calloc(warm * esz, 1);
    uint8_t *wdep = (uint8_t *)calloc(warm * (size_t)w->max_deposits * esz + 1, 1);
    uint32_t *wcnt = (uint32_t *)calloc(warm, sizeof(uint32_t));
    if (!wcur || !wout || !wlf || !wA || !wdep || !wcnt || !w->nruns) die("the warm-up: out of memory, or no run");
    memcpy(wcur, w->init, wb);
    for (size_t l = 0; l < warm; l++)
        for (size_t i = 0; i < w->nsh; i++) memcpy(wcur + l * w->lane_b + (size_t)w->shslot[i] * esz, shv0 + i * esz, esz);
    uint32_t wflags = 0, wbus = 0;
    cft_run_args wa;
    memset(&wa, 0, sizeof wa);
    wa.struct_size = sizeof wa;
    wa.a = wA;
    wa.n = warm;
    wa.bank = bank0;
    wa.bank_bytes = w->ncon * esz;
    wa.scratch_in = wcur;
    wa.scratch_in_bytes = wb;
    wa.scratch_out = wout;
    wa.scratch_out_bytes = wb;
    wa.deposits = wdep;
    wa.counts = wcnt;
    wa.flags_out = &wflags;
    wa.bus_out = &wbus;
    wa.lane_flags = wlf;
    wa.lane_flags_bytes = warm;
    int64_t t0 = now_ns();
    cft_status st = cft_program_run_ex(prog, &wa);
    *ns_out = now_ns() - t0;
    *t0_out = t0;
    *flags_out = wflags;
    *bus_out = wbus;
    free(wcur); free(wout); free(wlf); free(wA); free(wdep); free(wcnt);
    return st;
}

/* ------------------------------------------------------------------ (7) the calls file's rows, kept in memory */
typedef struct {
    char kind;                      /* 'c' a segment's call, 'w' a warm-up, 'r' a reopen */
    unsigned long k;                /* c, w: the call's number in the process (as "calls" counts); r: the reopen's */
    unsigned long handle;           /* the handle the call ran on: 0 the first open's, j reopen j's */
    long run, seg, part;            /* c: the call's run, segment and part (from 1); r: the triggering call's */
    unsigned long long first, lanes;
    int64_t t0, ns;                 /* start and wall time; r: the reopen's start and its whole time */
    int reopen_after;               /* c: 1 if a reopen followed this call */
    char trigger;                   /* r: 's' slow, 'e' every */
    unsigned long after_call;       /* r: the triggering call's number */
    int64_t median, close_ns, open_ns, load_ns, warm_ns;
    int same_line, same_caps;
} Row;
static Row *g_rows;
static size_t g_nrows, g_caprows;
static Row *row_new(char kind)
{
    if (g_nrows == g_caprows) {
        g_caprows = g_caprows ? 2 * g_caprows : 4096;
        g_rows = (Row *)realloc(g_rows, g_caprows * sizeof(Row));
        if (!g_rows) die("out of memory (the calls file's rows)");
    }
    Row *r = &g_rows[g_nrows++];
    memset(r, 0, sizeof *r);
    r->kind = kind;
    r->run = r->seg = r->part = -1;
    return r;
}
static const char *calls_header =
    "# n_run calls file 1 (DEBRIS-N's tests/n_run.c): one row a call, a warm-up and a reopen, in the order they happened; "
    "times in ns on the driver's monotonic clock; '-' where a column does not apply\n"
    "# call:   k the call's number in the process; handle 0 the first open's, j reopen j's; run, seg, part (from 1); "
    "first lane; lanes; t0_ns start; ns wall time; reopen_after 1 if a reopen followed\n"
    "# warmup: k the call's number; handle; first lane 0; lanes W; t0_ns; ns\n"
    "# reopen: k the reopen's number j (its handle); run, seg, part of the call that triggered it; t0_ns its start; ns "
    "its whole time; trigger slow or every; after_call; median_ns (the first 16 timed calls'); close_ns (free and close); "
    "open_ns; load_ns; warmup_ns; same_line and same_caps 1 if the device line and caps equal the first open's\n"
    "kind\tk\thandle\trun\tseg\tpart\tfirst\tlanes\tt0_ns\tns\treopen_after\ttrigger\tafter_call\tmedian_ns\tclose_ns\t"
    "open_ns\tload_ns\twarmup_ns\tsame_line\tsame_caps\n";
static void row_text(const Row *r, char *b, size_t n)
{
    if (r->kind == 'c')
        snprintf(b, n, "call\t%lu\t%lu\t%ld\t%ld\t%ld\t%llu\t%llu\t%lld\t%lld\t%d\t-\t-\t-\t-\t-\t-\t-\t-\t-\n", r->k,
                 r->handle, r->run, r->seg, r->part, r->first, r->lanes, (long long)r->t0, (long long)r->ns,
                 r->reopen_after);
    else if (r->kind == 'w')
        snprintf(b, n, "warmup\t%lu\t%lu\t-\t-\t-\t%llu\t%llu\t%lld\t%lld\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\n", r->k, r->handle,
                 r->first, r->lanes, (long long)r->t0, (long long)r->ns);
    else
        snprintf(b, n, "reopen\t%lu\t%lu\t%ld\t%ld\t%ld\t-\t-\t%lld\t%lld\t-\t%s\t%lu\t%lld\t%lld\t%lld\t%lld\t%lld\t%d\t%d\n",
                 r->k, r->handle, r->run, r->seg, r->part, (long long)r->t0, (long long)r->ns,
                 r->trigger == 's' ? "slow" : "every", r->after_call, (long long)r->median, (long long)r->close_ns,
                 (long long)r->open_ns, (long long)r->load_ns, (long long)r->warm_ns, r->same_line, r->same_caps);
}

static int cmp_i64(const void *a, const void *b)
{
    int64_t x = *(const int64_t *)a, y = *(const int64_t *)b;
    return x < y ? -1 : (x > y ? 1 : 0);
}

int main(int argc, char **argv)
{
    if (argc >= 2 && !strcmp(argv[1], "load"))
        return mode_load(argc, argv);
    if (argc < 2 || (strcmp(argv[1], "run") && strcmp(argv[1], "rate")))
        die("usage: n_run run|rate --image IMG --runs RUNS --init INIT --lanes N --depth D --out PREFIX [--artifact A] "
            "[--expect-device NAME] [--seg-steps S] [--keep-every N] [--warmup-lanes W] [--abort-ms M] [--chunk C] "
            "[--reopen-slow F] [--reopen-every K]; "
            "n_run load --image IMG [--image IMG ...] --depth D --out PREFIX [--artifact A] [--expect-device NAME]");
    const int rate = !strcmp(argv[1], "rate");
#ifdef _WIN32
    _setmode(0, _O_BINARY);
#endif
    const char *img_path = need(argc, argv, "--image"), *runs_path = need(argc, argv, "--runs"),
               *init_path = need(argc, argv, "--init"), *prefix = need(argc, argv, "--out");
    const size_t n = (size_t)strtoul(need(argc, argv, "--lanes"), NULL, 10);
    const unsigned depth = (unsigned)strtoul(need(argc, argv, "--depth"), NULL, 10);
    const char *artifact = opt(argc, argv, "--artifact", NULL), *expect = opt(argc, argv, "--expect-device", NULL),
               *seg_steps = opt(argc, argv, "--seg-steps", "unstated");
    const unsigned long keep_every = strtoul(opt(argc, argv, "--keep-every", "1"), NULL, 10);
    const size_t warm = (size_t)strtoul(opt(argc, argv, "--warmup-lanes", "0"), NULL, 10);
    const double abort_ms = strtod(opt(argc, argv, "--abort-ms", "0"), NULL);
    /* (5)(6) DEBRIS-N's options */
    const size_t chunk = (size_t)strtoul(opt(argc, argv, "--chunk", "0"), NULL, 10);
    const double reopen_slow = strtod(opt(argc, argv, "--reopen-slow", "0"), NULL);
    const unsigned long reopen_every = strtoul(opt(argc, argv, "--reopen-every", "0"), NULL, 10);
    const double median_ref_ms = strtod(opt(argc, argv, "--median-ref-ms", "0"), NULL);   /* (10) the guard */
    const double MEDIAN_FACTOR = 1.3;
    const int opts_on = chunk > 0 || reopen_slow > 0 || reopen_every > 0;
    if (keep_every < 1) die("--keep-every is at least 1");
    if (warm > n) die("--warmup-lanes is at most --lanes");
    if (reopen_slow < 0) die("--reopen-slow is at least 0");
    size_t img_bytes, runs_bytes, init_bytes;
    uint8_t *img = slurp(img_path, &img_bytes);
    uint8_t *R = slurp(runs_path, &runs_bytes);
    uint8_t *init = slurp(init_path, &init_bytes);
    char sha_img[65], sha_runs[65], sha_init_[65];
    sha_mem(img, img_bytes, sha_img);
    sha_mem(R, runs_bytes, sha_runs);
    sha_mem(init, init_bytes, sha_init_);
    if (runs_bytes < 32 || memcmp(R, "DBIR", 4) || rd32(R + 4) != 1) die("runs file: not DBIR version 1");
    const size_t esz = rd32(R + 8), ncon = rd32(R + 12), nscr = rd32(R + 16), nst = rd32(R + 20), nruns = rd32(R + 24),
                 nsh = rd32(R + 28);
    if (runs_bytes < 32 + 4 * nsh) die("runs file: short header");
    uint32_t *shslot = (uint32_t *)malloc((nsh ? nsh : 1) * 4);
    for (size_t i = 0; i < nsh; i++) {
        shslot[i] = rd32(R + 32 + 4 * i);
        if (shslot[i] < nst || shslot[i] >= nscr) die("runs file: a shared slot outside the lane params");
    }
    const size_t run_rec = 8 + esz + ncon * esz + nsh * esz;
    size_t off0 = 32 + 4 * nsh;
    if (runs_bytes != off0 + nruns * run_rec) die("runs file: its length is not its header's");
    if (init_bytes != n * nscr * esz) die("init file: not lanes x n_scratch x esz bytes");
    /* which lane-param slots are the lane's own (kept from INIT) */
    unsigned char *shared = (unsigned char *)calloc(nscr, 1);
    for (size_t i = 0; i < nsh; i++) shared[shslot[i]] = 1;

    cft_device *dev = NULL;
    char path[1024];
    snprintf(path, sizeof path, "%s.open.txt", prefix);
    cft_status st = open_captured(artifact, depth, path, &dev);
    if (st != CFT_OK) die_st("cft_open_ex", st);
    printf("n_run %s build_id %s depth %u artifact %s seg_steps %s keep_every %lu warmup_lanes %lu abort_ms %g chunk %lu "
           "reopen_slow %g reopen_every %lu median_ref_ms %g\n",
           argv[1], cft_build_id(), depth, artifact ? artifact : "none", seg_steps, keep_every, (unsigned long)warm,
           abort_ms, (unsigned long)chunk, reopen_slow, reopen_every, median_ref_ms);
    device_lines(dev, expect);
    /* (6) the first open's identity, which every reopen is held to and the provenance names */
    char first_line[sizeof g_line], first_name[sizeof g_name], sha_open0[65];
    memcpy(first_line, g_line, sizeof g_line);
    memcpy(first_name, g_name, sizeof g_name);
    const cft_caps first_caps = g_caps;
    sha_mem(g_open_txt, strlen(g_open_txt), sha_open0);
    const unsigned long open0_bytes = (unsigned long)strlen(g_open_txt);
    cft_program *prog = NULL;
    st = cft_program_load(dev, img, img_bytes, &prog);
    if (st != CFT_OK) die_st("cft_program_load", st);
    cft_program_info info;
    memset(&info, 0, sizeof info);
    info.struct_size = sizeof info;
    st = cft_program_get_info(prog, &info);
    if (st != CFT_OK) die_st("cft_program_get_info", st);
    if (cft_format_size(info.format) != esz) die("the image's format is not the runs file's");
    if (info.n_consts != ncon) die("the image's bank size is not the runs file's");
    if (info.n_scratch_in != nscr || info.n_scratch_out != nscr) die("the image's scratch is not the runs file's");
    printf("image %s sha256 %s insns %u consts %u scratch_in %u scratch_out %u scratch_used %u esz %u\n", img_path, sha_img,
           info.n_insns, info.n_consts, info.n_scratch_in, info.n_scratch_out, info.scratch_used, (unsigned)esz);
    printf("runs %s sha256 %s nruns %lu shared %lu\ninit %s sha256 %s lanes %lu\n", runs_path, sha_runs, (unsigned long)nruns,
           (unsigned long)nsh, init_path, sha_init_, (unsigned long)n);
    fflush(stdout);

    const size_t lane_b = nscr * esz, all_b = n * lane_b;
    uint8_t *cur = (uint8_t *)malloc(all_b ? all_b : 1), *out = (uint8_t *)calloc(all_b ? all_b : 1, 1);
    uint8_t *A = (uint8_t *)calloc(n ? n * esz : 1, 1);
    size_t dep_bytes = n * (size_t)info.max_deposits * esz;
    uint8_t *dep = (uint8_t *)calloc(dep_bytes ? dep_bytes : 1, 1);
    uint32_t *counts = (uint32_t *)calloc(n ? n : 1, sizeof(uint32_t));
    uint8_t *lf = (uint8_t *)calloc(n ? n : 1, 1);
    uint8_t *acc = (uint8_t *)calloc(n ? n : 1, 1); /* (4) the lane bytes since the run's last record */
    if (!cur || !out || !A || !dep || !counts || !lf || !acc) die("out of memory");
    memcpy(cur, init, all_b);
    size_t nseg_all = 0;
    for (size_t r = 0; r < nruns; r++) nseg_all += rd32(R + off0 + r * run_rec);
    /* the per-segment records, kept in memory (written at the end in mode rate, as they come in mode run) */
    const size_t segrec = 8 + n * nst * esz + n;
    uint8_t *segs = rate ? (uint8_t *)malloc(nseg_all * segrec + 1) : NULL;
    Out fs, fm;
    memset(&fs, 0, sizeof fs);
    snprintf(path, sizeof path, "%s.seg.bin", prefix);
    if (!rate) out_open(&fs, path);
    snprintf(path, sizeof path, "%s.marks.bin", prefix);
    out_open(&fm, path);
    if (rate && !segs) die("cannot write the outputs");
    uint8_t *pre = (uint8_t *)malloc(all_b ? all_b : 1);
    unsigned long marks_total = 0;
    uint32_t flags_all = 0;

    /* (3) the calls' clock: the process's first call is the warm-up's, or the first segment's */
    unsigned long calls = 0, timed_calls = 0, records = 0;
    int64_t warm_ns = -1, timed_start = 0, timed_end = 0, call_max = 0, call_min = 0;
    int aborted = 0;                /* (8)(9) the stop's exit code: 6 the abort rule, 5 a device, 2 a reopen's failure */
    char abort_txt[512] = "";
    const Warm W = {init, R, off0, esz, ncon, nsh, nruns, lane_b, warm, shslot, info.max_deposits};
    unsigned long handle = 0;       /* (6) 0 the first open's handle, j reopen j's */
    if (warm) {
        int64_t wt0 = 0;
        uint32_t wflags = 0, wbus = 0;
        st = warmup_call(prog, &W, &wt0, &warm_ns, &wflags, &wbus);
        if (st != CFT_OK) die_st("cft_program_run_ex (the warm-up)", st);
        calls++;
        Row *rw = row_new('w');
        rw->k = calls; rw->handle = 0; rw->first = 0; rw->lanes = warm; rw->t0 = wt0; rw->ns = warm_ns;
        printf("warmup lanes %lu call_ns %lld flags 0x%x bus 0x%x (discarded)\n", (unsigned long)warm, (long long)warm_ns,
               wflags, wbus);
        fflush(stdout);
    }

    /* (6) the median of the first 16 timed calls, and the reopens' account */
    int64_t first16[16] = {0};
    double median16 = 0;
    int median_ok = 0, median_stop = 0;
    unsigned long seg_calls = 0, reopens = 0, reopens_slow = 0, reopens_every = 0, line_mismatch = 0, caps_mismatch = 0;
    int64_t reopen_ns_total = 0, reopen_warm_max = 0;
    char **reopen_lines = NULL;     /* each reopen's device line where it differs from the first's, else NULL */

    int64_t t_start = 0, c_start = 0, c_ready = 0;
    int cpu_start = -1;
    char affin_ready[256], affin_start[256], affin_end[256];
    if (rate) {
        affinity_str(affin_ready, sizeof affin_ready);
        printf("READY\n");
        fflush(stdout);
        c_ready = cpu_ns();
        int eof = 0;
        int b = read_byte(&eof);
        t_start = now_ns();
        c_start = cpu_ns();
        cpu_start = which_cpu();
        affinity_str(affin_start, sizeof affin_start);
        if (eof || b != 'G') die("the release byte was not 'G'");
    }
    size_t segk = 0;
    unsigned long timed_segments = 0, partial_segments = 0;
    const size_t C = chunk ? chunk : (n ? n : 1);   /* (5) lanes a call: all N without --chunk */
    const unsigned long parts_per_seg = n ? (unsigned long)((n + C - 1) / C) : 1;
    for (size_t r = 0; r < nruns && !aborted; r++) {
        const uint8_t *rr = R + off0 + r * run_rec;
        const uint32_t nseg = rd32(rr), tslot = rd32(rr + 4);
        const uint8_t *tenc = rr + 8, *bank = rr + 8 + esz, *shv = rr + 8 + esz + ncon * esz;
        for (size_t l = 0; l < n; l++) {
            uint8_t *ln = cur + l * lane_b;
            const uint8_t *iv = init + l * lane_b;
            for (size_t j = nst; j < nscr; j++)
                if (!shared[j]) memcpy(ln + j * esz, iv + j * esz, esz);
            for (size_t i = 0; i < nsh; i++) memcpy(ln + (size_t)shslot[i] * esz, shv + i * esz, esz);
            if (tslot != 0xffffffffu && memcmp(ln + (size_t)tslot * esz, tenc, esz)) {
                fprintf(stderr, "n_run: run %lu lane %lu: t is not the run's start\n", (unsigned long)r, (unsigned long)l);
                exit(4);
            }
        }
        memset(acc, 0, n);
        for (uint32_t s = 1; s <= nseg; s++) {
            uint32_t flags = 0, bus = 0;
            memcpy(pre, cur, all_b);
            /* (5) the segment's calls, in lane order; without --chunk one call of all N lanes (j_run's) */
            int64_t seg_sum = 0, seg_max = 0;
            unsigned long parts = 0;
            int seg_timed = 1, partial = 0;
            size_t off = 0;
            do {
                const size_t k = (n - off < C) ? n - off : C;
                uint32_t cflags = 0, cbus = 0;
                cft_run_args ra;
                memset(&ra, 0, sizeof ra);
                ra.struct_size = sizeof ra;
                ra.a = A + off * esz;
                ra.n = k;
                ra.bank = bank;
                ra.bank_bytes = ncon * esz;
                ra.scratch_in = cur + off * lane_b;
                ra.scratch_in_bytes = k * lane_b;
                ra.scratch_out = out + off * lane_b;
                ra.scratch_out_bytes = k * lane_b;
                ra.deposits = dep + off * (size_t)info.max_deposits * esz;
                ra.counts = counts + off;
                ra.flags_out = &cflags;
                ra.bus_out = &cbus;
                ra.lane_flags = lf + off;
                ra.lane_flags_bytes = k;
                const int64_t c0 = now_ns();
                st = cft_program_run_ex(prog, &ra);
                const int64_t c1 = now_ns(), cns = c1 - c0;
                if (st != CFT_OK) die_st("cft_program_run_ex", st);
                calls++;
                seg_calls++;
                parts++;
                flags |= cflags;
                bus |= cbus;
                seg_sum += cns;
                if (cns > seg_max) seg_max = cns;
                if (calls >= 2) {
                    if (!timed_calls) {
                        timed_start = c0;
                        call_max = call_min = cns;
                    }
                    timed_calls++;
                    timed_end = c1;
                    if (cns > call_max) call_max = cns;
                    if (cns < call_min) call_min = cns;
                    if (abort_ms > 0 && (double)cns > abort_ms * 1e6) {
                        aborted = 6;
                        snprintf(abort_txt, sizeof abort_txt, "call %lu (run %lu segment %u part %lu, lanes %lu to %lu) "
                                 "took %.1f ms, over %g ms", calls, (unsigned long)r, s, parts, (unsigned long)off,
                                 (unsigned long)(off + k - 1), cns / 1e6, abort_ms);
                    }
                    /* (6) the median of the first 16 timed calls */
                    if (timed_calls <= 16) first16[timed_calls - 1] = cns;
                    if (timed_calls == 16) {
                        int64_t v[16];
                        memcpy(v, first16, sizeof v);
                        qsort(v, 16, sizeof v[0], cmp_i64);
                        median16 = 0.5 * ((double)v[7] + (double)v[8]);
                        median_ok = 1;
                        /* (10) the guard: a median past 1.3 x the reference stops the run */
                        if (!aborted && median_ref_ms > 0 && median16 > MEDIAN_FACTOR * median_ref_ms * 1e6) {
                            aborted = 7;
                            median_stop = 1;
                            snprintf(abort_txt, sizeof abort_txt, "the median of the first 16 timed calls, %.3f ms (call %lu), "
                                     "exceeds %.1f x the reference %g ms = %.3f ms", median16 / 1e6, calls, MEDIAN_FACTOR,
                                     median_ref_ms, MEDIAN_FACTOR * median_ref_ms);
                        }
                    }
                } else {
                    seg_timed = 0;
                }
                off += k;
                Row *rc = row_new('c');
                rc->k = calls; rc->handle = handle; rc->run = (long)r; rc->seg = (long)s; rc->part = (long)parts;
                rc->first = (unsigned long long)(off - k); rc->lanes = (unsigned long long)k; rc->t0 = c0; rc->ns = cns;
                if (aborted) {
                    partial = off < n;
                    break;
                }
                /* (6) a reopen after this call: never after the run's last call */
                const int last_call = off >= n && s == nseg && r + 1 == nruns;
                char trig = 0;
                if (!last_call) {
                    if (reopen_slow > 0 && median_ok && calls >= 2 && (double)cns > reopen_slow * median16)
                        trig = 's';
                    else if (reopen_every && seg_calls % reopen_every == 0)
                        trig = 'e';
                }
                if (trig) {
                    g_rows[g_nrows - 1].reopen_after = 1;
                    const int64_t t_r0 = now_ns();
                    reopens++;
                    if (trig == 's') reopens_slow++; else reopens_every++;
                    handle = reopens;
                    /* the reopen's row is reserved here, before its warm-up's, and filled at its end */
                    const size_t ri = g_nrows;
                    (void)row_new('r');
                    Row rr_;
                    memset(&rr_, 0, sizeof rr_);
                    rr_.kind = 'r'; rr_.k = reopens; rr_.handle = reopens; rr_.run = (long)r; rr_.seg = (long)s;
                    rr_.part = (long)parts; rr_.t0 = t_r0; rr_.trigger = trig; rr_.after_call = calls;
                    rr_.median = median_ok ? (int64_t)median16 : -1;
                    rr_.warm_ns = -1;
                    cft_program_free(prog);
                    prog = NULL;
                    cft_close(dev);
                    dev = NULL;
                    const int64_t t_r1 = now_ns();
                    rr_.close_ns = t_r1 - t_r0;
                    char cpath[1024];
                    snprintf(cpath, sizeof cpath, "%s.open.%lu.txt", prefix, reopens);
                    st = open_captured(artifact, depth, cpath, &dev);
                    const int64_t t_r2 = now_ns();
                    rr_.open_ns = t_r2 - t_r1;
                    reopen_lines = (char **)realloc(reopen_lines, reopens * sizeof(char *));
                    if (!reopen_lines) die("out of memory (the reopens' lines)");
                    reopen_lines[reopens - 1] = NULL;
                    if (st != CFT_OK) {
                        dev = NULL;
                        aborted = 2;
                        snprintf(abort_txt, sizeof abort_txt, "reopen %lu: cft_open_ex: %s (%d): %s", reopens,
                                 cft_strerror(st), (int)st, cft_last_error());
                    } else {
                        rr_.same_line = !strcmp(g_line, first_line);
                        if (!rr_.same_line) {
                            line_mismatch++;
                            reopen_lines[reopens - 1] = (char *)malloc(strlen(g_line) + 1);
                            if (!reopen_lines[reopens - 1]) die("out of memory (a reopen's line)");
                            strcpy(reopen_lines[reopens - 1], g_line);
                        }
                        if (expect && strcmp(g_name, expect)) {
                            aborted = 5;
                            snprintf(abort_txt, sizeof abort_txt, "reopen %lu: the device is \"%s\", not the expected "
                                     "\"%s\"", reopens, g_line[0] ? g_name : "(no device line)", expect);
                        }
                        cft_caps cp;
                        memset(&cp, 0, sizeof cp);
                        cp.struct_size = sizeof cp;
                        rr_.same_caps = cft_get_caps(dev, &cp) == CFT_OK && !strcmp(cp.backend, first_caps.backend) &&
                                        cp.seq_features == first_caps.seq_features &&
                                        cp.max_scratch == first_caps.max_scratch && cp.abi_version == first_caps.abi_version;
                        if (!rr_.same_caps) caps_mismatch++;
                    }
                    /* the first open's identity stays the one the provenance names */
                    memcpy(g_line, first_line, sizeof g_line);
                    memcpy(g_name, first_name, sizeof g_name);
                    g_caps = first_caps;
                    if (!aborted) {
                        st = cft_program_load(dev, img, img_bytes, &prog);
                        if (st != CFT_OK) prog = NULL;
                        cft_program_info info2;
                        memset(&info2, 0, sizeof info2);
                        info2.struct_size = sizeof info2;
                        if (st == CFT_OK) st = cft_program_get_info(prog, &info2);
                        if (st != CFT_OK) {
                            aborted = 2;
                            snprintf(abort_txt, sizeof abort_txt, "reopen %lu: the load: %s (%d): %s", reopens,
                                     cft_strerror(st), (int)st, cft_last_error());
                        } else if (info2.format != info.format || info2.n_consts != info.n_consts ||
                                   info2.n_scratch_in != info.n_scratch_in || info2.n_scratch_out != info.n_scratch_out ||
                                   info2.max_deposits != info.max_deposits || info2.n_insns != info.n_insns) {
                            aborted = 2;
                            snprintf(abort_txt, sizeof abort_txt, "reopen %lu: the image's info differs from the first "
                                     "load's", reopens);
                        }
                    }
                    const int64_t t_r3 = now_ns();
                    rr_.load_ns = t_r3 - t_r2;
                    if (!aborted && warm) {
                        int64_t wt0 = 0, wns = 0;
                        uint32_t wflags = 0, wbus = 0;
                        st = warmup_call(prog, &W, &wt0, &wns, &wflags, &wbus);
                        calls++;
                        Row *rw = row_new('w');
                        rw->k = calls; rw->handle = handle; rw->first = 0; rw->lanes = warm; rw->t0 = wt0; rw->ns = wns;
                        rr_.warm_ns = wns;
                        if (wns > reopen_warm_max) reopen_warm_max = wns;
                        if (st != CFT_OK) {
                            aborted = 2;
                            snprintf(abort_txt, sizeof abort_txt, "reopen %lu: the warm-up: %s (%d): %s", reopens,
                                     cft_strerror(st), (int)st, cft_last_error());
                        } else if (abort_ms > 0 && (double)wns > abort_ms * 1e6) {
                            aborted = 6;
                            snprintf(abort_txt, sizeof abort_txt, "reopen %lu's warm-up (call %lu) took %.1f ms, over %g ms",
                                     reopens, calls, wns / 1e6, abort_ms);
                        }
                    }
                    rr_.ns = now_ns() - t_r0;
                    reopen_ns_total += rr_.ns;
                    g_rows[ri] = rr_;
                    if (!rate) {
                        printf("reopen %lu after call %lu (run %lu segment %u part %lu) trigger %s median16_ns %lld "
                               "close_ns %lld open_ns %lld load_ns %lld warmup_ns %lld device %s caps %s%s%s\n", reopens,
                               rr_.after_call, (unsigned long)r, s, parts, trig == 's' ? "slow" : "every",
                               (long long)rr_.median, (long long)rr_.close_ns, (long long)rr_.open_ns,
                               (long long)rr_.load_ns, (long long)rr_.warm_ns, rr_.same_line ? "same" : "DIFFERENT",
                               rr_.same_caps ? "same" : "DIFFERENT", aborted ? " STOP " : "", aborted ? abort_txt : "");
                        fflush(stdout);
                    }
                    if (aborted) {
                        partial = off < n;
                        break;
                    }
                }
            } while (off < n);
            /* the lanes whose calls ran in this segment: all N, or (8) the finished calls' of a partial one */
            const size_t done = partial ? off : n;
            flags_all |= flags;
            unsigned marked = 0;
            for (size_t l = 0; l < done; l++)
                if (lf[l] & 0x80) {
                    marked++;
                    uint32_t h3[3] = {(uint32_t)r, s, (uint32_t)l};
                    out_w(&fm, h3, 12);
                    out_w(&fm, pre + l * lane_b, lane_b);
                    out_w(&fm, out + l * lane_b, nst * esz);
                }
            marks_total += marked;
            if (partial) {
                partial_segments++;
                if (!rate) {
                    printf("partial %lu %u calls %lu of %lu flags 0x%x bus 0x%x call_ns %lld marked %u", (unsigned long)r,
                           s, parts, parts_per_seg, flags, bus, (long long)seg_sum, marked);
                    if (marked) {
                        printf(" lanes");
                        for (size_t l = 0; l < done; l++)
                            if (lf[l] & 0x80) printf(" %lu", (unsigned long)l);
                    }
                    printf("\n");
                }
                break;
            }
            for (size_t l = 0; l < n; l++) acc[l] |= lf[l];
            const int keep = (s % keep_every == 0) || s == nseg;
            uint32_t h2[2] = {(uint32_t)r, s};
            if (keep) {
                uint8_t *rec = rate ? segs + records * segrec : NULL;
                if (rate) {
                    memcpy(rec, h2, 8);
                    for (size_t l = 0; l < n; l++) memcpy(rec + 8 + l * nst * esz, out + l * lane_b, nst * esz);
                    memcpy(rec + 8 + n * nst * esz, acc, n);
                } else {
                    out_w(&fs, h2, 8);
                    for (size_t l = 0; l < n; l++) out_w(&fs, out + l * lane_b, nst * esz);
                    out_w(&fs, acc, n);
                }
                records++;
                memset(acc, 0, n);
            }
            if (!rate) {
                if (opts_on)
                    printf("seg %lu %u flags 0x%x bus 0x%x call_ns %lld calls %lu call_max_ns %lld marked %u",
                           (unsigned long)r, s, flags, bus, (long long)seg_sum, parts, (long long)seg_max, marked);
                else
                    printf("seg %lu %u flags 0x%x bus 0x%x call_ns %lld marked %u", (unsigned long)r, s, flags, bus,
                           (long long)seg_sum, marked);
                if (marked) {
                    printf(" lanes");
                    for (size_t l = 0; l < n; l++)
                        if (lf[l] & 0x80) printf(" %lu", (unsigned long)l);
                }
                printf("\n");
            }
            segk++;
            if (seg_timed) timed_segments++;
            memcpy(cur, out, all_b); /* the whole lane is carried: state and lane params */
            if (aborted) break;
        }
    }
    int64_t t_end = 0, c_end = 0;
    int cpu_end = -1;
    char sha_seg[65] = "", sha_marks[65] = "", sha_calls[65] = "";
    if (rate) {
        t_end = now_ns();
        c_end = cpu_ns();
        cpu_end = which_cpu();
        affinity_str(affin_end, sizeof affin_end);
        printf("TIMED_DONE\n");
        fflush(stdout);
        int eof2 = 0;
        (void)read_byte(&eof2);
        snprintf(path, sizeof path, "%s.seg.bin", prefix);
        out_open(&fs, path);
        out_w(&fs, segs, records * segrec);
    }
    out_close(&fs, sha_seg);
    out_close(&fm, sha_marks);
    /* (7) the calls file */
    Out fc;
    snprintf(path, sizeof path, "%s.calls.tsv", prefix);
    out_open(&fc, path);
    out_s(&fc, calls_header);
    for (size_t i = 0; i < g_nrows; i++) {
        char line[512];
        row_text(&g_rows[i], line, sizeof line);
        out_s(&fc, line);
    }
    out_close(&fc, sha_calls);
    /* the final states, lane by lane */
    char sha_final[65];
    {
        Sha s;
        sha_init(&s);
        for (size_t l = 0; l < n; l++) sha_add(&s, cur + l * lane_b, nst * esz);
        sha_end(&s, sha_final);
    }
    printf("REPORT segments %lu\nREPORT marks %lu\nREPORT flags 0x%x\nREPORT final_states_sha256 %s\n",
           (unsigned long)segk, marks_total, flags_all, sha_final);
    printf("REPORT records %lu\nREPORT calls %lu\nREPORT timed_calls %lu\nREPORT timed_start_ns %lld\n"
           "REPORT timed_end_ns %lld\nREPORT call_max_ns %lld\nREPORT call_min_ns %lld\nREPORT warmup_ns %lld\n",
           records, calls, timed_calls, (long long)timed_start, (long long)timed_end, (long long)call_max,
           (long long)call_min, (long long)warm_ns);
    printf("REPORT seg_sha256 %s\nREPORT marks_sha256 %s\n", sha_seg, sha_marks);
    if (rate) {
        unsigned long steps = 0;
        /* steps a segment: the image's REPEAT count, from the info (the runs file gives segments only) */
        steps = (unsigned long)segk; /* segments; the harness multiplies by the image's steps a segment */
        printf("REPORT lanes %lu\nREPORT segments_done %lu\n", (unsigned long)n, steps);
        printf("REPORT t_start_ns %lld\nREPORT t_end_ns %lld\n", (long long)t_start, (long long)t_end);
        printf("REPORT cpu_ready_ns %lld\nREPORT cpu_start_ns %lld\nREPORT cpu_end_ns %lld\n", (long long)c_ready,
               (long long)c_start, (long long)c_end);
        printf("REPORT cpu_at_start %d\nREPORT cpu_at_end %d\n", cpu_start, cpu_end);
        printf("REPORT affinity_ready %s\nREPORT affinity_start %s\nREPORT affinity_end %s\n", affin_ready, affin_start,
               affin_end);
    }
    /* (5)(6)(7) DEBRIS-N's REPORT lines, after j_run's */
    printf("REPORT chunk %lu\nREPORT parts_a_segment %lu\nREPORT reopen_slow %g\nREPORT reopen_every %lu\n",
           (unsigned long)chunk, parts_per_seg, reopen_slow, reopen_every);
    printf("REPORT timed_segments %lu\nREPORT partial_segments %lu\nREPORT median16_ns %lld\n", timed_segments,
           partial_segments, median_ok ? (long long)median16 : -1LL);
    printf("REPORT median_ref_ms %g\nREPORT median_limit_ms %g\nREPORT median_stop %d\n", median_ref_ms,
           median_ref_ms > 0 ? MEDIAN_FACTOR * median_ref_ms : 0.0, median_stop);
    printf("REPORT reopens %lu\nREPORT reopens_slow %lu\nREPORT reopens_every %lu\nREPORT reopen_ns_total %lld\n"
           "REPORT reopen_warmup_max_ns %lld\nREPORT reopen_line_mismatches %lu\nREPORT reopen_caps_mismatches %lu\n",
           reopens, reopens_slow, reopens_every, (long long)reopen_ns_total, (long long)reopen_warm_max, line_mismatch,
           caps_mismatch);
    printf("REPORT calls_rows %lu\nREPORT calls_sha256 %s\n", (unsigned long)g_nrows, sha_calls);
    for (unsigned long j = 0; j < reopens; j++)
        if (reopen_lines[j]) printf("reopen %lu device %s\n", j + 1, reopen_lines[j]);
    /* (3) the provenance */
    snprintf(path, sizeof path, "%s.prov.txt", prefix);
    FILE *pv = fopen(path, "wb");
    if (!pv) die("cannot write the provenance");
    prov_head(pv, argv[1], artifact, depth);
    fprintf(pv, "seg_steps %s\nkeep_every %lu\nwarmup_lanes %lu\nabort_ms %g\n", seg_steps, keep_every,
            (unsigned long)warm, abort_ms);
    fprintf(pv, "chunk %lu\nreopen_slow %g\nreopen_every %lu\nmedian_ref_ms %g median_factor %g\n", (unsigned long)chunk,
            reopen_slow, reopen_every, median_ref_ms, MEDIAN_FACTOR);
    fprintf(pv, "image %s sha256 %s insns %u consts %u scratch_in %u scratch_out %u scratch_used %u esz %u\n", img_path,
            sha_img, info.n_insns, info.n_consts, info.n_scratch_in, info.n_scratch_out, info.scratch_used,
            (unsigned)esz);
    fprintf(pv, "runs %s sha256 %s nruns %lu shared %lu\ninit %s sha256 %s lanes %lu\n", runs_path, sha_runs,
            (unsigned long)nruns, (unsigned long)nsh, init_path, sha_init_, (unsigned long)n);
    fprintf(pv, "out %s.seg.bin sha256 %s bytes %llu\nout %s.marks.bin sha256 %s bytes %llu\n", prefix, sha_seg,
            (unsigned long long)fs.bytes, prefix, sha_marks, (unsigned long long)fm.bytes);
    fprintf(pv, "out %s.open.txt sha256 %s bytes %lu\n", prefix, sha_open0, open0_bytes);
    for (unsigned long j = 1; j <= reopens; j++) {
        char cpath[1024], hx[65];
        snprintf(cpath, sizeof cpath, "%s.open.%lu.txt", prefix, j);
        size_t len = 0;
        FILE *f = fopen(cpath, "rb");
        if (f) {
            fclose(f);
            uint8_t *b = slurp(cpath, &len);
            sha_mem(b, len, hx);
            free(b);
            fprintf(pv, "out %s sha256 %s bytes %lu\n", cpath, hx, (unsigned long)len);
        } else {
            fprintf(pv, "out %s missing\n", cpath);
        }
    }
    fprintf(pv, "out %s.calls.tsv sha256 %s bytes %llu\n", prefix, sha_calls, (unsigned long long)fc.bytes);
    fprintf(pv, "segments %lu records %lu marks %lu flags 0x%x calls %lu timed_calls %lu\nfinal_states_sha256 %s\n",
            (unsigned long)segk, records, marks_total, flags_all, calls, timed_calls, sha_final);
    fprintf(pv, "timed_start_ns %lld timed_end_ns %lld call_max_ns %lld call_min_ns %lld warmup_ns %lld\n",
            (long long)timed_start, (long long)timed_end, (long long)call_max, (long long)call_min, (long long)warm_ns);
    fprintf(pv, "timed_segments %lu partial_segments %lu median16_ns %lld median_stop %d\n", timed_segments,
            partial_segments, median_ok ? (long long)median16 : -1LL, median_stop);
    fprintf(pv, "reopens %lu slow %lu every %lu reopen_ns_total %lld reopen_warmup_max_ns %lld line_mismatches %lu "
            "caps_mismatches %lu\n", reopens, reopens_slow, reopens_every, (long long)reopen_ns_total,
            (long long)reopen_warm_max, line_mismatch, caps_mismatch);
    for (unsigned long j = 0; j < reopens; j++)
        if (reopen_lines[j]) fprintf(pv, "reopen %lu device %s\n", j + 1, reopen_lines[j]);
    if (aborted)
        fprintf(pv, "status ABORTED %s\n", abort_txt);
    else
        fprintf(pv, "status DONE\n");
    if (fclose(pv)) die("the provenance could not be closed");
    if (aborted) {
        printf("ABORT %s\n", abort_txt);
        fflush(stdout);
        fprintf(stderr, "n_run: ABORT %s\n", abort_txt);
        if (prog) cft_program_free(prog);
        if (dev) cft_close(dev);
        return aborted;
    }
    printf("DONE\n");
    fflush(stdout);
    cft_program_free(prog);
    cft_close(dev);
    return 0;
}
