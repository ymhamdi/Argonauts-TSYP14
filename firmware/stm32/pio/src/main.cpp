/*
 * ARGONAUTS STM32 node firmware: the Arduino (STM32duino) platform layer.
 *
 * All decisions are in the portable, host-tested C, compiled unchanged:
 *   control.c   modes (boot_safe / remote / local_fallback), interlocks, local_fallback thermostat
 *   node_app.c  sensor values -> v4 telemetry frame; setpoint frames -> acks (docs/uart.md)
 *   sensors.c   DS18B20 scratchpad, flowmeter pulses -> L/min, debounce
 *   status_led.c, relay_window.c (node 1 LEDs, node 2 Peltier relay)
 * This file only moves bytes and drives pins:
 *   USART1 PA9 TX / PA10 RX, 115200 8N1   the ESP32 (one telemetry frame per second, setpoints in)
 *   USART2 (ST-Link virtual COM), 115200  boot log + one status line per second
 *   1-Wire PA0 (A0)                        DS18B20 (probes.cpp, non-blocking)
 *   PB3 (D3)                               flowmeter pulses (interrupt)
 *   L298N: IN1 PB5 (D4), IN2 PB4 (D5), ENA PB10 (D6) PWM 1 kHz   the pump
 *   node 1 with NODE1_PUMP_RELAY 1 (env node1_relay): the pump on a relay, IN on PB5 (D4), on/off
 *   node 1: I2C1 PB8/PB9 (D15/D14): BME280 (ambient), 16x2 LCD (PCF8574), MPU6050 (optional);
 *           PA1 (A1) leak sensor (SAFE); PA8 (D7) "chauffe" LED = heater duty; LEDs PA6 / PB0 / PA4
 *   node 2: PA6 Peltier relay (10 s on/off window)
 *   IWDG 2 s: the loop never blocks, a hang resets the board into boot_safe
 * With nothing connected (no probe, no ESP32) the board boots and stays in boot_safe:
 * heater 0 (not fitted anyway), Peltier relay off, pump PWM 30 % (duty_boot_safe 0.3).
 * Built with -DARGO_PUMP_ARMED=0 (env node1_pump_off: no water in the loop yet), the pump is held
 * stopped whatever the controller asks, and the frames report pump duty 0 (node_app.pump_held).
 * NODE1_PUMP_RELAY 1: the relay is off in boot_safe, in SAFE and while T_top is unknown (no probe,
 * no twin), see board_config_node1.h; the leak sensor is sampled every 50 ms and SAFE cuts at once.
 */
#include <Arduino.h>
#include <IWatchdog.h>
#include <Wire.h>
#include <math.h>

#include "board_config.h"
#include "control.h"
#include "i2c_devices.h"
#include "node_app.h"
#include "pins.h"
#include "probes.h"
#include "relay_window.h"
#include "sensors.h"
#include "status_led.h"
#include "uart_proto.h"

#if ARGO_NODE == 1
#include "board_config_node1.h"
#define NODE_NAME "node 1 (site1, ESP32 esp32-01)"
#elif ARGO_NODE == 2
#include "board_config_node2.h"
#define NODE_NAME "node 2 (site2, ESP32 esp32-02)"
#else
#error "build with -DARGO_NODE=1 or 2 (platformio.ini envs node1 / node2)"
#endif

#ifndef BOARD_NAME
#define BOARD_NAME "STM32"
#endif
#ifndef ARGO_PUMP_ARMED
#define ARGO_PUMP_ARMED 1
#endif

/* STM32duino 4.x: the concrete serial class is Uart (HardwareSerial is the abstract API base) */
static Uart EspSerial(pin_name(BOARD_STM32_UART_RX), pin_name(BOARD_STM32_UART_TX));
#define Log Serial /* USART2 = ST-Link virtual COM port on Nucleo-64 */

static node_app app;
static double probe[PROBES_MAX];
static uint32_t last_tick_ms, frames_tx;
static volatile uint32_t flow_pulses;
static uint32_t flow_seen;
static double flow_now = NAN;

static void on_flow_pulse(void) { flow_pulses++; }

/* ------------------------------------------------------------------ node 1: MPU6050, leak, LEDs */
#if ARGO_NODE == 1
static bool mpu_ok;
static uint32_t mpu_fail, vib_n, vib_last_ms;
static double vib_sum[3], vib_sq[3], vib_now = NAN;
static debounce leak_db;
static leak_filter leak_f; /* median of 5 + hysteresis (sensors.c) */
static bool leak_on;
static double leak_v = NAN; /* the median: logs and LCD */
static bme280_reading amb = {NAN, NAN, NAN};
static uint32_t lcd_page_ms;
static uint8_t lcd_page;
static uint32_t leak_sample_ms;
static node1_meas last_m; /* the last tick's sample: SAFE between ticks, the relay's T_top gate */
static bool have_m;

static bool mpu_write(uint8_t reg, uint8_t v)
{
    Wire.beginTransmission((uint8_t)NODE1_MPU6050_ADDR);
    Wire.write(reg);
    Wire.write(v);
    return Wire.endTransmission() == 0;
}

static bool mpu_read(uint8_t reg, uint8_t *buf, uint8_t n)
{
    Wire.beginTransmission((uint8_t)NODE1_MPU6050_ADDR);
    Wire.write(reg);
    if (Wire.endTransmission() != 0) return false; /* with a STOP: see i2c_devices.cpp reg_read */
    if (Wire.requestFrom((uint8_t)NODE1_MPU6050_ADDR, n) != n) return false;
    for (uint8_t i = 0; i < n; i++) buf[i] = (uint8_t)Wire.read();
    return true;
}

static void mpu_begin(void)
{
    uint8_t who = 0; /* Wire is up: i2c_bus_begin() */
    if (!i2c_bus_ok()) {
        mpu_ok = false;
        Log.println("MPU6050: I2C off -> pump_1.vib_rms not fitted");
        return;
    }
    mpu_ok = i2c_present((uint8_t)NODE1_MPU6050_ADDR) && mpu_read(0x75, &who, 1) && who != 0x00 && who != 0xFF; /* WHO_AM_I */
    if (mpu_ok)
        mpu_ok = mpu_write(0x6B, 0x00) && mpu_write(0x19, 4) && mpu_write(0x1A, 0x03) && mpu_write(0x1C, 0x00);
    Log.print("MPU6050 0x68: ");
    if (mpu_ok) {
        Log.print("found (WHO_AM_I 0x");
        Log.print(who, HEX);
        Log.println("), +-2 g, 200 Hz, vib_rms every second");
    } else {
        Log.println("not answering -> pump_1.vib_rms not fitted (present bit 0)");
    }
}

static void mpu_sample(uint32_t now)
{
    if (!mpu_ok || (uint32_t)(now - vib_last_ms) < NODE1_VIB_SAMPLE_MS) return;
    vib_last_ms = now;
    uint8_t b[6];
    if (!mpu_read(0x3B, b, 6)) {
        i2c_bus_lost_check();
        if (++mpu_fail > 200) { /* 1 s of failed reads: give up until a reset, report it */
            mpu_ok = false;
            Log.println("MPU6050 stopped answering -> vib_rms missing");
        }
        return;
    }
    mpu_fail = 0;
    for (int k = 0; k < 3; k++) {
        double a = (double)(int16_t)((b[2 * k] << 8) | b[2 * k + 1]) / 16384.0 * 9.80665; /* m/s2 at +-2 g */
        vib_sum[k] += a;
        vib_sq[k] += a * a;
    }
    vib_n++;
}

static void vib_close_second(void)
{
    if (!mpu_ok || vib_n < 10) {
        vib_now = NAN;
    } else {
        double var = 0.0;
        for (int k = 0; k < 3; k++) {
            double m = vib_sum[k] / vib_n;
            var += vib_sq[k] / vib_n - m * m; /* AC part only: gravity and offsets removed */
        }
        vib_now = sqrt(var > 0.0 ? var : 0.0);
    }
    vib_n = 0;
    for (int k = 0; k < 3; k++) vib_sum[k] = vib_sq[k] = 0.0;
}

static double read_leak_v(void)
{
    uint32_t pin = arduino_pin(NODE1_LEAK_ADC);
    pinMode(pin, INPUT_PULLDOWN); /* discharge: a floating input reads dry, not mid-rail noise */
    delayMicroseconds(100);
    return analogRead(analog_pin(NODE1_LEAK_ADC)) * 3.3 / 4095.0; /* the analog number: see pins.h */
}

static uint32_t pulse_from;  /* "pulse <n>": n short flashes (inverted 90 ms, 90 ms back) from pulse_from */
static uint8_t pulse_n;

static void leds(uint32_t now, bool probe_missing)
{
    led_inputs in = {app.ctl.mode, app.force_off, probe_missing, mpu_ok && vib_now > NODE1_VIB_ALARM_MS2}; /* SAFE: leak or overheat */
#if NODE1_LED_SINGLE
    bool lit = led_lit(status_led_single(&in), now);
    uint32_t since = now - pulse_from;
    if (pulse_n && since < pulse_n * 180u) lit = (since % 180u) < 90u ? !lit : lit;
    digitalWrite(arduino_pin(NODE1_LED_GREEN), lit ? HIGH : LOW);
    digitalWrite(arduino_pin(NODE1_LED_RED), LOW);
    digitalWrite(arduino_pin(NODE1_LED_YELLOW), LOW);
    return;
#endif
    led_state s = status_led(&in);
    digitalWrite(arduino_pin(NODE1_LED_RED), led_lit(s.red, now) ? HIGH : LOW);
    digitalWrite(arduino_pin(NODE1_LED_YELLOW), led_lit(s.yellow, now) ? HIGH : LOW);
    digitalWrite(arduino_pin(NODE1_LED_GREEN), led_lit(s.green, now) ? HIGH : LOW);
}

static const char *led_text(bool probe_missing)
{
    led_inputs in = {app.ctl.mode, app.force_off, probe_missing, mpu_ok && vib_now > NODE1_VIB_ALARM_MS2}; /* SAFE: leak or overheat */
    led_state s = status_led(&in);
    if (s.red) return s.red == LED_STEADY ? "red (SAFE)" : "red blinking (probe missing)";
    if (s.yellow) return s.yellow == LED_STEADY ? "yellow (local_fallback)" : "yellow blinking (vibration)";
    return s.green == LED_STEADY ? "green (remote)" : "green blinking (boot_safe)";
}
#else
static relay_window relay;
static bool relay_on; /* the relay state last driven */
#endif

/* ------------------------------------------------------------------ outputs */
static double pump_out = -1.0; /* the level last written */
#if ARGO_NODE == 1
static double heater_led_out = -1.0;
#endif

#if ARGO_NODE == 1 && NODE1_PUMP_RELAY
/* pump 1 on a relay (board_config_node1.h): any duty > 0 = on. relay_window gives "duty 0 = off at
 * once"; the anti-chatter hold (NODE1_PUMP_RELAY_MIN_MS between changes) never delays SAFE. */
static relay_window pump_relay;
static bool pump_relay_on;
static uint32_t pump_relay_since;

static void pump_relay_pin(bool on)
{
    uint32_t pin = arduino_pin(NODE1_PUMP_RELAY_PIN);
#if NODE1_PUMP_RELAY_ACTIVE_LOW
    digitalWrite(pin, on ? LOW : HIGH); /* open-drain: HIGH = released, the module's pull-up = off */
#else
    digitalWrite(pin, on ? HIGH : LOW);
#endif
}

static void pump_relay_update(double duty, uint32_t now)
{
    bool want = duty > 0.0;
    if (want != pump_relay_on && !app.force_off && (uint32_t)(now - pump_relay_since) < NODE1_PUMP_RELAY_MIN_MS)
        want = pump_relay_on; /* too soon after the last change; SAFE (force_off) is never held back */
    bool on = relay_window_update(&pump_relay, want ? 1.0 : 0.0, now);
    if (on != pump_relay_on) {
        pump_relay_on = on;
        pump_relay_since = now;
        pump_relay_pin(on);
        Log.println(on ? "pump relay: ON" : (app.force_off ? "pump relay: OFF (SAFE)" : "pump relay: OFF"));
    }
}
#endif

/* L298N channel A: IN1 / IN2 the direction, ENA the PWM; stopped = ENA low and both INs low */
__attribute__((unused)) static void pump_write(double duty)
{
    if (duty == pump_out) return;
    pump_out = duty;
    bool run = duty > 0.0;
    if (!run) analogWrite(arduino_pin(BOARD_PUMP_PWM), 0);
    digitalWrite(arduino_pin(BOARD_PUMP_IN1), (run && !BOARD_PUMP_REVERSED) ? HIGH : LOW);
    digitalWrite(arduino_pin(BOARD_PUMP_IN2), (run && BOARD_PUMP_REVERSED) ? HIGH : LOW);
    if (run) analogWrite(arduino_pin(BOARD_PUMP_PWM), (int)lround(duty * 4095.0));
}

/* bench pump test, typed on the ST-Link serial port (115200): "pumptest" steps the pump through
 * PUMPTEST_STEPS for PUMPTEST_STEP_MS each, then hands it back to the controller; "stop" ends it.
 * Refused when the pump is not armed. SAFE (leak, overheat) still stops it; the frames report the test duty. */
static const double PUMPTEST_STEPS[] = {0.5, 0.75, 1.0};
#define PUMPTEST_N (sizeof PUMPTEST_STEPS / sizeof PUMPTEST_STEPS[0])
#define PUMPTEST_STEP_MS 5000u
static int pumptest_step = -1; /* -1 = no test */
static uint32_t pumptest_since;
static char cmd_buf[160];
static size_t cmd_len;

/* Hardware in the loop, typed on the same port by firmware/tests/sil/virtual_board.py --hil-site1:
 *   "emu P_heater cutoff T_top T_upper T_lower T_bot flow T_supply T_return vib_rms V_teg"
 * once a second: the rig's values for the sensors this node does not read yet (nan = missing).
 * They replace those sensors while fresh (EMU_FRESH_MS); the BME280 (T_amb) and the leak sensor
 * stay real, and control.c's modes and interlocks act on these values exactly as on probes.
 * While fresh, each tick answers "hil <heater duty> <pump duty> <mode>": the duties the outputs
 * really have (SAFE, a pump held or under test included), which drive the rig's actuators.
 *   "note <seconds> <text>": the LCD's top line shows text for that long. */
#define EMU_FRESH_MS 3000u
static struct {
    bool seen;
    uint32_t at;
    double v[11];
} emu;
static char note_text[17];
static uint32_t note_until;
/* "leak <seconds>": the scenario's leak. While the board is in HIL (emu fresh), the leak input is
 * this command only (the A1 sensor is logged, not used); outside HIL the real sensor decides. */
static uint32_t leak_cmd_until;

__attribute__((unused)) static bool emu_fresh(uint32_t now) { return emu.seen && (uint32_t)(now - emu.at) <= EMU_FRESH_MS; }

static bool parse_emu(const char *s, uint32_t now)
{
    double v[11];
    char *end;
    for (int i = 0; i < 11; i++) {
        while (*s == ' ') s++;
        if (!strncmp(s, "nan", 3)) {
            v[i] = NAN;
            end = (char *)s + 3;
        } else {
            v[i] = strtod(s, &end);
            if (end == s) return false;
        }
        s = end;
    }
    memcpy(emu.v, v, sizeof v);
    emu.seen = true;
    emu.at = now;
    return true;
}

static void pumptest_set(int step, uint32_t now)
{
    pumptest_step = step;
    pumptest_since = now;
    app.pump_test = step < 0 ? NAN : PUMPTEST_STEPS[step];
    if (step < 0) {
        Log.println("pumptest: done, pump back to the controller");
    } else {
        Log.print("pumptest: pump ");
        Log.print((int)lround(PUMPTEST_STEPS[step] * 100.0));
        Log.println(" % for 5 s");
    }
}

static void commands(uint32_t now)
{
    while (Log.available()) {
        char c = (char)Log.read();
        if (c != '\r' && c != '\n') {
            if (cmd_len < sizeof cmd_buf - 1) cmd_buf[cmd_len++] = c;
            continue;
        }
        cmd_buf[cmd_len] = 0;
        size_t n = cmd_len;
        cmd_len = 0;
        if (!n) continue;
        if (!strncmp(cmd_buf, "emu ", 4)) {
            if (!parse_emu(cmd_buf + 4, now)) Log.println("emu: 11 numbers expected");
        } else if (!strncmp(cmd_buf, "note ", 5)) {
            char *end;
            long secs = strtol(cmd_buf + 5, &end, 10);
            while (*end == ' ') end++;
            strncpy(note_text, end, sizeof note_text - 1);
            note_text[sizeof note_text - 1] = 0;
            note_until = now + (uint32_t)(secs > 0 && secs < 600 ? secs : 5) * 1000u;
        } else if (!strcmp(cmd_buf, "adc")) {
#if ARGO_NODE == 1
            /* leak sensor wiring check: the A1 voltage with and without the discharge pull-down, and the
             * digital level with each pull. A driven node reads the same both ways; a floating one
             * (sensor not on A1, or not powered) follows the pull. */
            uint32_t pin = arduino_pin(NODE1_LEAK_ADC);
            double v_pd = read_leak_v();
            pinMode(pin, INPUT_ANALOG);
            double v_an = analogRead(analog_pin(NODE1_LEAK_ADC)) * 3.3 / 4095.0;
            pinMode(pin, INPUT_PULLUP);
            delayMicroseconds(200);
            int d_pu = digitalRead(pin);
            pinMode(pin, INPUT_PULLDOWN);
            delayMicroseconds(200);
            int d_pd = digitalRead(pin);
            Log.print("adc: A1 ");
            Log.print(v_pd, 3);
            Log.print(" V (pull-down + ADC), ");
            Log.print(v_an, 3);
            Log.print(" V (ADC only), digital ");
            Log.print(d_pu);
            Log.print(" with pull-up, ");
            Log.print(d_pd);
            Log.println(" with pull-down");
#endif
        } else if (!strcmp(cmd_buf, "lcd")) {
#if ARGO_NODE == 1
            lcd_dump(Log);
#endif
        } else if (!strncmp(cmd_buf, "pulse ", 6)) {
#if ARGO_NODE == 1
            long k = strtol(cmd_buf + 6, NULL, 10);
            pulse_n = (uint8_t)(k > 0 && k < 10 ? k : 1);
            pulse_from = now;
#endif
        } else if (!strncmp(cmd_buf, "leak ", 5)) {
            long secs = strtol(cmd_buf + 5, NULL, 10);
            leak_cmd_until = now + (uint32_t)(secs > 0 && secs < 600 ? secs : 0) * 1000u;
            Log.print("leak: scenario leak for ");
            Log.print(secs);
            Log.println(" s");
        } else if (!strncmp(cmd_buf, "sp ", 3)) {
            /* "sp <machine_idx> <duty> <ttl_s>": the twin's setpoint (HIL, no WiFi), taken exactly like
             * one from the ESP32 (control.c: remote mode, clipping, interlocks; SAFE still wins).
             * Only while the twin feeds the board (emu fresh): a stray terminal cannot run the pump. */
            char *end;
            long idx = strtol(cmd_buf + 3, &end, 10);
            const char *p = end;
            double duty = strtod(p, &end);
            long ttl = end == p ? -1 : strtol(end, NULL, 10);
            if (!emu_fresh(now)) {
                Log.println("sp: refused, no twin (\"emu\" line) in the last 3 s");
            } else if (ttl < 0 || ttl > 65535 || idx < 0 || idx > 255) {
                Log.println("sp: <machine_idx> <duty 0..1> <ttl_s> expected");
            } else {
                static uint16_t sp_id;
                static uint8_t sp_last_status = 0xFF;
                up_setpoint sp = {++sp_id, (uint8_t)idx, UP_VAR_DUTY, up_ratio_raw(duty), (uint16_t)ttl};
                up_ack k = ctl_on_setpoint(&app.ctl, now, &sp);
                if (k.status != sp_last_status) { /* logged when it changes, not every second */
                    sp_last_status = k.status;
                    Log.print("sp: twin setpoint machine ");
                    Log.print(idx);
                    Log.print(" duty ");
                    Log.print(duty, 2);
                    Log.print(" -> ack status ");
                    Log.println(k.status);
                }
            }
        } else if (!strcmp(cmd_buf, "pumptest")) {
            if (app.pump_held) Log.println("pumptest: refused, pump held (build node1_pump_off, or relay: boot_safe / no T_top)");
            else pumptest_set(0, now);
        } else if (!strcmp(cmd_buf, "stop")) {
            if (pumptest_step >= 0) pumptest_set(-1, now);
        } else {
            Log.print("unknown command '");
            Log.print(cmd_buf);
            Log.println("' (pumptest | stop | adc | emu ... | sp <idx> <duty> <ttl_s> | note <s> <text> | leak <s> | pulse <n>)");
        }
    }
    if (pumptest_step >= 0 && (uint32_t)(now - pumptest_since) >= PUMPTEST_STEP_MS)
        pumptest_set(pumptest_step + 1 < (int)PUMPTEST_N ? pumptest_step + 1 : -1, now);
}

#if ARGO_NODE == 1
/* the leak sensor every NODE1_LEAK_SAMPLE_MS: median of 5 + hysteresis (sensors.c leak_filter), held
 * NODE1_LEAK_HOLD_MS, and SAFE (node_app) updated at once when it changes, so the outputs below go
 * off within ~0.7 s of the tray getting wet. The scenario's "leak <s>" (HIL only) is OR-ed with the
 * real sensor: wetting the sensor works in HIL too. */
static void leak_sample(uint32_t now)
{
    if ((uint32_t)(now - leak_sample_ms) < NODE1_LEAK_SAMPLE_MS) return;
    leak_sample_ms = now;
    bool wet = leak_filter_update(&leak_f, read_leak_v(), NODE1_LEAK_THRESHOLD_V, NODE1_LEAK_CLEAR_V);
    leak_v = leak_filter_median(&leak_f);
    bool scenario = emu_fresh(now) && (int32_t)(leak_cmd_until - now) > 0;
    bool was = leak_on;
    leak_on = debounce_update(&leak_db, wet || scenario, now, NODE1_LEAK_HOLD_MS);
    if (leak_on != was && have_m) {
        last_m.leak = leak_on;
        node_app_safe_node1(&app, &last_m); /* SAFE is still decided in node_app only */
    }
}
#endif

static void drive_outputs(uint32_t now)
{
#if ARGO_NODE == 1 && NODE1_PUMP_RELAY
    /* relay off in boot_safe and while T_top is unknown (no probe, no twin): held, frames say 0 */
    app.pump_held = !ARGO_PUMP_ARMED || app.ctl.mode == UP_MODE_BOOT_SAFE || !have_m || isnan(last_m.t_top);
#endif
    double pump = (app.force_off || app.pump_held) ? 0.0
                  : !isnan(app.pump_test)          ? app.pump_test
                                                   : ctl_applied(&app.ctl, CTL_PUMP);
#if ARGO_NODE == 1 && NODE1_PUMP_RELAY
    pump_relay_update(pump, now);
#else
    pump_write(pump);
#endif
#if ARGO_NODE == 2
    double peltier = app.force_off ? 0.0 : ctl_applied(&app.ctl, CTL_MAIN);
    relay_on = relay_window_update(&relay, peltier, now);
    digitalWrite(arduino_pin(NODE2_PELTIER_RELAY), (relay_on == (NODE2_PELTIER_RELAY_ACTIVE_HIGH != 0)) ? HIGH : LOW);
#else
    (void)now; /* heater not fitted (NODE1_HEATER_FITTED 0): its duty shows on the "chauffe" LED */
    double heater = app.force_off ? 0.0 : ctl_applied(&app.ctl, CTL_MAIN);
    if (heater != heater_led_out) {
        heater_led_out = heater;
        analogWrite(arduino_pin(NODE1_HEATER_LED), (int)lround(heater * 4095.0));
    }
#endif
}

/* ------------------------------------------------------------------ logs */
static void log_value(const char *name, double v, int digits, const char *unit)
{
    Log.print(name);
    Log.print('=');
    if (isnan(v)) {
        Log.print("missing");
    } else {
        Log.print(v, digits);
        Log.print(unit);
    }
    Log.print(' ');
}

static const char *short_name(const char *position)
{
    const char *dot = strrchr(position, '.');
    return dot ? dot + 1 : position;
}

static void log_status(uint32_t now, bool probe_missing)
{
    Log.print('[');
    Log.print(now / 1000);
    Log.print(" s] mode=");
    Log.print(up_mode_name(app.ctl.mode));
    Log.print(" | ");
    for (int i = 0; i < probes_count(); i++) log_value(short_name(probes_name(i)), probe[i], 2, "C");
    Log.print("| ");
    log_value("flow", flow_now, 2, "L/min");
#if ARGO_NODE == 1
    log_value("air", amb.t_c, 2, "C");
    if (ambient_has_humidity()) log_value("rh", amb.rh, 1, "%");
    log_value("p", amb.p_pa / 100.0, 1, "hPa");
    log_value("leak", leak_v, 2, "V");
    if (mpu_ok) log_value("vib", vib_now, 2, "m/s2");
    else Log.print("vib=not fitted ");
    Log.print("| heater=");
    Log.print(ctl_applied(&app.ctl, CTL_MAIN), 2);
    Log.print(" (LED) pump=");
#else
    Log.print("| peltier=");
    Log.print(app.force_off ? 0.0 : ctl_applied(&app.ctl, CTL_MAIN), 2);
    Log.print(relay_on ? " (relay on)" : " (relay off)");
    Log.print(" pump=");
#endif
    Log.print(app.force_off ? 0.0 : ctl_applied(&app.ctl, CTL_PUMP), 2);
#if ARGO_NODE == 1 && NODE1_PUMP_RELAY
    Log.print(pump_relay_on ? " (relay ON)" : " (relay off)");
    if (app.pump_held && !app.force_off)
        Log.print(!ARGO_PUMP_ARMED ? " (NOT ARMED)" : app.ctl.mode == UP_MODE_BOOT_SAFE ? " (held: boot_safe)" : " (held: no T_top)");
#else
    if (app.pump_held && !app.force_off) Log.print(" (NOT ARMED: held at 0)");
#endif
    else if (!isnan(app.pump_test) && !app.force_off) {
        Log.print(" (TEST: ");
        Log.print(app.pump_test, 2);
        Log.print(')');
    }
    if (app.force_off) Log.print((app.trip & UP_FLAG_TRIP_LEAK) ? " SAFE (leak): all outputs off"
                                                                 : " SAFE (overheat, latched: reset): all outputs off");
    Log.print(" | uart tx=");
    Log.print(frames_tx);
    Log.print(" rx_ok=");
    Log.print(app.rx.c.frames_ok);
    Log.print(" bad_crc=");
    Log.print(app.rx.c.bad_crc);
#if ARGO_NODE == 1
    Log.print(" | led=");
    Log.print(led_text(probe_missing));
#else
    (void)probe_missing;
#endif
    Log.println();
}

/* ------------------------------------------------------------------ node 1: LCD */
#if ARGO_NODE == 1
/* v with `dec` decimals, right-aligned in `width` (newlib-nano's printf has no %f); "--.-" if NAN */
static void fmt_fixed(char *out, size_t cap, double v, int dec, int width)
{
    if (isnan(v)) {
        snprintf(out, cap, "%*s", width, dec ? "--.-" : "--");
        return;
    }
    long scale = dec == 2 ? 100 : dec == 1 ? 10 : 1;
    long x = lround(fabs(v) * scale);
    if (dec)
        snprintf(out, cap, "%s%ld.%0*ld", v < 0 && x ? "-" : "", x / scale, dec, x % scale);
    else
        snprintf(out, cap, "%s%ld", v < 0 && x ? "-" : "", x);
    size_t n = strlen(out);
    if ((int)n < width) { /* right-align */
        memmove(out + (width - n), out, n + 1);
        memset(out, ' ', width - n);
    }
}

static const char *mode_short(uint8_t mode)
{
    return mode == UP_MODE_REMOTE ? "RMT " : mode == UP_MODE_LOCAL_FALLBACK ? "LOCL" : "BOOT";
}

/* top line: a page every NODE1_LCD_PAGE_MS (air / water temperatures / flow + leak);
 * bottom line: mode, pump and heater duties, or the SAFE stop */
static void lcd_update(uint32_t now, double t_top, double t_return, bool twin)
{
    if (!lcd_ok()) return;
    if ((uint32_t)(now - lcd_page_ms) >= NODE1_LCD_PAGE_MS) {
        lcd_page_ms = now;
        lcd_page = (uint8_t)((lcd_page + 1) % 3);
    }
    char line[48], a[12], b[12];
    if (lcd_page == 0) {
        if (!ambient_ok()) {
            snprintf(line, sizeof line, "Air: no BME280");
        } else {
            fmt_fixed(a, sizeof a, amb.t_c, 1, 4);
            fmt_fixed(b, sizeof b, amb.p_pa / 100.0, 0, 4);
            if (ambient_has_humidity()) {
                char h[8];
                fmt_fixed(h, sizeof h, amb.rh, 0, 3);
                snprintf(line, sizeof line, "%sC %s%% %shP", a, h, b);
            } else {
                snprintf(line, sizeof line, "Air %sC %shP", a, b);
            }
        }
    } else if (lcd_page == 1) {
        fmt_fixed(a, sizeof a, t_top, 1, 5);
        fmt_fixed(b, sizeof b, t_return, 1, 5);
        if (twin) { /* the twin's values, not probes: tagged */
            fmt_fixed(a, sizeof a, t_top, 1, 4);
            fmt_fixed(b, sizeof b, t_return, 1, 4);
            snprintf(line, sizeof line, "twin T%s R%s", a, b);
        } else {
            snprintf(line, sizeof line, "Tt%s Tr%s", a, b);
        }
    } else {
        fmt_fixed(a, sizeof a, flow_now, 2, 4);
        fmt_fixed(b, sizeof b, leak_v, 2, 4);
        snprintf(line, sizeof line, twin ? "twQ%sL Lk%sV" : "Q%sL/m Lk%sV", a, b);
    }
    if (note_text[0] && (int32_t)(note_until - now) > 0) lcd_set_line(0, note_text);
    else lcd_set_line(0, line);
    if (app.force_off) {
        lcd_set_line(1, (app.trip & UP_FLAG_TRIP_LEAK) ? "LEAK! SAFE: off" : "HOT! SAFE: RESET");
    } else {
        long pump = lround(ctl_applied(&app.ctl, CTL_PUMP) * 100.0);
        long heat = lround(ctl_applied(&app.ctl, CTL_MAIN) * 100.0);
#if NODE1_PUMP_RELAY
        (void)pump;
        snprintf(line, sizeof line, "%s P:%-3s H%3ld%%", mode_short(app.ctl.mode), pump_relay_on ? "ON" : "off", heat);
#else
        if (app.pump_held) snprintf(line, sizeof line, "%s Poff H%3ld%%", mode_short(app.ctl.mode), heat);
        else snprintf(line, sizeof line, "%s P%3ld%% H%3ld%%", mode_short(app.ctl.mode), pump, heat);
#endif
        lcd_set_line(1, line);
    }
}
#endif

/* ------------------------------------------------------------------ 1 Hz */
static void tick(uint32_t now)
{
    uint32_t dt = now - last_tick_ms;
    probes_tick(probe);                                  /* last second's conversion, next one started */
    uint32_t p = flow_pulses;                            /* 32-bit read: atomic on Cortex-M */
    flow_now = flow_lpm(p - flow_seen, dt ? dt : 1000, BOARD_FLOW_K_PULSES_PER_L);
    flow_seen = p;
    uint8_t frame[UP_MAX_FRAME];
    size_t n;
    bool probe_missing;
#if ARGO_NODE == 1
    vib_close_second();
    ambient_read(&amb, now); /* the leak sensor: leak_sample(), every 50 ms */
    node1_meas m = {}; /* node_app decides SAFE from m.leak and m.t_top (node_app.h): force_off after the tick */
    m.p_heater = NAN; /* no INA226 in this configuration (heater not fitted) */
    m.cutoff_tripped = false; /* NODE1_CUTOFF_FITTED 0: see board_config_node1.h */
#if NODE1_CUTOFF_FITTED
    m.cutoff_tripped = digitalRead(arduino_pin(NODE1_CUTOFF_INPUT)) == NODE1_CUTOFF_TRIPPED_LEVEL;
#endif
    m.t_top = probe[probes_index("tank_hot_1.T_top")];
    m.t_upper = probe[probes_index("tank_hot_1.T_upper")];
    m.t_lower = probe[probes_index("tank_hot_1.T_lower")];
    m.t_bot = probe[probes_index("tank_hot_1.T_bot")];
    m.flow = flow_now;
    m.t_supply = probe[probes_index("meter_out_1.T_supply")];
    m.t_return = probe[probes_index("meter_out_1.T_return")];
    /* ambient_1.T_amb: the BME280 on the dry shelf; a DS18B20 at that position if it does not answer */
    m.t_amb = !isnan(amb.t_c) ? amb.t_c : probe[probes_index("ambient_1.T_amb")];
    m.vib_fitted = mpu_ok;
    m.vib_rms = vib_now;
    m.teg_fitted = false; /* the TEG is not fitted: PA1 is the leak sensor */
    m.v_teg = NAN;
    m.leak_fitted = true; /* PA1, the drip-tray pad */
    m.leak = leak_on;
    bool hil = emu_fresh(now);
    if (hil) { /* the rig's values for the sensors not read here (see "emu" above) */
        const double *e = emu.v;
        m.p_heater = e[0];
        m.cutoff_tripped = e[1] > 0.5;
        m.t_top = e[2];
        m.t_upper = e[3];
        m.t_lower = e[4];
        m.t_bot = e[5];
        m.flow = flow_now = e[6];
        m.t_supply = e[7];
        m.t_return = e[8];
        m.vib_fitted = !isnan(e[9]);
        m.vib_rms = e[9];
        m.teg_fitted = !isnan(e[10]);
        m.v_teg = e[10];
        static const char *const POS[] = {"tank_hot_1.T_top", "tank_hot_1.T_upper", "tank_hot_1.T_lower",
                                          "tank_hot_1.T_bot", "meter_out_1.T_supply", "meter_out_1.T_return"};
        const double val[] = {m.t_top, m.t_upper, m.t_lower, m.t_bot, m.t_supply, m.t_return};
        for (int i = 0; i < 6; i++) probe[probes_index(POS[i])] = val[i];
    }
    last_m = m;
    have_m = true;
    n = node_app_tick_node1(&app, now, &m, frame, sizeof frame);
    if (hil) {
        double heater = app.force_off ? 0.0 : ctl_applied(&app.ctl, CTL_MAIN);
#if NODE1_PUMP_RELAY
        double pump = pump_relay_on ? 1.0 : 0.0; /* what the pump really gets: full 12 V or nothing */
#else
        double pump = (app.force_off || app.pump_held) ? 0.0
                      : !isnan(app.pump_test)          ? app.pump_test
                                                       : ctl_applied(&app.ctl, CTL_PUMP);
#endif
        Log.print("hil ");
        Log.print(heater, 4);
        Log.print(' ');
        Log.print(pump, 4);
        Log.print(' ');
        Log.println(up_mode_name(app.ctl.mode));
    }
    /* a probe the mode needs: T_top (the heater interlock) outside boot_safe */
    probe_missing = app.ctl.mode != UP_MODE_BOOT_SAFE && isnan(m.t_top);
    lcd_update(now, m.t_top, m.t_return, hil);
#else
    node2_meas m = {};
    m.t_cold = probe[probes_index("tank_cold_1.T_cold")];
    m.flow = flow_now;
    m.t_supply = probe[probes_index("meter_in_2.T_supply")];
    m.t_return = probe[probes_index("meter_in_2.T_return")];
    m.t_amb = probe[probes_index("ambient_2.T_amb")];
    n = node_app_tick_node2(&app, now, &m, frame, sizeof frame);
    probe_missing = app.ctl.mode != UP_MODE_BOOT_SAFE && (isnan(m.t_supply) || isnan(m.t_cold));
#endif
    if (n) {
        EspSerial.write(frame, n);
        frames_tx++;
    }
    log_status(now, probe_missing);
}

/* ------------------------------------------------------------------ Arduino */
void setup()
{
    Log.begin(BOARD_LOG_BAUD);
    EspSerial.begin(BOARD_UART_BAUD);
    bool wdg_reset = IWatchdog.isReset(true);
    IWatchdog.begin(BOARD_IWDG_TIMEOUT_MS * 1000UL);

    Log.println();
    Log.println("=== ARGONAUTS STM32 " NODE_NAME " ===");
    Log.print("board " BOARD_NAME ", core ");
    Log.print(SystemCoreClock / 1000000UL);
    Log.print(" MHz, reset cause: ");
    Log.println(wdg_reset ? "WATCHDOG (the loop hung)" : "power-on / reset button");
    Log.println("ESP32 link: USART1 PA9 TX -> ESP32 GPIO16, PA10 RX <- ESP32 GPIO17, 115200 8N1, common GND");
    Log.println("watchdog: IWDG 2 s");

    ctl_config cfg;
#if ARGO_NODE == 1
    ctl_config_node1(&cfg);
#else
    ctl_config_node2(&cfg);
#endif
    node_app_init(&app, &cfg);

    app.pump_held = !ARGO_PUMP_ARMED;
    /* no pull: PB3 stays 5 V tolerant only with its pull-up/down off; the YF-S201 pulls up itself */
    pinMode(arduino_pin(BOARD_FLOW_INPUT), INPUT);
    attachInterrupt(digitalPinToInterrupt(arduino_pin(BOARD_FLOW_INPUT)), on_flow_pulse, FALLING);
    analogWriteResolution(12);
    analogWriteFrequency(BOARD_PUMP_PWM_HZ);
#if ARGO_NODE == 1 && NODE1_PUMP_RELAY
    pump_relay_pin(false); /* the output latch at "off" BEFORE the pin becomes an output: no on-glitch */
    pinMode(arduino_pin(NODE1_PUMP_RELAY_PIN), NODE1_PUMP_RELAY_ACTIVE_LOW ? OUTPUT_OPEN_DRAIN : OUTPUT);
    pump_relay_pin(false);
    relay_window_init(&pump_relay, NODE1_PUMP_RELAY_MIN_MS, 0);
    pump_relay_on = false;
    pump_relay_since = millis() - NODE1_PUMP_RELAY_MIN_MS;
    Log.println(NODE1_PUMP_RELAY_ACTIVE_LOW
                    ? "pump: relay IN PB5 (D4), active-LOW, open-drain; OFF in boot_safe / SAFE / no T_top, min 1 s on/off"
                    : "pump: relay IN PB5 (D4), active-HIGH, push-pull; OFF in boot_safe / SAFE / no T_top, min 1 s on/off");
    if (!ARGO_PUMP_ARMED) Log.println("pump: NOT ARMED (ARGO_PUMP_ARMED 0): relay held off");
#else
    pinMode(arduino_pin(BOARD_PUMP_IN1), OUTPUT);
    pinMode(arduino_pin(BOARD_PUMP_IN2), OUTPUT);
    pinMode(arduino_pin(BOARD_PUMP_PWM), OUTPUT);
    pump_write(0.0);
    Log.println(ARGO_PUMP_ARMED ? "pump: L298N IN1 PB5 (D4), IN2 PB4 (D5), ENA PB10 (D6) PWM 1 kHz, ARMED"
                                : "pump: L298N IN1 PB5 (D4), IN2 PB4 (D5), ENA PB10 (D6): NOT ARMED (build node1_pump_off), held at 0");
#endif
    Log.println("flowmeter: PB3 (D3), falling edges, 450 pulses / L");
    analogReadResolution(12);
#if ARGO_NODE == 1
    for (uint16_t led : {NODE1_LED_RED, NODE1_LED_YELLOW, NODE1_LED_GREEN}) {
        pinMode(arduino_pin(led), OUTPUT);
        digitalWrite(arduino_pin(led), LOW);
    }
    pinMode(arduino_pin(NODE1_HEATER_LED), OUTPUT);
    analogWrite(arduino_pin(NODE1_HEATER_LED), 0);
    heater_led_out = 0.0;
    Log.println("\"chauffe\" LED: PA8 (D7), brightness = heater duty (heater not fitted)");
    i2c_bus_begin(Log);
    IWatchdog.reload();
    ambient_begin(Log);
    if (lcd_begin(Log)) {
        lcd_set_line(0, "ARGONAUTS node1");
        lcd_set_line(1, ARGO_PUMP_ARMED ? "booting..." : "booting, pump off");
    }
    IWatchdog.reload();
#if NODE1_CUTOFF_FITTED
    pinMode(arduino_pin(NODE1_CUTOFF_INPUT), INPUT_PULLUP);
#endif
    mpu_begin();
    leak_filter_init(&leak_f);
    if (analog_pin(NODE1_LEAK_ADC) >= NUM_ANALOG_INPUTS) Log.println("leak sensor: PA1 has NO ADC channel here: it reads 0 V");
    Log.print("leak sensor: PA1 (A");
    Log.print(analog_pin(NODE1_LEAK_ADC));
    Log.print(") every ");
    Log.print(NODE1_LEAK_SAMPLE_MS);
    Log.print(" ms, median of 5, SAFE above ");
    Log.print(NODE1_LEAK_THRESHOLD_V, 2);
    Log.print(" V, cleared below ");
    Log.print(NODE1_LEAK_CLEAR_V, 2);
    Log.print(" V, each held ");
    Log.print(NODE1_LEAK_HOLD_MS);
    Log.println(" ms; heater: not fitted (duty computed, not driven)");
#else
    pinMode(arduino_pin(NODE2_PELTIER_RELAY), OUTPUT);
    digitalWrite(arduino_pin(NODE2_PELTIER_RELAY), NODE2_PELTIER_RELAY_ACTIVE_HIGH ? LOW : HIGH); /* off */
    relay_window_init(&relay, NODE2_RELAY_PERIOD_MS, NODE2_RELAY_MIN_MS);
    Log.println("Peltier: relay PA6, 10 s on/off window (min 1 s)");
#endif
    probes_begin(Log);
    IWatchdog.reload();
    Log.println("mode boot_safe until the first valid setpoint: heater 0, Peltier 0, pump 0.30");
    last_tick_ms = millis();
}

void loop()
{
    IWatchdog.reload();
    uint32_t now = millis();

    /* setpoints from the ESP32 -> control.c -> acks back */
    uint8_t in[64], out[4 * UP_MAX_FRAME];
    size_t n = 0;
    while (EspSerial.available() && n < sizeof in) in[n++] = (uint8_t)EspSerial.read();
    if (n) {
        size_t k = node_app_rx(&app, now, in, n, out, sizeof out);
        if (k) EspSerial.write(out, k);
    }

#if ARGO_NODE == 1
    mpu_sample(now);
    leak_sample(now);
#endif
    if ((uint32_t)(now - last_tick_ms) >= 1000u) {
        if ((uint32_t)(now - last_tick_ms) > 3000u) last_tick_ms = now - 1000u; /* never a burst of ticks */
        tick(now);
        last_tick_ms += 1000u;
    }
    commands(now);
    drive_outputs(now);
#if ARGO_NODE == 1
    leds(now, app.ctl.mode != UP_MODE_BOOT_SAFE && isnan(probe[probes_index("tank_hot_1.T_top")]));
    lcd_service(now);
#endif
}
