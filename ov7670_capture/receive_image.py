"""
Receives one QQVGA (160x120) YUV422 frame from the Arduino over serial
and saves it as a PNG. Run this AFTER uploading ov7670_capture.ino.

Install once:
    pip install pyserial numpy pillow

Usage:
    python receive_image.py COM5        (Windows)
    python receive_image.py /dev/ttyUSB0   (Linux/Mac)
"""

import sys
import time
import numpy as np
from PIL import Image
import serial

WIDTH = 160
HEIGHT = 120
BYTES_PER_LINE = WIDTH * 2  # YUV422 = 2 bytes per pixel
FRAME_BYTES = BYTES_PER_LINE * HEIGHT
BAUD = 1000000


def yuv422_to_rgb(raw_bytes):
    """Convert interleaved YUYV bytes to an RGB numpy array."""
    yuv = np.frombuffer(raw_bytes, dtype=np.uint8)
    yuv = yuv[: (len(yuv) // 4) * 4]  # trim to whole YUYV groups
    yuv = yuv.reshape(-1, 4)  # each row: Y0 U Y1 V (or similar order)

    y0 = yuv[:, 0].astype(np.float32)
    u = yuv[:, 1].astype(np.float32) - 128
    y1 = yuv[:, 2].astype(np.float32)
    v = yuv[:, 3].astype(np.float32) - 128

    def yuv_to_rgb_pixel(y, u, v):
        r = y + 1.402 * v
        g = y - 0.344136 * u - 0.714136 * v
        b = y + 1.772 * u
        return np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)

    r0, g0, b0 = yuv_to_rgb_pixel(y0, u, v)
    r1, g1, b1 = yuv_to_rgb_pixel(y1, u, v)

    pixels = np.empty((len(yuv) * 2, 3), dtype=np.uint8)
    pixels[0::2, 0] = r0
    pixels[0::2, 1] = g0
    pixels[0::2, 2] = b0
    pixels[1::2, 0] = r1
    pixels[1::2, 1] = g1
    pixels[1::2, 2] = b1
    return pixels


def main():
    if len(sys.argv) < 2:
        print("Usage: python receive_image.py <serial_port>")
        print("  e.g. python receive_image.py COM5")
        sys.exit(1)

    port = sys.argv[1]
    print(f"Opening {port} @ {BAUD} baud...")
    ser = serial.Serial(port, BAUD, timeout=10)
    time.sleep(0.5)
    ser.reset_input_buffer()

    print("Waiting for 'RDY' marker from Arduino...")
    marker = b""
    while True:
        b = ser.read(1)
        if not b:
            print("Timeout waiting for RDY. Check wiring/baud/port.")
            sys.exit(1)
        marker += b
        marker = marker[-3:]
        if marker == b"RDY":
            break

    print("Marker found. Reading frame data (this may take a little while)...")
    data = ser.read(FRAME_BYTES)
    print(f"Received {len(data)} / {FRAME_BYTES} bytes")

    if len(data) < FRAME_BYTES:
        print("Warning: incomplete frame. Image may be corrupted/cut off.")
        data = data + bytes(FRAME_BYTES - len(data))  # pad so reshape doesn't crash

    rgb = yuv422_to_rgb(data)
    try:
        img_array = rgb.reshape((HEIGHT, WIDTH, 3))
    except ValueError:
        print("Could not reshape into expected frame size. Saving raw dump for debugging.")
        with open("raw_dump.bin", "wb") as f:
            f.write(data)
        sys.exit(1)

    img = Image.fromarray(img_array, "RGB")
    img = img.resize((WIDTH * 4, HEIGHT * 4), Image.NEAREST)  # upscale so it's visible
    out_name = f"capture_{int(time.time())}.png"
    img.save(out_name)
    print(f"Saved: {out_name}")

    ser.close()


if __name__ == "__main__":
    main()
