import cv2
import numpy as np
import serial
import time

url_camara = "rtsp://admin:Syscom2026@169.254.89.236:554/Streaming/Channels/102"
cap = cv2.VideoCapture(url_camara)

cap = cv2.VideoCapture(url_camara)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

try:
    arduino = serial.Serial('COM3', 9600, timeout=1)
    time.sleep(2)
    print("✅ Arduino conectado en COM3")
except Exception as e:
    arduino = None
    print(f"⚠️  Sin Arduino: {e}")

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
# 3. RANGOS HSV DE TUS CARRITOS
# ==========================================
RANGOS_COLOR = [
    # Naranja / rojo claro  (carrito_1: H=6)
    (np.array([0,  150, 163]), np.array([24, 255, 255])),
    # Rojo oscuro / rosa    (carrito_2: H=173)
    (np.array([155, 165, 91]), np.array([180, 255, 255])),
    # TODO: verde  → descomenta y llena cuando lo calibres
    # (np.array([bajo_H, bajo_S, bajo_V]), np.array([alto_H, 255, 255])),
    # TODO: rosa claro → descomenta y llena cuando lo calibres
    # (np.array([bajo_H, bajo_S, bajo_V]), np.array([alto_H, 255, 255])),
]

AREA_MINIMA = 300  # px² — sube si detecta ruido, baja si no detecta carritos

# ==========================================
# 4. FUNCIONES
# ==========================================
def construir_mascara(hsv):
    mascara = np.zeros(hsv.shape[:2], dtype=np.uint8)
    for bajo, alto in RANGOS_COLOR:
        mascara = cv2.bitwise_or(mascara, cv2.inRange(hsv, bajo, alto))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_OPEN,  kernel, iterations=1)
    mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, kernel, iterations=2)
    return mascara


def contar_zona(mascara, coords):
    x1, y1, x2, y2 = coords
    recorte = mascara[y1:y2, x1:x2]
    contornos, _ = cv2.findContours(recorte, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [c for c in contornos if cv2.contourArea(c) > AREA_MINIMA]


def dibujar_zonas(frame, conteos, mascara):
    for nombre, coords in ZONAS.items():
        x1, y1, x2, y2 = coords
        activa = nombre in ZONAS_ACTIVAS
        n = conteos.get(nombre, 0)

        if not activa:
            color = (100, 100, 100)   # gris   — zona de salida
        elif n == 0:
            color = (0, 200, 0)       # verde  — libre
        elif n <= 2:
            color = (0, 165, 255)     # naranja — moderado
        else:
            color = (0, 0, 220)       # rojo   — congestionado

        # Marco de zona
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        if activa:
            label = nombre.split("_")[0]
            cv2.putText(frame, f"{label}: {n}",
                        (x1 + 2, y1 + 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

        # Bounding box amarillo + punto rojo en cada auto dentro de la zona
        if activa and n > 0:
            autos = contar_zona(mascara, coords)
            for c in autos:
                cx, cy, cw, ch = cv2.boundingRect(c)
                ax1, ay1 = x1 + cx, y1 + cy
                ax2, ay2 = ax1 + cw, ay1 + ch
                cv2.rectangle(frame, (ax1, ay1), (ax2, ay2), (255, 255, 0), 1)
                cv2.putText(frame, "Car",
                            (ax1, ay1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 0), 1)
                centro_x = (ax1 + ax2) // 2
                centro_y = (ay1 + ay2) // 2
                cv2.circle(frame, (centro_x, centro_y), 5, (0, 0, 255), -1)


def dibujar_panel(frame, conteos):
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
# 5. LOOP PRINCIPAL
# ==========================================
if not cap.isOpened():
    print("❌ No se pudo abrir la cámara. Cambia CAMARA = 0 o 2")
    exit()

print("✅ Monitor iniciado | Q = salir | M = ver máscara")

mostrar_mascara = False
t_anterior      = time.time()
conteos         = {z: 0 for z in ZONAS}

while True:
    ret, frame = cap.read()
    if not ret:
        break

    hsv    = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mascara = construir_mascara(hsv)

    # Contar autos por zona
    conteos = {}
    for nombre, coords in ZONAS.items():
        conteos[nombre] = len(contar_zona(mascara, coords))

    # Dibujar zonas, bounding boxes y panel
    dibujar_zonas(frame, conteos, mascara)
    dibujar_panel(frame, conteos)

    # FPS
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

    if mostrar_mascara:
        cv2.imshow("Mascara de color", mascara)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    elif key == ord('m'):
        mostrar_mascara = not mostrar_mascara
        if not mostrar_mascara:
            cv2.destroyWindow("Mascara de color")

# ── Cierre ──
print("\n📊 Último conteo:")
for nombre in ZONAS_ACTIVAS:
    print(f"  {nombre}: {conteos.get(nombre, 0)} autos")

cap.release()
if arduino:
    arduino.close()
cv2.destroyAllWindows()