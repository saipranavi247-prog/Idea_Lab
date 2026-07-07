import serial
import time
import sys

def test_lcd():
    print("=== Arduino LCD Serial Test ===")
    port = input("Enter LCD COM port (e.g. COM12): ").strip()
    if not port:
        print("No port entered. Exiting.")
        return

    try:
        print(f"Connecting to {port} at 9600 baud...")
        # Open serial port
        ser = serial.Serial(port, 9600, timeout=1)
        time.sleep(2) # Wait for Arduino to reset
        
        while True:
            text = input("\nEnter text to display (or 'q' to quit): ").strip()
            if text.lower() == 'q':
                break
                
            print(f"Sending: '{text}'")
            ser.write((text + "\n").encode('utf-8'))
            ser.flush()
            
        ser.close()
        print("Closed connection.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_lcd()
