import cv2
import numpy as np

url_camara = "rtsp://admin:Syscom2026@169.254.89.236:554/Streaming/Channels/102"
cap = cv2.VideoCapture(url_camara)
TOLERANCIA = 18


cap = cv2.VideoCapture(url_camara)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

muestras = []
frame = None  # definido aquí para evitar crash al hacer clic antes del loop

def on_click(event, x, y, flags, param):
    global frame
    if event == cv2.EVENT_LBUTTONDOWN:
        if frame is None:
            return
        hsv_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        h, s, v = hsv_frame[y, x]
        muestras.append((int(h), int(s), int(v)))

        bajo = [max(0, h-TOLERANCIA), max(0, s-60), max(0, v-60)]
        alto = [min(180, h+TOLERANCIA), 255, 255]

        print(f"\n🎯 Click en ({x},{y})")
        print(f"   HSV: H={h}  S={s}  V={v}")
        print(f"   bajo = [{bajo[0]}, {bajo[1]}, {bajo[2]}]")
        print(f"   alto = [{alto[0]}, {alto[1]}, {alto[2]}]")

        if h <= TOLERANCIA or h >= 160:
            bajo2 = [max(0, 180-TOLERANCIA), max(0, s-60), max(0, v-60)]
            print(f"   ⚠️  Rojo - agrega también:")
            print(f"   bajo2= [{bajo2[0]}, {bajo2[1]}, {bajo2[2]}]")
            print(f"   alto2= [180, 255, 255]")

cv2.namedWindow("Calibrador - haz clic en cada carrito")
cv2.setMouseCallback("Calibrador - haz clic en cada carrito", on_click)

print("✅ Ventana abierta")
print("👆 Haz clic sobre cada carrito (rojo, rosa, verde, naranja)")
print("   Presiona Q para salir y ver el resumen\n")

while True:
    ret, frame = cap.read()
    if not ret:
        print("❌ No se recibió frame. Verifica la cámara.")
        break

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    mascara_total = np.zeros(hsv.shape[:2], dtype=np.uint8)
    for (h, s, v) in muestras:
        bajo = np.array([max(0, h-TOLERANCIA), max(0, s-60), max(0, v-60)])
        alto = np.array([min(180, h+TOLERANCIA), 255, 255])
        mascara_total = cv2.bitwise_or(mascara_total, cv2.inRange(hsv, bajo, alto))
        if h <= TOLERANCIA or h >= 160:
            bajo2 = np.array([max(0, 180-TOLERANCIA), max(0, s-60), max(0, v-60)])
            mascara_total = cv2.bitwise_or(mascara_total,
                            cv2.inRange(hsv, bajo2, np.array([180, 255, 255])))

    overlay = frame.copy()
    overlay[mascara_total > 0] = [0, 255, 100]
    viz = cv2.addWeighted(frame, 0.55, overlay, 0.45, 0)

    cv2.putText(viz, f"Clicks: {len(muestras)}  |  Q = salir",
                (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    cv2.putText(viz, "Haz clic directo sobre cada carrito",
                (10, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 255, 100), 1)

    cv2.imshow("Calibrador - haz clic en cada carrito", viz)
    cv2.imshow("Mascara", mascara_total)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()

print("\n" + "="*50)
print("📋 RESUMEN - mándame estos valores:")
print("="*50)
for i, (h, s, v) in enumerate(muestras):
    bajo = [max(0, h-TOLERANCIA), max(0, s-60), max(0, v-60)]
    alto = [min(180, h+TOLERANCIA), 255, 255]
    print(f"  carrito_{i+1}: HSV=({h},{s},{v})  bajo={bajo}  alto={alto}")