#ifndef A7R3_DISPLAY_CAL_H
#define A7R3_DISPLAY_CAL_H

#define A7R3_DCAL_PRESET_CUSTOM    0
#define A7R3_DCAL_PRESET_D65       1
#define A7R3_DCAL_PRESET_APPLE_P3  2
#define A7R3_DCAL_PRESET_COOL      3
#define A7R3_DCAL_PRESET_OUTDOOR   4
#define A7R3_DCAL_PRESET_LOW_SAT   5
#define A7R3_DCAL_PRESET_COUNT     6

#define A7R3_DCAL_PARAM_TEMP       0
#define A7R3_DCAL_PARAM_TINT       1
#define A7R3_DCAL_PARAM_SAT        2
#define A7R3_DCAL_PARAM_CONTRAST   3
#define A7R3_DCAL_PARAM_GAMMA      4
#define A7R3_DCAL_PARAM_COUNT      5

#define A7R3_DCAL_SLIDER_MIN     (-30)
#define A7R3_DCAL_SLIDER_MAX      30
#define A7R3_DCAL_SLIDER_STEPS   61

int  a7r3_display_cal_install(void);
void a7r3_display_cal_remove(void);
int  a7r3_display_cal_is_ready(void);
int  a7r3_display_cal_get_enabled(void);
void a7r3_display_cal_set_enabled(int enable);
int  a7r3_display_cal_get_preset(void);
void a7r3_display_cal_set_preset(int preset);
int  a7r3_display_cal_get_param(int param);
void a7r3_display_cal_set_param(int param, int val);
void a7r3_display_cal_reset(void);
void a7r3_display_cal_tick(void);
int  a7r3_display_cal_is_view_open(void);

#endif /* A7R3_DISPLAY_CAL_H */
