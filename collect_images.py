import cv2
import os

classes = ['apple', 'banana', 'capsicum', 'carrot', 'onion', 'potato', 'tomato']

print("Which class are you collecting?")
for i, c in enumerate(classes):
    print(f"{i} - {c}")

idx = int(input("Enter number: "))
class_name = classes[idx]

save_path = f'new_data/{class_name}'
os.makedirs(save_path, exist_ok=True)

cap = cv2.VideoCapture(0)
count = 0

print(f"\nCollecting images for: {class_name}")
print("Hold the fruit in front of webcam")
print("Press SPACE to capture. Press Q to quit.\n")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    display = frame.copy()
    cv2.putText(display, f'Class: {class_name}', (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
    cv2.putText(display, f'Captured: {count}/30', (20, 80),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,255), 2)
    cv2.putText(display, 'SPACE=Capture  Q=Quit', (20, 120),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,0), 1)

    if count >= 30:
        cv2.putText(display, 'DONE! Press Q', (20, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)

    cv2.imshow('Collect Images', display)

    key = cv2.waitKey(1)
    if key == ord(' ') and count < 30:
        filename = f'{save_path}/{class_name}_{count}.jpg'
        cv2.imwrite(filename, frame)
        count += 1
        print(f"Saved {count}/30")
    elif key == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print(f"\nDone! Collected {count} images for {class_name}")
print("Run again for next class.")