import serial
import serial.tools.list_ports
import sys
import time

def diagnose():
    print("=== SERIAL DIAGNOSTIC UTILITY ===")
    
    # List all available ports
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("[ERROR] No serial ports detected! Please check your USB connections.")
        return
        
    print("\nDetected Serial Ports:")
    for p in ports:
        print(f"  - {p.device} ({p.description})")
        
    port_choice = input("\nEnter the camera serial port to diagnose (e.g. COM5): ").strip()
    if not port_choice:
        print("[ERROR] No port selected.")
        return
        
    baud_rate = 1_000_000
    print(f"\nOpening {port_choice} at {baud_rate} baud...")
    
    try:
        ser = serial.Serial(port_choice, baud_rate, timeout=3)
        time.sleep(1) # Let connection initialize
        ser.reset_input_buffer()
        print(f"[OK] Port {port_choice} opened successfully.")
        print("Listening for data... (Press Ctrl+C to stop)")
        
        start_time = time.time()
        buffer = b""
        rdy_count = 0
        total_bytes = 0
        
        while time.time() - start_time < 8:
            data = ser.read(ser.in_waiting or 1)
            if data:
                buffer += data
                total_bytes += len(data)
                
                # Check for RDY marker
                if b"RDY" in buffer:
                    rdy_count += buffer.count(b"RDY")
                    buffer = buffer.split(b"RDY")[-1] # keep remainder
                    
            time.sleep(0.01)
            
        print("\n--- Diagnostic Results ---")
        print(f"Total bytes received: {total_bytes} bytes")
        print(f"'RDY' markers found:  {rdy_count}")
        
        if total_bytes == 0:
            print("\n[DIAGNOSIS] Zero bytes received. Possible causes:")
            print("1. The Arduino on this port is NOT running the 'ov7670_capture.ino' sketch.")
            print("2. The Arduino is on a different COM port (remember, the LCD is on COM9, so the camera must be on a different port).")
            print("3. The Arduino is reset/stuck. Try pressing the red RESET button on the Arduino board.")
        elif rdy_count == 0:
            print("\n[DIAGNOSIS] Received bytes, but NO 'RDY' markers found. Possible causes:")
            print("1. Baud rate mismatch. Check if the Arduino code is set to 1000000 baud.")
            print("2. The Arduino uploaded is different (e.g., uploading the LCD sketch to this board by mistake).")
        elif rdy_count > 0 and total_bytes < 1000:
            print("\n[DIAGNOSIS] 'RDY' marker found, but very little data followed. Possible causes:")
            print("1. Camera wiring is incorrect or loose. The Arduino is stuck waiting for VSYNC/PCLK signals from the camera.")
            print("2. Verify that Pin 3 (VSYNC) and Pin 2 (PCLK) are connected properly to the camera.")
        else:
            print("\n[DIAGNOSIS] Data stream looks healthy! The camera is sending frames successfully.")
            
        ser.close()
        
    except Exception as e:
        print(f"\n[ERROR] Could not open port {port_choice}: {e}")
        print("Make sure no other program (like Arduino Serial Monitor or another python instance) is using this port.")

if __name__ == "__main__":
    diagnose()
