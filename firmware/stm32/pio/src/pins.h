/*
 * pins.h - board_config's BOARD_PIN('B', 5) encodes (port - 'A') * 16 + n, which is exactly the
 * STM32duino PinName (PB_5 = 0x15): this turns it into the Arduino pin number the core's API
 * takes (pinMode, digitalWrite, OneWire, attachInterrupt); analogRead needs analog_pin() below.
 */
#pragma once

#include <Arduino.h>

static inline uint32_t arduino_pin(uint16_t board_pin) { return pinNametoDigitalPin((PinName)board_pin); }
static inline PinName pin_name(uint16_t board_pin) { return (PinName)board_pin; }

/* analogRead() takes an ANALOG number (0 = A0 ...) or PIN_Ax, NOT the digital pin number: with
 * PA1 = D47 it returned 0 for ever (STM32duino analogInputToDigitalPin(47) = NC). This gives the
 * analog number of a pin, or NUM_ANALOG_INPUTS if the pin has no ADC channel in this variant. */
static inline uint32_t analog_pin(uint16_t board_pin)
{
    uint32_t d = arduino_pin(board_pin);
    for (uint32_t i = 0; i < NUM_ANALOG_INPUTS; i++)
        if (analogInputPin[i] == d) return i;
    return NUM_ANALOG_INPUTS;
}
