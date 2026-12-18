/* A7R3A screen-only display calibration, integrated into the expanded menu.
 * Uses the VPH CCM A + 3x33 1D LUT blocks, mirrored from the verified
 * demo_a7r3a_recipe tests.  Zero Flash/Backup writes.
 *
 * Target math is the ZV-E10 "Apple P3 Tone" preset family (temp/tint/sat/
 * contrast/gamma), computed per display from the A7R3A stock LCD/EVF LUT.
 */
#include "a7r3_sys.h"
#include "a7r3_display_cal.h"
#include "a7r3_display_cal_data.h"

#define VPH_PA       0x00F3445000UL
#define VPH_LEN      4096u
static unsigned char *g_p;
static int g_fd = -1;
static volatile int g_ready, g_enabled;
static int g_preset = A7R3_DCAL_PRESET_APPLE_P3;
static int g_params[A7R3_DCAL_PARAM_COUNT] = { 10, 3, 5, 4, 4 };
static volatile int g_mode = -1;
static volatile int g_target_valid;
static volatile int g_need_apply;
static unsigned g_target_ccm[6];
static unsigned g_target_lut[2][51];
static unsigned g_last_tick;
static const unsigned g_stock_ccm[6] = { 0x02000000u, 0u, 0x02000000u, 0u, 0x200u, 1u };
static volatile unsigned g_lock;
static void dcal_lock(void) { while (__sync_lock_test_and_set(&g_lock, 1u)) a7r3_nanosleep_ms(1u); }
static void dcal_unlock(void) { __sync_lock_release(&g_lock); }
extern int pthread_create(unsigned long*, const void*, void*(*)(void*), void*) __attribute__((weak));
static void *dcal_thread(void *arg);

static double clamp01(double v) { return v < 0.0 ? 0.0 : (v > 1.0 ? 1.0 : v); }
static int round_i(double v) { return (int)(v >= 0.0 ? v + 0.5 : v - 0.5); }
static double d_exp(double x)
{
    static const double k_ln2 = 0.69314718055994530942;
    int k; double r, term, sum;
    if (x < -20.0) return 0.0;
    if (x > 20.0) x = 20.0;
    k = round_i(x / k_ln2);
    r = x - (double)k * k_ln2;
    term = 1.0; sum = 1.0;
    for (int n = 1; n <= 12; n++) { term *= r / (double)n; sum += term; }
    while (k > 0) { sum *= 2.0; k--; }
    while (k < 0) { sum *= 0.5; k++; }
    return sum;
}
static double d_ln(double x)
{
    static const double k_ln2 = 0.69314718055994530942;
    int e = 0; double u, u2, pw, sum;
    if (x <= 0.0) return -20.0;
    while (x >= 1.4142135623730951) { x *= 0.5; e++; }
    while (x < 0.7071067811865475) { x *= 2.0; e--; }
    u = (x - 1.0) / (x + 1.0); u2 = u * u; pw = u; sum = 0.0;
    for (int n = 1; n <= 15; n += 2) { sum += pw / (double)n; pw *= u2; }
    return 2.0 * sum + (double)e * k_ln2;
}
static double d_pow(double base, double e)
{
    if (base <= 0.0) return 0.0;
    if (base == 1.0 || e == 0.0) return 1.0;
    return d_exp(e * d_ln(base));
}
static int mode_of(const unsigned char *p)
{
    unsigned a = *(const unsigned *)(p + 0x100);
    unsigned b = *(const unsigned *)(p + 0x5c);
    if (a == 0x00008010u && b == 0x02ff02ffu) return 0;
    if (a == 0x0000a010u && b == 0x03bf03bfu) return 1;
    return -1;
}
static int eq_stock(const unsigned char *p, int mode)
{
    const unsigned *l = mode == 0 ? g_stock_lut_lcd : g_stock_lut_evf;
    if (mode < 0) return 0;
    for (int i = 0; i < 6; i++) if (*(volatile unsigned *)(p + 0x300 + i * 4) != g_stock_ccm[i]) return 0;
    for (int ch = 0; ch < 3; ch++) for (int i = 0; i < 17; i++)
        if (*(volatile unsigned *)(p + 0x400 + ch * 0x50 + i * 4) != l[ch * 17 + i]) return 0;
    return 1;
}
static int eq_target(const unsigned char *p, int mode)
{
    if (mode < 0) return 0;
    for (int i = 0; i < 6; i++) if (*(volatile unsigned *)(p + 0x300 + i * 4) != g_target_ccm[i]) return 0;
    for (int ch = 0; ch < 3; ch++) for (int i = 0; i < 17; i++)
        if (*(volatile unsigned *)(p + 0x400 + ch * 0x50 + i * 4) != g_target_lut[mode][ch * 17 + i]) return 0;
    return 1;
}
static unsigned pack_lut_word(unsigned a, unsigned b)
{
    return (a & 0x7ffu) | ((b & 0x7ffu) << 16);
}
static void build_targets(void)
{
    int all_zero = 1;
    for (int i = 0; i < A7R3_DCAL_PARAM_COUNT; i++) if (g_params[i] != 0) all_zero = 0;
    if (all_zero) {
        for (int i = 0; i < 6; i++) g_target_ccm[i] = g_stock_ccm[i];
        for (int mode = 0; mode < 2; mode++) {
            const unsigned *src = mode == 0 ? g_stock_lut_lcd : g_stock_lut_evf;
            for (int i = 0; i < 51; i++) g_target_lut[mode][i] = src[i];
        }
        g_target_valid = 1;
        return;
    }
    double gamma_exp = d_pow(2.0, -(double)g_params[A7R3_DCAL_PARAM_GAMMA] * 0.015);
    double ck = (double)g_params[A7R3_DCAL_PARAM_CONTRAST] * 0.035;
    for (int mode = 0; mode < 2; mode++) {
        const unsigned *stock = mode == 0 ? g_stock_lut_lcd : g_stock_lut_evf;
        for (int ch = 0; ch < 3; ch++) {
            unsigned v[33];
            for (int i = 0; i < 33; i++)
                v[i] = (stock[ch * 17 + (i >> 1)] >> ((i & 1) * 16)) & 0x7ffu;
            for (int i = 0; i < 33; i++) {
                double x = (double)v[i] / 2047.0;
                double y = d_pow(x, gamma_exp);
                if (ck >= 0.0) y += ck * 4.0 * y * (1.0 - y) * (y - 0.5);
                else { double blend = -ck / 1.575; y = y * (1.0 - blend) + 0.5 * blend; }
                y = clamp01(y);
                v[i] = (unsigned)round_i(y * 2047.0);
                if (v[i] > 2047u) v[i] = 2047u;
            }
            for (int i = 0; i < 16; i++) g_target_lut[mode][ch * 17 + i] = pack_lut_word(v[2*i], v[2*i+1]);
            g_target_lut[mode][ch * 17 + 16] = v[32];
        }
    }
    /* RGB matrix: user gains/saturation/temperature; compose on stock CCM A. */
    double temp = (double)g_params[A7R3_DCAL_PARAM_TEMP];
    double tint = (double)g_params[A7R3_DCAL_PARAM_TINT];
    double sat = 1.0 + (double)g_params[A7R3_DCAL_PARAM_SAT] * 0.025;
    double wr = 1.0 + temp * 0.011 + tint * 0.004;
    double wg = 1.0 - tint * 0.010;
    double wb = 1.0 - temp * 0.011 + tint * 0.004;
    double luma = 0.299 * wr + 0.587 * wg + 0.114 * wb;
    double corr = luma > 0.01 ? 1.0 / luma : 1.0;
    double gains[3] = { wr * corr, wg * corr, wb * corr };
    double kw[3] = { 0.299, 0.587, 0.114 };
    double user[3][3], orig[3][3], out[3][3];
    for (int r = 0; r < 3; r++) for (int c = 0; c < 3; c++)
        user[r][c] = gains[r] * ((1.0 - sat) * kw[c] + (r == c ? sat : 0.0));
    for (int i = 0; i < 9; i++) {
        unsigned u = (i == 8) ? (g_stock_ccm[4] & 0x7ffu)
                              : ((g_stock_ccm[i >> 1] >> ((i & 1) ? 0 : 16)) & 0x7ffu);
        orig[i / 3][i % 3] = (double)((int)u - ((u & 0x400u) ? 0x800 : 0)) / 512.0;
    }
    for (int r = 0; r < 3; r++) for (int c = 0; c < 3; c++) {
        out[r][c] = 0.0;
        for (int k = 0; k < 3; k++) out[r][c] += user[r][k] * orig[k][c];
    }
    for (int i = 0; i < 4; i++) {
        int a = round_i(out[(i*2)/3][(i*2)%3] * 512.0);
        int b = round_i(out[(i*2+1)/3][(i*2+1)%3] * 512.0);
        if (a < -1024) a = -1024; if (a > 1023) a = 1023;
        if (b < -1024) b = -1024; if (b > 1023) b = 1023;
        g_target_ccm[i] = (((unsigned)a & 0x7ffu) << 16) | ((unsigned)b & 0x7ffu);
    }
    {
        int a = round_i(out[2][2] * 512.0);
        if (a < -1024) a = -1024; if (a > 1023) a = 1023;
        g_target_ccm[4] = (g_stock_ccm[4] & ~0x7ffu) | ((unsigned)a & 0x7ffu); /* c8 low, c9=0 */
    }
    g_target_ccm[5] = g_stock_ccm[5];
    g_target_valid = 1;
}
static void write_target(int mode)
{
    for (int i = 0; i < 6; i++) *(volatile unsigned *)(g_p + 0x300 + i * 4) = g_target_ccm[i];
    for (int ch = 0; ch < 3; ch++) for (int i = 0; i < 17; i++)
        *(volatile unsigned *)(g_p + 0x400 + ch * 0x50 + i * 4) = g_target_lut[mode][ch * 17 + i];
}
static void write_stock(int mode)
{
    const unsigned *l = mode == 0 ? g_stock_lut_lcd : g_stock_lut_evf;
    for (int i = 0; i < 6; i++) *(volatile unsigned *)(g_p + 0x300 + i * 4) = g_stock_ccm[i];
    for (int ch = 0; ch < 3; ch++) for (int i = 0; i < 17; i++)
        *(volatile unsigned *)(g_p + 0x400 + ch * 0x50 + i * 4) = l[ch * 17 + i];
}
static void log_state(const char *tag)
{
    a7r3_log_str(tag);
    a7r3_log_hex("SDK_DCAL_MODE=", (unsigned long)(long)g_mode);
    a7r3_log_hex("SDK_DCAL_ON=", (unsigned long)g_enabled);
    a7r3_log_hex("SDK_DCAL_PRESET=", (unsigned long)g_preset);
    for (int i = 0; i < A7R3_DCAL_PARAM_COUNT; i++)
        a7r3_log_hex("SDK_DCAL_PARAM=", (unsigned long)(unsigned)(g_params[i] + 100));
    a7r3_log_hex("SDK_DCAL_EQ_STOCK=", (unsigned long)eq_stock(g_p, g_mode));
    a7r3_log_hex("SDK_DCAL_EQ_TARGET=", (unsigned long)(g_target_valid && eq_target(g_p, g_mode)));
}
static const int g_preset_params[A7R3_DCAL_PRESET_COUNT][A7R3_DCAL_PARAM_COUNT] = {
    { 0, 0, 0, 0, 0 }, { 6, 2, 0, 2, 0 }, { 10, 3, 5, 4, 4 },
    { -8, 0, 4, 6, 2 }, { 2, 0, 6, 12, 5 }, { 0, 0, -14, 2, 0 }
};
static int clamp_param(int v) { return v < A7R3_DCAL_SLIDER_MIN ? A7R3_DCAL_SLIDER_MIN : (v > A7R3_DCAL_SLIDER_MAX ? A7R3_DCAL_SLIDER_MAX : v); }

int a7r3_display_cal_install(void)
{
    if (g_ready) return 0;
    g_fd = a7r3_open("/dev/mem", A7R3_O_RDWR | A7R3_O_SYNC, 0);
    if (g_fd < 0) g_fd = a7r3_open("/dev/mem", A7R3_O_RDWR, 0);
    if (g_fd < 0) { a7r3_log_hex("SDK_DCAL_FD=", 0); return -1; }
    g_p = (unsigned char *)a7r3_mmap2(0, VPH_LEN, A7R3_PROT_READ | A7R3_PROT_WRITE, A7R3_MAP_SHARED, g_fd, VPH_PA >> 12);
    if ((long)g_p < 0 || !g_p) { a7r3_log_str("SDK_DCAL_MAP_FAIL\n"); return -1; }
    g_mode = mode_of(g_p);
    if (g_mode < 0) { a7r3_log_str("SDK_DCAL_MODE_UNKNOWN\n"); return -1; }
    g_ready = 1; g_enabled = 0; g_target_valid = 0;
    g_last_tick = a7r3_now_ms();
    a7r3_log_str("SDK_DCAL_READY\n");
    log_state("SDK_DCAL_INSTALL\n");
    {
        unsigned long tid = 0;
        int (*volatile pc)(unsigned long *, const void *, void *(*)(void *), void *) = pthread_create;
        if (pc) pc(&tid, 0, dcal_thread, 0);
        a7r3_log_hex("SDK_DCAL_THREAD=", (unsigned long)(tid != 0));
    }
    return 0;
}
void a7r3_display_cal_remove(void)
{
    dcal_lock();
    if (!g_ready) { dcal_unlock(); return; }
    g_ready = 0;                       /* stop tick before touching mapping */
    if (g_enabled && g_mode >= 0) write_stock(g_mode);
    g_need_apply = 0; g_enabled = 0;
    /* Do not munmap: the worker may have passed its ready check.  Leaving
     * this 4 KB mapping until process exit avoids an unmap race. */
    dcal_unlock();
}
int a7r3_display_cal_is_ready(void) { return g_ready; }
int a7r3_display_cal_get_enabled(void) { return g_enabled; }
void a7r3_display_cal_set_enabled(int enable)
{
    if (!g_ready) return;
    enable = enable ? 1 : 0;
    dcal_lock();
    if (enable != g_enabled) {
        g_enabled = enable;
        if (!enable) { if (g_mode >= 0) write_stock(g_mode); a7r3_log_str("SDK_DCAL_OFF\n"); log_state("SDK_DCAL_OFF_STATE\n"); }
        else { a7r3_log_str("SDK_DCAL_ON\n"); g_target_valid = 0; g_need_apply = 1; }
    }
    dcal_unlock();
}
int a7r3_display_cal_get_preset(void) { return g_preset; }
void a7r3_display_cal_set_preset(int preset)
{
    if (preset < 0 || preset >= A7R3_DCAL_PRESET_COUNT) return;
    dcal_lock();
    g_preset = preset;
    for (int i = 0; i < A7R3_DCAL_PARAM_COUNT; i++) g_params[i] = g_preset_params[preset][i];
    g_target_valid = 0; g_need_apply = 1;
    a7r3_log_hex("SDK_DCAL_SET_PRESET=", (unsigned long)preset);
    dcal_unlock();
}
int a7r3_display_cal_get_param(int param)
{
    if (param < 0 || param >= A7R3_DCAL_PARAM_COUNT) return 0;
    return g_params[param];
}
void a7r3_display_cal_set_param(int param, int val)
{
    if (param < 0 || param >= A7R3_DCAL_PARAM_COUNT) return;
    val = clamp_param(val);
    dcal_lock();
    if (g_params[param] != val) {
        g_params[param] = val; g_preset = A7R3_DCAL_PRESET_CUSTOM; g_target_valid = 0; g_need_apply = 1;
        a7r3_log_hex("SDK_DCAL_SET_PARAM=", ((unsigned long)param << 16) | (unsigned long)(val + 100));
    }
    dcal_unlock();
}
void a7r3_display_cal_reset(void)
{
    dcal_lock();
    g_preset = A7R3_DCAL_PRESET_APPLE_P3;
    for (int i = 0; i < A7R3_DCAL_PARAM_COUNT; i++) g_params[i] = g_preset_params[g_preset][i];
    g_target_valid = 0;
    if (g_enabled) { g_enabled = 0; if (g_ready && g_mode >= 0) write_stock(g_mode); }
    g_need_apply = 0;
    a7r3_log_str("SDK_DCAL_RESET\n");
    dcal_unlock();
}
int a7r3_display_cal_is_view_open(void) { return 0; }
static void *dcal_thread(void *arg)
{
    (void)arg;
    for (;;) {
        a7r3_nanosleep_ms(45u);
        a7r3_display_cal_tick();
    }
    return 0;
}
void a7r3_display_cal_tick(void)
{
    unsigned now;
    int m;
    if (!g_ready || !g_p) return;
    now = a7r3_now_ms();
    if ((unsigned)(now - g_last_tick) < 50u) return;
    g_last_tick = now;
    dcal_lock();
    if (!g_ready) { dcal_unlock(); return; }
    m = mode_of(g_p);
    if (m != g_mode) {
        int old = g_mode; g_mode = m;
        g_need_apply = g_enabled ? 1 : 0;
        a7r3_log_hex("SDK_DCAL_MODE_FROM=", (unsigned long)(long)old);
        log_state("SDK_DCAL_MODE_CHANGE\n");
    }
    if (g_enabled && g_mode >= 0) {
        if (!g_target_valid) build_targets();
        if (g_need_apply || (eq_stock(g_p, g_mode) && !eq_target(g_p, g_mode))) {
            write_target(g_mode);
            g_need_apply = 0;
            a7r3_log_hex("SDK_DCAL_APPLY_MODE=", (unsigned long)g_mode);
            log_state("SDK_DCAL_APPLY\n");
        }
    }
    dcal_unlock();
}
