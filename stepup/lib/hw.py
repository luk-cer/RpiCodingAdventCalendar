"""hw.py - small shared drivers for the step-up challenges.
Copy this file to your Pico with Thonny (File > Save as > Raspberry Pi Pico)."""
from machine import Pin, I2C, PWM
from neopixel import NeoPixel
import time, struct


def i2c0():
    return I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000)


def oled(i2c):
    from ssd1306 import SSD1306_I2C      # mip.install("ssd1306"), see calendar Day 25
    return SSD1306_I2C(128, 64, i2c)


def ring():
    return NeoPixel(Pin(16), 12)


def strand():
    return NeoPixel(Pin(17), 15)


def wheel(h, level=30):
    """Hue 0-255 to a dim RGB colour. Keep level low to save current."""
    h &= 255
    if h < 85:
        r, g, b = 255 - h * 3, h * 3, 0
    elif h < 170:
        h -= 85
        r, g, b = 0, 255 - h * 3, h * 3
    else:
        h -= 170
        r, g, b = h * 3, 0, 255 - h * 3
    return (r * level // 255, g * level // 255, b * level // 255)


def bar(np, n, colour):
    for i in range(np.n):
        np[i] = colour if i < n else (0, 0, 0)
    np.write()


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def beep(freq=1000, ms=60):
    bz = PWM(Pin(14))
    bz.freq(freq)
    bz.duty_u16(20000)
    time.sleep_ms(ms)
    bz.duty_u16(0)


class Button:
    """Button or switch wired between the pin and GND."""
    def __init__(self, n):
        self.pin = Pin(n, Pin.IN, Pin.PULL_UP)
        self.last = 1
        self.t = time.ticks_ms()

    def down(self):
        return self.pin.value() == 0

    def pressed(self):
        v, now = self.pin.value(), time.ticks_ms()
        if v != self.last and time.ticks_diff(now, self.t) > 30:
            self.last, self.t = v, now
            return v == 0
        return False


class Encoder:
    """KY-040 on CLK=GP19, DT=GP20, SW=GP21."""
    def __init__(self):
        self.clk = Pin(19, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(20, Pin.IN, Pin.PULL_UP)
        self.sw = Button(21)
        self.pos = 0
        self.clk.irq(self._irq, Pin.IRQ_FALLING)

    def _irq(self, _):
        self.pos += 1 if self.dt.value() else -1


class Servo:
    def __init__(self, n=12):
        self.pwm = PWM(Pin(n))
        self.pwm.freq(50)

    def angle(self, a):
        self.pwm.duty_ns(int(500_000 + clamp(a, 0, 180) * 1_900_000 / 180))


class PCA9685:
    def __init__(self, i2c, addr=0x40):
        self.i2c, self.addr = i2c, addr
        self._w(0x00, 0x10)              # sleep so the prescaler can be set
        self._w(0xFE, 121)               # 50 Hz
        self._w(0x00, 0x20)              # wake, auto-increment
        time.sleep_ms(5)

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    def angle(self, ch, a):
        us = 600 + clamp(a, 0, 180) * 1800 / 180
        off = int(us * 4096 / 20000)
        self.i2c.writeto_mem(self.addr, 0x06 + 4 * ch, struct.pack("<HH", 0, off))


class MPU6050:
    def __init__(self, i2c, addr=0x68):
        self.i2c, self.addr = i2c, addr
        i2c.writeto_mem(addr, 0x6B, b"\x00")

    def read(self):
        """(ax, ay, az) in g and (gx, gy, gz) in degrees per second."""
        v = struct.unpack(">hhhhhhh", self.i2c.readfrom_mem(self.addr, 0x3B, 14))
        return tuple(a / 16384 for a in v[0:3]), tuple(g / 131 for g in v[4:7])


class AHT20:
    def __init__(self, i2c, addr=0x38):
        self.i2c, self.addr = i2c, addr
        time.sleep_ms(40)
        i2c.writeto(addr, b"\xBE\x08\x00")
        time.sleep_ms(10)

    def read(self):
        self.i2c.writeto(self.addr, b"\xAC\x33\x00")
        time.sleep_ms(90)
        d = self.i2c.readfrom(self.addr, 7)
        hum = ((d[1] << 12) | (d[2] << 4) | (d[3] >> 4)) * 100 / 1048576
        temp = (((d[3] & 0x0F) << 16) | (d[4] << 8) | d[5]) * 200 / 1048576 - 50
        return temp, hum


class ADS1115:
    def __init__(self, i2c, addr=0x48):
        self.i2c, self.addr = i2c, addr

    def volts(self, ch):
        cfg = 0x8000 | ((4 + ch) << 12) | 0x0200 | 0x0100 | 0x0080 | 0x0003
        self.i2c.writeto_mem(self.addr, 0x01, struct.pack(">H", cfg))
        time.sleep_ms(9)
        return struct.unpack(">h", self.i2c.readfrom_mem(self.addr, 0x00, 2))[0] * 4.096 / 32768


class LCD:
    """16x2 LCD with PCF8574 backpack on I2C1: SDA=GP18, SCL=GP19."""
    def __init__(self, addr=0x27):
        self.i2c, self.addr = I2C(1, sda=Pin(18), scl=Pin(19), freq=100_000), addr
        time.sleep_ms(50)
        for c in (0x33, 0x32, 0x28, 0x0C, 0x06, 0x01):
            self._send(c, 0)
            time.sleep_ms(5)

    def _send(self, byte, rs):
        for nib in (byte & 0xF0, (byte << 4) & 0xF0):
            for en in (0x04, 0x00):
                self.i2c.writeto(self.addr, bytes([nib | rs | en | 0x08]))

    def show(self, line1="", line2=""):
        for start, text in ((0x80, line1), (0xC0, line2)):
            self._send(start, 0)
            for ch in "{:<16}".format(text)[:16]:
                self._send(ord(ch), 1)


def tof8(address=None):
    """8x8 distance sensor. Needs Pimoroni MicroPython and vl53l5cx_firmware.bin on the Pico.
    Returns (sensor, i2c). Use the returned i2c for every other I2C part."""
    import pimoroni_i2c, breakout_vl53l5cx
    i2c = pimoroni_i2c.PimoroniI2C(sda=4, scl=5, baudrate=400_000)
    lpn = Pin(7, Pin.OUT, value=1)
    time.sleep_ms(10)
    s = breakout_vl53l5cx.VL53L5CX(i2c)
    if address:
        s.set_i2c_address(address)
    s.set_resolution(breakout_vl53l5cx.RESOLUTION_8X8)
    s.start_ranging()
    return s, i2c


def frame(sensor):
    """Wait for a new frame: list of 64 distances in mm."""
    while not sensor.data_ready():
        time.sleep_ms(5)
    return list(sensor.get_data().distance)


class BME280:
    def __init__(self, i2c, addr=0x76):
        self.i2c, self.addr = i2c, addr
        rd = lambda reg, n: i2c.readfrom_mem(addr, reg, n)
        (self.T1, self.T2, self.T3, self.P1, self.P2, self.P3, self.P4,
         self.P5, self.P6, self.P7, self.P8, self.P9) = struct.unpack("<HhhHhhhhhhhh", rd(0x88, 24))
        self.H1 = rd(0xA1, 1)[0]
        e = rd(0xE1, 7)
        self.H2 = struct.unpack("<h", e[0:2])[0]
        self.H3 = e[2]
        h4 = (e[3] << 4) | (e[4] & 0x0F)
        h5 = (e[5] << 4) | (e[4] >> 4)
        self.H4 = h4 - 4096 if h4 & 0x800 else h4
        self.H5 = h5 - 4096 if h5 & 0x800 else h5
        self.H6 = e[6] - 256 if e[6] > 127 else e[6]
        i2c.writeto_mem(addr, 0xF2, b"\x01")
        i2c.writeto_mem(addr, 0xF4, b"\x27")
        i2c.writeto_mem(addr, 0xF5, b"\xA0")
        time.sleep_ms(50)

    def read(self):
        """Returns (temperature °C, pressure hPa, humidity %RH)."""
        d = self.i2c.readfrom_mem(self.addr, 0xF7, 8)
        adc_p = (d[0] << 12) | (d[1] << 4) | (d[2] >> 4)
        adc_t = (d[3] << 12) | (d[4] << 4) | (d[5] >> 4)
        adc_h = (d[6] << 8) | d[7]

        v1 = (adc_t / 16384 - self.T1 / 1024) * self.T2
        v2 = (adc_t / 131072 - self.T1 / 8192) ** 2 * self.T3
        t_fine = v1 + v2
        temp = t_fine / 5120

        v1 = t_fine / 2 - 64000
        v2 = v1 * v1 * self.P6 / 32768 + v1 * self.P5 * 2
        v2 = v2 / 4 + self.P4 * 65536
        v1 = (self.P3 * v1 * v1 / 524288 + self.P2 * v1) / 524288
        v1 = (1 + v1 / 32768) * self.P1
        pres = 0
        if v1:
            p = (1048576 - adc_p - v2 / 4096) * 6250 / v1
            pres = p + (self.P9 * p * p / 2147483648 + p * self.P8 / 32768 + self.P7) / 16

        h = t_fine - 76800
        h = (adc_h - (self.H4 * 64 + self.H5 / 16384 * h)) * (
            self.H2 / 65536 * (1 + self.H6 / 67108864 * h * (1 + self.H3 / 67108864 * h)))
        h = h * (1 - self.H1 * h / 524288)
        return temp, pres / 100, max(0, min(100, h))
