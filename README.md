# 🌿 Agri Vision — Quality Sorting System

Agri Vision is an agricultural object sorting and quality detection system powered by **YOLOv8 Nano**, running on an **Arduino UNO** with an **OV7670 Camera module**, a local web dashboard, and a **16x2 LCD display** for output.

---

## 📁 Repository Structure

```
ov7670_final/
├── test_model.py              # Main Python script (run this)
├── best.pt                    # Pre-trained YOLOv8 detection model
├── diagnose_serial.py         # Troubleshooting utility to diagnose serial connections
├── collect_images.py          # Script to capture and categorize image data
├── find_camera.py             # Script to identify your webcam index
├── test_webcam.py             # Simple webcam capture test
├── new_data/                  # Directory where captured training images are stored
├── lcd_display/
│   └── lcd_display.ino        # Sketch to upload to your LCD Arduino (COM12)
└── ov7670_capture/
    ├── ov7670_capture.ino     # Sketch to upload to your Camera Arduino (COM9)
    ├── ov7670.h               # OV7670 register configurations
    ├── ov7670.cpp             # SCCB / I2C camera initialization routines
    └── receive_image.py       # Standalone serial image capture receiver
```

---

## 🔌 Hardware Wiring Guide

### Camera Arduino (COM9) to OV7670 (No FIFO)
* **Power**: Connect **`3.3V`** to the camera's `3.3V` VCC pin, and **`GND`** to `GND`. (Do NOT connect the camera to 5V as it will damage the sensor).
* **I2C / SCCB bus**: Connect **`SIOC`** to **`A5`** and **`SIOD`** to **`A4`** (Note: Use 4.7k–10k pull-up resistors to `3.3V` for stable communications).
* **Sync pins**: Connect **`VSYNC`** to **`Digital Pin 3`** and **`PCLK`** to **`Digital Pin 2`**.
* **Pixel clock**: Connect **`XCLK`** to **`Digital Pin 11`** (Must go through a 5V to 3.3V level shifter or 100-ohm resistor).
* **Data Bus**:
  * `D0` → `A0`
  * `D1` → `A1`
  * `D2` → `A2`
  * `D3` → `A3`
  * `D4` → `Digital Pin 4`
  * `D5` → `Digital Pin 5`
  * `D6` → `Digital Pin 6`
  * `D7` → `Digital Pin 7`
* **Control**: Tie **`RESET`** high to `3.3V` and **`PWDN`** low to `GND`.

### LCD Arduino (COM12) to 16x2 I2C LCD
* **VCC** → `5V` (or `3.3V` depending on module)
* **GND** → `GND`
* **SDA** → `A4`
* **SCL** → `A5`

---

## 🛠️ Software Setup Guide

### 1. Arduino IDE Setup

#### Camera Arduino
1. Open the Arduino IDE.
2. Load [ov7670_capture.ino](ov7670_capture/ov7670_capture.ino).
3. Connect your Camera Arduino, select its port (default **`COM9`**), and click **Upload**.

#### LCD Arduino
1. In the Arduino IDE, open **Sketch → Include Library → Manage Libraries...** (or click the Library Manager icon on the left).
2. Search for **`LiquidCrystal I2C`** (by **Frank de Brabander**) and install it.
3. Load [lcd_display.ino](lcd_display/lcd_display.ino).
4. Connect your LCD Arduino, select its port (default **`COM12`**), and click **Upload**.
5. Adjust the contrast dial (potentiometer) on the back of the LCD module if the screen is blank or displays black blocks. It should read `"Agri Vision Ready..."`.

---

### 2. Python Environment Setup

Install the required packages:
```powershell
pip install pyserial opencv-python numpy pillow ultralytics
```

---

## 🚀 Running the Dashboard

1. Make sure both Arduinos are connected to the PC.
2. Close any open Arduino Serial Monitors (otherwise ports will be locked).
3. Run the main script:
   ```powershell
   python test_model.py
   ```
4. Choose your options (you can just press **Enter** to accept the defaults!):
   * **Camera selection**: Enter `1` to use the OV7670 Camera (defaults to **`COM9`**), or `0` for your USB Webcam.
   * **Use LCD**: Press **Enter** (defaults to `y`, connecting to **`COM12`**).
5. Open your web browser and go to **[http://localhost:5000](http://localhost:5000)** to view the live video stream, detection score charts, and sorting results.
6. Press **`SPACE`** in the video window to run the YOLOv8 model on the current frame. The results will immediately show in the browser and write directly to your 16x2 LCD!
7. Press **`Q`** to close the program safely.

---

## 🔍 Troubleshooting

### 1. "Timeout waiting for RDY" (Camera)
* Check if you entered the correct COM port.
* Check the built-in yellow/green **"L" LED** on your Camera Arduino:
  * **Flashing fast (5x a second)**: The board is stuck in `setup()`. Check your wiring, especially **`SIOC (A5)`**, **`SIOD (A4)`**, and **`XCLK (Pin 11)`**. The Arduino cannot communicate with the camera.
  * **Not flashing**: The board is not running `ov7670_capture.ino` or is locked. Try pressing the red **RESET** button on the Arduino board.

### 2. "LiquidCrystal_I2C.h: No such file or directory"
* Re-read the Library Manager instructions above. Make sure the topic and type filters in the manager are set to `All` so the library is visible.
* Alternatively, download the library ZIP file from [here](https://github.com/johnrickman/LiquidCrystal_I2C/archive/refs/heads/master.zip) and install it via **Sketch → Include Library → Add .ZIP Library...**.

### 3. Black Blocks / Blank Screen on the LCD
* The default I2C address is set to `0x3F` in `lcd_display.ino`. If your screen displays blocks, open the sketch, change `0x3F` to `0x27` on line 20, and re-upload.
* Gently turn the blue potentiometer dial on the back of the I2C LCD backpack with a screwdriver to adjust the contrast until the text appears.