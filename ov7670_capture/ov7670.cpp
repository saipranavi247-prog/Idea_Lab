#include <stdint.h>
#include <avr/io.h>
#include <util/twi.h>
#include <util/delay.h>
#include <avr/pgmspace.h>
#include "ov7670.h"

static const struct regval_list qqvga_ov7670[] PROGMEM = {
  {REG_COM14, 0x1a},
  {0x72, 0x22},
  {0x73, 0xf2},
  {REG_HSTART, 0x16},
  {REG_HSTOP, 0x04},
  {REG_HREF, 0xa4},
  {REG_VSTART, 0x02},
  {REG_VSTOP, 0x7a},
  {REG_VREF, 0x0a},
  {0xff, 0xff},
};

static const struct regval_list yuv422_ov7670[] PROGMEM = {
  {REG_COM7, 0x0},
  {REG_RGB444, 0},
  {REG_COM1, 0},
  {REG_COM15, COM15_R00FF},
  {REG_COM9, 0x6A},
  {0x4f, 0x80},
  {0x50, 0x80},
  {0x51, 0},
  {0x52, 0x22},
  {0x53, 0x5e},
  {0x54, 0x80},
  {REG_COM13, COM13_UVSAT},
  {0xff, 0xff},
};

static const struct regval_list ov7670_default_regs[] PROGMEM = {
  {REG_COM7, COM7_RESET},
  {REG_TSLB, 0x04},
  {REG_COM7, 0},
  {REG_HSTART, 0x13}, {REG_HSTOP, 0x01},
  {REG_HREF, 0xb6}, {REG_VSTART, 0x02},
  {REG_VSTOP, 0x7a}, {REG_VREF, 0x0a},
  {REG_COM3, 0}, {REG_COM14, 0},
  {0x70, 0x3a}, {0x71, 0x35},
  {0x72, 0x11}, {0x73, 0xf0},
  {0xa2, 1}, {REG_COM10, COM10_VS_NEG},
  {0x7a, 0x20}, {0x7b, 0x10},
  {0x7c, 0x1e}, {0x7d, 0x35},
  {0x7e, 0x5a}, {0x7f, 0x69},
  {0x80, 0x76}, {0x81, 0x80},
  {0x82, 0x88}, {0x83, 0x8f},
  {0x84, 0x96}, {0x85, 0xa3},
  {0x86, 0xaf}, {0x87, 0xc4},
  {0x88, 0xd7}, {0x89, 0xe8},
  {REG_COM8, COM8_FASTAEC | COM8_AECSTEP},
  {REG_GAIN, 0}, {REG_AECH, 0},
  {REG_COM4, 0x40},
  {REG_COM9, 0x18},
  {REG_BD50MAX, 0x05}, {REG_BD60MAX, 0x07},
  {REG_AEW, 0x95}, {REG_AEB, 0x33},
  {REG_VPT, 0xe3}, {REG_HAECC1, 0x78},
  {REG_HAECC2, 0x68}, {0xa1, 0x03},
  {REG_HAECC3, 0xd8}, {REG_HAECC4, 0xd8},
  {REG_HAECC5, 0xf0}, {REG_HAECC6, 0x90},
  {REG_HAECC7, 0x94},
  {REG_COM8, COM8_FASTAEC|COM8_AECSTEP|COM8_AGC|COM8_AEC},
  {0x30, 0}, {0x31, 0},
  {REG_COM5, 0x61}, {REG_COM6, 0x4b},
  {0x16, 0x02}, {REG_MVFP, 0x07},
  {0x21, 0x02}, {0x22, 0x91},
  {0x29, 0x07}, {0x33, 0x0b},
  {0x35, 0x0b}, {0x37, 0x1d},
  {0x38, 0x71}, {0x39, 0x2a},
  {REG_COM12, 0x78}, {0x4d, 0x40},
  {0x4e, 0x20}, {REG_GFIX, 0},
  {0x74, 0x10},
  {0x8d, 0x4f}, {0x8e, 0},
  {0x8f, 0}, {0x90, 0},
  {0x91, 0}, {0x96, 0},
  {0x9a, 0}, {0xb0, 0x84},
  {0xb1, 0x0c}, {0xb2, 0x0e},
  {0xb3, 0x82}, {0xb8, 0x0a},
  {0x43, 0x0a}, {0x44, 0xf0},
  {0x45, 0x34}, {0x46, 0x58},
  {0x47, 0x28}, {0x48, 0x3a},
  {0x59, 0x88}, {0x5a, 0x88},
  {0x5b, 0x44}, {0x5c, 0x67},
  {0x5d, 0x49}, {0x5e, 0x0e},
  {0x6c, 0x0a}, {0x6d, 0x55},
  {0x6e, 0x11}, {0x6f, 0x9e},
  {0x6a, 0x40}, {REG_BLUE, 0x40},
  {REG_RED, 0x60},
  {REG_COM8, COM8_FASTAEC|COM8_AECSTEP|COM8_AGC|COM8_AEC|COM8_AWB},
  {0x4f, 0x80}, {0x50, 0x80},
  {0x51, 0}, {0x52, 0x22},
  {0x53, 0x5e}, {0x54, 0x80},
  {0x58, 0x9e},
  {REG_COM16, COM16_AWBGAIN}, {REG_EDGE, 0},
  {0x75, 0x05}, {REG_REG76, 0xe1},
  {0x4c, 0}, {0x77, 0x01},
  {REG_COM13, 0x48}, {0x4b, 0x09},
  {0xc9, 0x60},
  {0x56, 0x40},
  {0x34, 0x11}, {REG_COM11, COM11_EXP|COM11_HZAUTO},
  {0xa4, 0x82}, {0x96, 0},
  {0x97, 0x30}, {0x98, 0x20},
  {0x99, 0x30}, {0x9a, 0x84},
  {0x9b, 0x29}, {0x9c, 0x03},
  {0x9d, 0x4c}, {0x9e, 0x3f},
  {0x78, 0x04},
  {0x79, 0x01}, {0xc8, 0xf0},
  {0x79, 0x0f}, {0xc8, 0x00},
  {0x79, 0x10}, {0xc8, 0x7e},
  {0x79, 0x0a}, {0xc8, 0x80},
  {0x79, 0x0b}, {0xc8, 0x01},
  {0x79, 0x0c}, {0xc8, 0x0f},
  {0x79, 0x0d}, {0xc8, 0x20},
  {0x79, 0x09}, {0xc8, 0x80},
  {0x79, 0x02}, {0xc8, 0xc0},
  {0x79, 0x03}, {0xc8, 0x40},
  {0x79, 0x05}, {0xc8, 0x30},
  {0x79, 0x26},
  {0xff, 0xff},
};

static void errorLed(void) {
  DDRB |= 32;
  while (1) {
    PORTB ^= 32;
    _delay_ms(100);
  }
}

static void twiStart(void) {
  TWCR = _BV(TWINT) | _BV(TWSTA) | _BV(TWEN);
  while (!(TWCR & (1 << TWINT)));
  if ((TWSR & 0xF8) != TW_START) errorLed();
}

static void twiWriteByte(uint8_t DATA, uint8_t type) {
  TWDR = DATA;
  TWCR = _BV(TWINT) | _BV(TWEN);
  while (!(TWCR & (1 << TWINT)));
  if ((TWSR & 0xF8) != type) errorLed();
}

void wrReg(uint8_t reg, uint8_t dat) {
  twiStart();
  twiWriteByte(OV7670_I2C_ADDRESS << 1, TW_MT_SLA_ACK);
  twiWriteByte(reg, TW_MT_DATA_ACK);
  twiWriteByte(dat, TW_MT_DATA_ACK);
  TWCR = (1 << TWINT) | (1 << TWEN) | (1 << TWSTO);
  _delay_ms(1);
}

static uint8_t twiRd(uint8_t nack) {
  if (nack) {
    TWCR = _BV(TWINT) | _BV(TWEN);
    while ((TWCR & _BV(TWINT)) == 0);
    if ((TWSR & 0xF8) != TW_MR_DATA_NACK) errorLed();
  } else {
    TWCR = _BV(TWINT) | _BV(TWEN) | _BV(TWEA);
    while ((TWCR & _BV(TWINT)) == 0);
    if ((TWSR & 0xF8) != TW_MR_DATA_ACK) errorLed();
  }
  return TWDR;
}

uint8_t rdReg(uint8_t reg) {
  uint8_t dat;
  twiStart();
  twiWriteByte(OV7670_I2C_ADDRESS << 1, TW_MT_SLA_ACK);
  twiWriteByte(reg, TW_MT_DATA_ACK);
  TWCR = (1 << TWINT) | (1 << TWEN) | (1 << TWSTO);
  _delay_ms(1);
  twiStart();
  twiWriteByte((OV7670_I2C_ADDRESS << 1) | 1, TW_MR_SLA_ACK);
  dat = twiRd(1);
  TWCR = (1 << TWINT) | (1 << TWEN) | (1 << TWSTO);
  _delay_ms(1);
  return dat;
}

static void wrSensorRegs8_8(const struct regval_list reglist[]) {
  const struct regval_list *next = reglist;
  for (;;) {
    uint8_t reg_addr = pgm_read_byte(&next->reg_num);
    uint8_t reg_val = pgm_read_byte(&next->value);
    if ((reg_addr == 255) && (reg_val == 255)) break;
    wrReg(reg_addr, reg_val);
    next++;
  }
}

void setColorSpace(enum COLORSPACE color) {
  switch (color) {
    case YUV422:
      wrSensorRegs8_8(yuv422_ov7670);
      break;
    case RGB565:
    case BAYER_RGB:
      break;
  }
}

void setRes(enum RESOLUTION res) {
  switch (res) {
    case QQVGA:
      wrReg(REG_COM3, 4);
      wrSensorRegs8_8(qqvga_ov7670);
      break;
    default:
      break;
  }
}

void camInit(void) {
  wrReg(0x12, 0x80);
  _delay_ms(100);
  wrSensorRegs8_8(ov7670_default_regs);
  wrReg(REG_COM10, 32);
}
