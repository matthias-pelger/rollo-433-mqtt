// Minimaler Ersatz fuer Arduino.h, damit RCSwitch.cpp auf einem PC uebersetzt und getestet werden kann.
#pragma once
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define PROGMEM
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
#define CHANGE 1
typedef uint8_t byte;
typedef bool boolean;
#define memcpy_P memcpy
void pinMode(int, int);
void digitalWrite(int, int);
void delayMicroseconds(unsigned int);
void delay(unsigned long);
unsigned long micros();
void attachInterrupt(int, void (*)(), int);
void detachInterrupt(int);
