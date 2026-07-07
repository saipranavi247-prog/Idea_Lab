/*
  ============================================================
  OV7670 (no FIFO) Continuous Frame Streamer — Arduino UNO
  ============================================================
  Streams QQVGA (160x120) YUV422 frames over Serial at 1 Mbaud.
  Each frame is preceded by the 3-byte marker "RDY".

  The Python side (test_model.py, option 1) reads these frames
  continuously in a background thread — no trigger needed.

  WIRING:
    3.3V  → 3.3V (camera VCC)
    GND   → GND
    SIOC  → A5  (I2C SCL — pull-up 4.7k–10k to 3.3V, NOT 5V)
    SIOD  → A4  (I2C SDA — pull-up 4.7k–10k to 3.3V, NOT 5V)
    VSYNC → Pin 3
    PCLK  → Pin 2
    D0    → A0
    D1    → A1
    D2    → A2
    D3    → A3
    D4    → Pin 4
    D5    → Pin 5
    D6    → Pin 6
    D7    → Pin 7
    RESET → 3.3V (tie high)
    PWDN  → GND  (tie low)
    XCLK  → Pin 11 (8 MHz via Timer2, through a 5V→3.3V level shifter)

  SERIAL: 1,000,000 baud, 8N1
  ============================================================
*/

#include <stdint.h>
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/twi.h>
#include <util/delay.h>
#include <avr/pgmspace.h>
#include "ov7670.h"

// ---------------------------------------------------------------------------
// Low-level serial helpers (UART0, 1 Mbaud)
// ---------------------------------------------------------------------------

static inline void serialWrB(uint8_t dat) {
  while (!(UCSR0A & (1 << UDRE0)));
  UDR0 = dat;
  while (!(UCSR0A & (1 << UDRE0)));
}

static void StringPgm(const char *str) {
  do {
    serialWrB(pgm_read_byte_near(str));
  } while (pgm_read_byte_near(++str));
}

// ---------------------------------------------------------------------------
// captureImg — grab one QQVGA YUV422 frame and send over UART
//   wg = bytes per line  (160 px × 2 bytes/px = 320)
//   hg = number of lines (120)
//
// Protocol:
//   1. Sends ASCII "RDY"  (3 bytes)
//   2. Immediately follows with wg × hg raw YUV422 bytes
// ---------------------------------------------------------------------------
static void captureImg(uint16_t wg, uint16_t hg) {
  uint16_t lg2;
  uint8_t  buf[320];  // one line buffer (320 bytes)

  // Signal Python that a frame is coming
  StringPgm(PSTR("RDY"));

  while (!(PIND & 8));   // wait for VSYNC to go HIGH
  while  ((PIND & 8));   // wait for VSYNC to go LOW  (frame start)

  while (hg--) {
    uint8_t *b  = buf;
    uint8_t *b2 = buf;
    lg2 = wg / 2;

    // First half: fill buffer while sending previous byte interleaved
    while (lg2--) {
      while  ((PIND & 4));        // wait PCLK LOW
      *b++ = (PINC & 15) | (PIND & 240);
      while (!(PIND & 4));        // wait PCLK HIGH
      while  ((PIND & 4));
      *b++ = (PINC & 15) | (PIND & 240);
      UDR0 = *b2++;               // kick UART while sampling next pixel
      while (!(PIND & 4));
    }

    // Second half: flush remainder of line buffer
    lg2 = wg / 2;
    while (!(UCSR0A & (1 << UDRE0)));
    while (lg2--) {
      UDR0 = *b2++;
      while (!(UCSR0A & (1 << UDRE0)));
    }
  }
}

// ---------------------------------------------------------------------------
// setup
// ---------------------------------------------------------------------------
void setup() {
  cli();   // Disable interrupts — timing-critical pixel sampling requires it

  // --- 8 MHz XCLK on Pin 11 (OC2A) via Timer2 CTC toggle ---
  DDRB |= (1 << 3);
  ASSR &= ~(_BV(EXCLK) | _BV(AS2));
  TCCR2A = (1 << COM2A0) | (1 << WGM21) | (1 << WGM20);
  TCCR2B = (1 << WGM22)  | (1 << CS20);
  OCR2A  = 0;

  // --- Data pins as inputs ---
  DDRC &= ~15;    // A0–A3 = D0–D3
  DDRD &= ~252;   // Pin2–7 = PCLK, VSYNC, D4–D7

  _delay_ms(3000);  // camera power-up + XCLK stabilisation

  // --- I2C / SCCB @ 100 kHz ---
  TWSR &= ~3;
  TWBR  = 72;

  // --- UART @ 1 Mbps, 8N1 ---
  UBRR0H  = 0;
  UBRR0L  = 1;
  UCSR0A |= 2;      // U2X = double speed (needed for 1 Mbps at 16 MHz)
  UCSR0B  = (1 << RXEN0) | (1 << TXEN0);
  UCSR0C  = 6;      // 8-bit, no parity, 1 stop

  // --- Initialise camera ---
  camInit();
  setRes(QQVGA);
  setColorSpace(YUV422);
  wrReg(0x11, 12);  // clock divider

  // --- Exposure / gain tuning (prevents washed-out frames) ---
  wrReg(0x13, 0x00);  // disable AGC + AEC (manual mode)
  wrReg(0x10, 0x20);  // manual exposure — moderate value
  wrReg(0x00, 0x00);  // gain = minimum
  wrReg(0x55, 0x00);  // brightness = neutral
  wrReg(0x56, 0x40);  // contrast boost

  _delay_ms(500);  // let settings settle
}

// ---------------------------------------------------------------------------
// loop — stream frames continuously
// ---------------------------------------------------------------------------
void loop() {
  // 160 px × 2 bytes/px = 320 bytes/line, 120 lines
  captureImg(320, 120);
}
