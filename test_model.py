import cv2
import numpy as np
import serial
import time
import threading
import base64
import json
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from ultralytics import YOLO
from PIL import Image

# ==========================================
# LOAD MODEL
# ==========================================
model = YOLO("best.pt")
classes = ["apple", "banana", "capsicum", "carrot", "onion", "potato", "tomato"]
colors_hex = ["#FF5050", "#FFC800", "#00C864", "#0096FF", "#C800FF", "#8B5A2B", "#FF6464"]
colors_cv = [(255,80,80),(255,200,0),(0,200,100),(0,150,255),(200,0,255),(139,90,43),(255,100,100)]

# OV7670 settings
OV_WIDTH = 160
OV_HEIGHT = 120
OV_FRAME_BYTES = OV_WIDTH * OV_HEIGHT * 2
OV_BAUD = 1000000

# ==========================================
# CAMERA SELECTION
# ==========================================
print("\n===== CAMERA SELECTION =====")
print("0 - Built-in / USB Webcam (COM4 for Arduino LCD only)")
print("1 - OV7670 via Arduino (separate serial port)")
cam_choice = input("\nEnter camera number (default 0): ").strip()
use_ov7670 = cam_choice == "1"

# ==========================================
# SERIAL PORTS
# ==========================================
arduino_lcd = None     # For LCD display (COM4)
arduino_ov = None      # For OV7670 camera

if use_ov7670:
    ov_port = input("Enter OV7670 serial port (e.g. COM5): ").strip()
    try:
        arduino_ov = serial.Serial(ov_port, OV_BAUD, timeout=10)
        time.sleep(0.5)
        arduino_ov.reset_input_buffer()
        print(f"OV7670 connected on {ov_port}!")
    except Exception as e:
        print(f"OV7670 connection failed: {e}")
        arduino_ov = None

# LCD Arduino (always COM4)
try:
    arduino_lcd = serial.Serial(port="COM4", baudrate=9600, timeout=1)
    time.sleep(2)
    arduino_lcd.reset_input_buffer()
    arduino_lcd.reset_output_buffer()
    print("Arduino LCD connected on COM4!")
except Exception as e:
    arduino_lcd = None
    print(f"Arduino LCD not connected: {e}")

# ==========================================
# OV7670 FRAME CAPTURE
# ==========================================
def yuv422_to_rgb(raw_bytes):
    yuv = np.frombuffer(raw_bytes, dtype=np.uint8)
    yuv = yuv[:(len(yuv) // 4) * 4]
    yuv = yuv.reshape(-1, 4)
    y0 = yuv[:, 0].astype(np.float32)
    u  = yuv[:, 1].astype(np.float32) - 128
    y1 = yuv[:, 2].astype(np.float32)
    v  = yuv[:, 3].astype(np.float32) - 128

    def to_rgb(y, u, v):
        r = np.clip(y + 1.402 * v, 0, 255)
        g = np.clip(y - 0.344136 * u - 0.714136 * v, 0, 255)
        b = np.clip(y + 1.772 * u, 0, 255)
        return r, g, b

    r0, g0, b0 = to_rgb(y0, u, v)
    r1, g1, b1 = to_rgb(y1, u, v)

    pixels = np.empty((len(yuv) * 2, 3), dtype=np.uint8)
    pixels[0::2] = np.stack([r0, g0, b0], axis=1)
    pixels[1::2] = np.stack([r1, g1, b1], axis=1)
    return pixels

def capture_ov7670_frame():
    if arduino_ov is None:
        return None
    try:
        arduino_ov.reset_input_buffer()

        # Wait for RDY marker
        marker = b""
        deadline = time.time() + 5
        while time.time() < deadline:
            b = arduino_ov.read(1)
            if not b:
                continue
            marker += b
            marker = marker[-3:]
            if marker == b"RDY":
                break
        else:
            print("OV7670: Timeout waiting for RDY")
            return None

        # Read frame
        data = arduino_ov.read(OV_FRAME_BYTES)
        if len(data) < OV_FRAME_BYTES:
            data = data + bytes(OV_FRAME_BYTES - len(data))

        # Convert to RGB
        rgb = yuv422_to_rgb(data)
        img_array = rgb.reshape((OV_HEIGHT, OV_WIDTH, 3))

        # Upscale to 640x480 for YOLO
        img_pil = Image.fromarray(img_array, "RGB")
        img_pil = img_pil.resize((640, 480), Image.BILINEAR)
        frame = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        return frame

    except Exception as e:
        print(f"OV7670 capture error: {e}")
        return None

# ==========================================
# REGULAR WEBCAM
# ==========================================
cap = None
if not use_ov7670:
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# ==========================================
# SHARED STATE
# ==========================================
state = {
    "detected": "—",
    "confidence": 0.0,
    "scores": [0.0] * len(classes),
    "frame_b64": "",
    "graph_b64": "",
}
state_lock = threading.Lock()

# ==========================================
# SEND TO LCD
# ==========================================
def send_to_lcd(class_name):
    if arduino_lcd:
        try:
            arduino_lcd.write((class_name + "\n").encode("utf-8"))
            arduino_lcd.flush()
            time.sleep(0.3)
        except Exception as e:
            print(f"LCD error: {e}")

# ==========================================
# DRAW GRAPH
# ==========================================
def draw_graph(scores, detected):
    graph = np.zeros((320, 850, 3), dtype=np.uint8) + 20
    bar_width = 45
    cv2.putText(graph, "Confidence Scores", (280, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (180,220,150), 2)
    for i, (cls, score) in enumerate(zip(classes, scores)):
        x = 15 + i * 118
        bar_height = int(score * 200)
        y_bottom = 260
        y_top = y_bottom - bar_height
        cv2.rectangle(graph, (x, y_top), (x + bar_width, y_bottom), colors_cv[i], -1)
        cv2.rectangle(graph, (x, y_top), (x + bar_width, y_bottom), (255,255,255), 1)
        if score > 0:
            cv2.putText(graph, f"{score:.2f}", (x, y_top - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255,255,255), 1)
        cv2.putText(graph, cls, (x, y_bottom + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (180,220,150), 1)
    if detected in ("NULL", "—"):
        cv2.putText(graph, "No object detected", (270, 305),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (80,80,255), 2)
    else:
        cv2.putText(graph, f"Result: {detected}", (270, 305),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, (100,255,150), 2)
    return graph

# ==========================================
# WEBPAGE HTML
# ==========================================
HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Agri Vision — Quality Sorting</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');
  :root {
    --bg: #080e08; --surface: #0d1a0d; --card: #111f11;
    --border: #1e3a1e; --green: #6fcf4a; --green-dim: #3a6b28;
    --text: #d4e8c8; --muted: #4a6b40; --white: #f0f8ec;
    --red: #ff4d4d;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: var(--bg); color: var(--text); font-family: 'Space Grotesk', sans-serif; min-height: 100vh; }
  header { display: flex; align-items: center; justify-content: space-between; padding: 20px 32px; border-bottom: 1px solid var(--border); background: var(--surface); }
  .logo { display: flex; align-items: center; gap: 12px; }
  .logo-icon { width: 36px; height: 36px; background: var(--green); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 18px; }
  .logo-text { font-family: 'Space Mono', monospace; font-size: 16px; font-weight: 700; color: var(--white); }
  .logo-sub { font-size: 11px; color: var(--muted); letter-spacing: 1px; text-transform: uppercase; }
  .status-pill { display: flex; align-items: center; gap: 8px; background: var(--card); border: 1px solid var(--border); border-radius: 20px; padding: 6px 14px; font-size: 12px; color: var(--muted); }
  .status-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); animation: pulse 2s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }
  main { max-width: 1200px; margin: 0 auto; padding: 28px 24px; display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .result-hero { grid-column: 1/-1; background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 28px 32px; display: flex; align-items: center; justify-content: space-between; }
  .result-eyebrow { font-size: 11px; letter-spacing: 2px; text-transform: uppercase; color: var(--muted); margin-bottom: 8px; font-family: 'Space Mono', monospace; }
  .result-class { font-family: 'Space Mono', monospace; font-size: 52px; font-weight: 700; color: var(--green); letter-spacing: -2px; line-height: 1; text-transform: uppercase; transition: color 0.3s; }
  .result-class.null { color: var(--red); }
  .result-conf { margin-top: 10px; font-size: 14px; color: var(--muted); }
  .result-conf span { color: var(--text); font-weight: 600; }
  .lcd-mock { background: #0a1a0a; border: 2px solid #1a3a1a; border-radius: 10px; padding: 16px 24px; min-width: 240px; }
  .lcd-row { font-family: 'Space Mono', monospace; font-size: 16px; color: #00e860; letter-spacing: 3px; line-height: 1.8; text-shadow: 0 0 8px rgba(0,232,96,0.4); }
  .lcd-label { font-size: 10px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; margin-top: 10px; text-align: center; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 16px; overflow: hidden; }
  .card-header { padding: 14px 18px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; }
  .card-title { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1.5px; color: var(--muted); font-family: 'Space Mono', monospace; }
  .card-badge { font-size: 10px; background: var(--green-dim); color: var(--green); border-radius: 4px; padding: 2px 8px; font-family: 'Space Mono', monospace; }
  .card img { width: 100%; display: block; }
  .bars-section { grid-column: 1/-1; background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 20px 24px; }
  .bars-title { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1.5px; color: var(--muted); font-family: 'Space Mono', monospace; margin-bottom: 20px; }
  .bars-grid { display: flex; gap: 12px; align-items: flex-end; height: 140px; }
  .bar-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; justify-content: flex-end; }
  .bar-val { font-family: 'Space Mono', monospace; font-size: 10px; color: var(--text); }
  .bar-fill { width: 100%; border-radius: 4px 4px 0 0; min-height: 3px; transition: height 0.4s ease; }
  .bar-name { font-size: 10px; color: var(--muted); text-align: center; margin-top: 4px; }
  footer { text-align: center; padding: 16px; font-size: 11px; color: var(--muted); border-top: 1px solid var(--border); font-family: 'Space Mono', monospace; }
</style>
</head>
<body>
<header>
  <div class="logo">
    <div class="logo-icon">🌿</div>
    <div>
      <div class="logo-text">AGRI VISION</div>
      <div class="logo-sub">Quality Sorting System</div>
    </div>
  </div>
  <div class="status-pill">
    <div class="status-dot"></div>
    Live Detection Active
  </div>
</header>
<main>
  <div class="result-hero">
    <div>
      <div class="result-eyebrow">Last Detection</div>
      <div class="result-class" id="result-class">—</div>
      <div class="result-conf" id="result-conf">Hold an item and press <strong>SPACE</strong></div>
    </div>
    <div>
      <div class="lcd-mock">
        <div class="lcd-row" id="lcd-line1">Fruit Detect</div>
        <div class="lcd-row" id="lcd-line2">Ready...    </div>
      </div>
      <div class="lcd-label">Arduino LCD Preview</div>
    </div>
  </div>
  <div class="card">
    <div class="card-header">
      <span class="card-title">Camera Feed</span>
      <span class="card-badge" id="cam-badge">LIVE</span>
    </div>
    <img id="cam-img" src="/frame" alt="Camera">
  </div>
  <div class="card">
    <div class="card-header">
      <span class="card-title">Detection Graph</span>
      <span class="card-badge">YOLOv8</span>
    </div>
    <img id="graph-img" src="/graph" alt="Graph">
  </div>
  <div class="bars-section">
    <div class="bars-title">Per-Class Confidence</div>
    <div class="bars-grid" id="bars"></div>
  </div>
</main>
<footer>YOLOv8 Nano · Arduino Uno · 16×2 LCD · OV7670 / USB Webcam · Agriculture Quality Sorting</footer>
<script>
  const classes = ["apple","banana","capsicum","carrot","onion","potato","tomato"];
  const colors  = ["#FF5050","#FFC800","#00C864","#0096FF","#C800FF","#8B5A2B","#FF6464"];
  async function update() {
    try {
      const r = await fetch('/api');
      const d = await r.json();
      const rc = document.getElementById('result-class');
      rc.textContent = d.detected;
      rc.className = 'result-class' + (d.detected === 'NULL' || d.detected === '—' ? ' null' : '');
      document.getElementById('result-conf').innerHTML =
        (d.detected === 'NULL' || d.detected === '—')
          ? 'Hold an item and press <strong>SPACE</strong>'
          : 'Confidence: <span>' + (d.confidence * 100).toFixed(1) + '%</span>';
      document.getElementById('lcd-line1').textContent =
        (d.detected === 'NULL' || d.detected === '—') ? 'No Fruit    ' : 'Detected:   ';
      document.getElementById('lcd-line2').textContent =
        (d.detected === 'NULL' || d.detected === '—') ? 'Detected    ' : d.detected.padEnd(12,' ');
      const bars = document.getElementById('bars');
      bars.innerHTML = classes.map((cls, i) => {
        const pct = Math.round(d.scores[i] * 100);
        const h = Math.max(pct * 1.2, 3);
        return '<div class="bar-item">' +
          '<div class="bar-val">' + (pct > 0 ? pct + '%' : '') + '</div>' +
          '<div class="bar-fill" style="height:' + h + 'px;background:' + colors[i] + ';"></div>' +
          '<div class="bar-name">' + cls + '</div></div>';
      }).join('');
      document.getElementById('cam-img').src = '/frame?' + Date.now();
      document.getElementById('graph-img').src = '/graph?' + Date.now();
    } catch(e) {}
    setTimeout(update, 800);
  }
  update();
</script>
</body>
</html>"""

# ==========================================
# WEB SERVER
# ==========================================
class WebHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            self.wfile.write(HTML.encode())
        elif self.path.startswith("/api"):
            with state_lock:
                data = {
                    "detected": state["detected"],
                    "confidence": state["confidence"],
                    "scores": state["scores"],
                }
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        elif self.path.startswith("/frame"):
            with state_lock:
                b64 = state["frame_b64"]
            if b64:
                self.send_response(200)
                self.send_header("Content-type", "image/jpeg")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(base64.b64decode(b64))
            else:
                self.send_response(204)
                self.end_headers()
        elif self.path.startswith("/graph"):
            with state_lock:
                b64 = state["graph_b64"]
            if b64:
                self.send_response(200)
                self.send_header("Content-type", "image/jpeg")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(base64.b64decode(b64))
            else:
                self.send_response(204)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

def start_server():
    server = HTTPServer(("localhost", 5000), WebHandler)
    print("🌐 Webpage: http://localhost:5000")
    server.serve_forever()

threading.Thread(target=start_server, daemon=True).start()

# ==========================================
# INIT GRAPH
# ==========================================
init_graph = draw_graph([0.0] * len(classes), "—")
_, gbuf = cv2.imencode(".jpg", init_graph, [cv2.IMWRITE_JPEG_QUALITY, 85])
with state_lock:
    state["graph_b64"] = base64.b64encode(gbuf).decode()

result_text = "Press SPACE to scan"
graph_img = init_graph

print("\nCamera running. SPACE=Scan | Q=Quit")
print("Open http://localhost:5000\n")

# ==========================================
# MAIN LOOP
# ==========================================
current_frame = None

while True:
    # Get frame based on camera type
    if use_ov7670:
        # OV7670: show last frame continuously, capture new on SPACE
        if current_frame is None:
            # Show black frame until first capture
            current_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(current_frame, "Press SPACE to capture from OV7670",
                        (60, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (100,255,150), 2)

        display = current_frame.copy()
        cv2.putText(display, result_text, (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (100,255,150), 2)
        cv2.putText(display, "SPACE=Capture+Scan  Q=Quit", (20, 75),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150,180,150), 1)

    else:
        ret, frame = cap.read()
        if not ret:
            continue
        current_frame = frame
        display = frame.copy()
        cv2.putText(display, result_text, (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (100,255,150), 2)
        cv2.putText(display, "SPACE=Scan  Q=Quit  | localhost:5000", (20, 75),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150,180,150), 1)

    cv2.imshow("Agri Vision Detector", display)
    cv2.imshow("Confidence Graph", graph_img)

    # Update webpage frame
    _, buf = cv2.imencode(".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, 75])
    with state_lock:
        state["frame_b64"] = base64.b64encode(buf).decode()

    key = cv2.waitKey(1) & 0xFF

    if key == ord("q"):
        break

    elif key == ord(" "):
        # For OV7670 capture fresh frame on SPACE
        if use_ov7670:
            print("Capturing from OV7670...")
            frame = capture_ov7670_frame()
            if frame is None:
                print("OV7670 capture failed!")
                result_text = "OV7670 capture failed!"
                continue
            current_frame = frame
            print("Frame captured!")

        print("Scanning...")
        results = model(current_frame, verbose=False, conf=0.25)
        scores = [0.0] * len(classes)
        best_conf = 0.0
        best_class = "NULL"

        for box in results[0].boxes:
            cls_idx = int(box.cls.item())
            conf = float(box.conf.item())
            if 0 <= cls_idx < len(classes):
                if conf > scores[cls_idx]:
                    scores[cls_idx] = conf
                if conf > best_conf:
                    best_conf = conf
                    best_class = classes[cls_idx]

        if best_conf < 0.50:
            best_class = "NULL"
            best_conf = 0.0

        result_text = f"Detected: {best_class} ({best_conf*100:.1f}%)"
        print(result_text)

        graph_img = draw_graph(scores, best_class)
        _, gbuf = cv2.imencode(".jpg", graph_img, [cv2.IMWRITE_JPEG_QUALITY, 85])

        with state_lock:
            state["detected"] = best_class
            state["confidence"] = best_conf
            state["scores"] = scores
            state["graph_b64"] = base64.b64encode(gbuf).decode()

        send_to_lcd(best_class)

# ==========================================
# CLOSE
# ==========================================
if cap:
    cap.release()
cv2.destroyAllWindows()
if arduino_lcd:
    arduino_lcd.close()
if arduino_ov:
    arduino_ov.close()
print("\nProgram closed")