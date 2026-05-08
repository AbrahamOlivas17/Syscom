import cv2
import serial
import time
import numpy as np
from ultralytics import YOLO

# ==========================================
# 1. CONFIGURACIÓN INICIAL
# ==========================================
model = YOLO('yolov8n.pt')
url_camara = "rtsp://admin:Syscom2026@169.254.89.236:554/Streaming/Channels/102"
cap = cv2.VideoCapture(url_camara)

try:
    arduino = serial.Serial('COM3', 9600, timeout=1)
    time.sleep(2)
except Exception as e:
    arduino = None
    print(f"Sin Arduino: {e}")

# ==========================================
# 2. ZONAS
# ==========================================
ZONAS = {
    "Norte_hacia_interseccion": [323, 5,   368, 80],
    "Norte_desde_interseccion": [280, 4,   316, 78],
    "Sur_hacia_interseccion":   [314, 159, 459, 337],
    "Sur_desde_interseccion":   [171, 153, 310, 353],
    "Este_hacia_interseccion":  [364, 67,  444, 109],
    "Este_desde_interseccion":  [368, 111, 452, 161],
    "Oeste_hacia_interseccion": [193, 63,  280, 110],
    "Oeste_desde_interseccion": [191, 112, 280, 157],
}

ZONAS_ACTIVAS = [
    "Norte_hacia_interseccion",
    "Sur_hacia_interseccion",
    "Este_hacia_interseccion",
    "Oeste_hacia_interseccion",
]

# ==========================================
# 3. FUNCIONES DE DIBUJO
# ==========================================

# Guarda los bounding boxes de autos por zona para dibujarlos
autos_por_zona = {z: [] for z in ZONAS}

def dibujar_zonas(frame, conteos):
    """Zonas con color adaptativo + bounding boxes amarillos de autos dentro."""
    for nombre, coords in ZONAS.items():
        x1, y1, x2, y2 = coords
        activa = nombre in ZONAS_ACTIVAS
        n = conteos.get(nombre, 0)

        if not activa:
            color = (100, 100, 100)   # gris  — zona de salida
        elif n == 0:
            color = (0, 200, 0)       # verde — libre
        elif n <= 2:
            color = (0, 165, 255)     # naranja — moderado
        else:
            color = (0, 0, 220)       # rojo  — congestionado

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        if activa:
            label = nombre.split("_")[0]
            cv2.putText(frame, f"{label}: {n}",
                        (x1 + 2, y1 + 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

        # Bounding boxes amarillos de cada auto dentro de esta zona
        for (ax1, ay1, ax2, ay2) in autos_por_zona.get(nombre, []):
            cv2.rectangle(frame, (ax1, ay1), (ax2, ay2), (255, 255, 0), 1)


def dibujar_panel(frame, conteos):
    """Panel 'COLAS:' arriba a la izquierda con barras."""
    y = 20
    cv2.putText(frame, "COLAS:", (10, y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    for nombre in ZONAS_ACTIVAS:
        y += 17
        n = conteos.get(nombre, 0)
        lado = nombre.split("_")[0]
        barras = "|" * n
        cv2.putText(frame, f"  {lado}: {barras} ({n})",
                    (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 255, 200), 1)


# ==========================================
# 4. LOOP PRINCIPAL
# ==========================================
print("✅ Monitor iniciado | Q = salir")

t_anterior = time.time()
conteos    = {z: 0 for z in ZONAS}

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Detección YOLO — solo clase 2 (car)
    results = model(frame, conf=0.35, classes=[2], stream=True)

    # Resetear conteos y autos por zona cada frame
    conteos = {z: 0 for z in ZONAS}
    for z in autos_por_zona:
        autos_por_zona[z] = []

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            confianza = float(box.conf[0])
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

            # Cuadro azul con confianza sobre cada auto detectado
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
            cv2.putText(frame, f"Car {confianza:.2f}",
                        (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 0, 0), 1)

            # Ver en qué zona cae el centro del auto
            for nombre, (zx1, zy1, zx2, zy2) in ZONAS.items():
                if zx1 < cx < zx2 and zy1 < cy < zy2:
                    conteos[nombre] += 1
                    autos_por_zona[nombre].append((x1, y1, x2, y2))
                    # Punto rojo confirmando que fue contado
                    cv2.circle(frame, (cx, cy), 5, (0, 0, 255), -1)

    # Dibujar zonas con color adaptativo
    dibujar_zonas(frame, conteos)

    # Panel de colas arriba a la izquierda
    dibujar_panel(frame, conteos)

    # FPS arriba a la derecha
    ahora = time.time()
    fps = 1 / max(ahora - t_anterior, 0.001)
    t_anterior = ahora
    cv2.putText(frame, f"FPS:{fps:.0f}",
                (frame.shape[1] - 65, 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

    # ── Enviar al Arduino ──
    if arduino:
        norte = conteos["Norte_hacia_interseccion"]
        sur   = conteos["Sur_hacia_interseccion"]
        este  = conteos["Este_hacia_interseccion"]
        oeste = conteos["Oeste_hacia_interseccion"]
        cadena = f"R1:{norte},R2:{sur},M1:{este},M2:{oeste},N:0\n"
        try:
            arduino.write(cadena.encode())
            print(f"Arduino <- {cadena.strip()}")
        except:
            pass

    cv2.imshow("Monitor de Trafico Inteligente - Chihuahua", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
if arduino:
    arduino.close()
cv2.destroyAllWindows()