import cv2
import numpy as np
import json

url_camara = "rtsp://admin:Syscom2026@169.254.89.236:554/Streaming/Channels/102"
cap = cv2.VideoCapture(url_camara)
ret, frame_base = cap.read()
cap.release()

if not ret:
    print("❌ No se pudo abrir la cámara. Cambia CAMARA = 0 o 2")
    exit()

# Nombres de las zonas que vas a dibujar
# Cada calle tiene 2 sentidos = 2 zonas
ZONAS_NOMBRES = [
    "Norte_hacia_interseccion",   # carril norte bajando
    "Norte_desde_interseccion",   # carril norte subiendo
    "Sur_hacia_interseccion",     # carril sur subiendo
    "Sur_desde_interseccion",     # carril sur bajando
    "Este_hacia_interseccion",    # carril este yendo izquierda
    "Este_desde_interseccion",    # carril este yendo derecha
    "Oeste_hacia_interseccion",   # carril oeste yendo derecha
    "Oeste_desde_interseccion",   # carril oeste yendo izquierda
]

zonas_guardadas = {}
zona_actual_idx = 0
dibujando = False
punto_inicio = None
punto_fin = None
frame_display = frame_base.copy()

def redibujar():
    global frame_display
    frame_display = frame_base.copy()

    # Dibujar zonas ya guardadas
    colores = [
        (255,0,0),(0,255,0),(0,0,255),(255,255,0),
        (255,0,255),(0,255,255),(128,255,0),(255,128,0)
    ]
    for i, (nombre, (x1,y1,x2,y2)) in enumerate(zonas_guardadas.items()):
        color = colores[i % len(colores)]
        cv2.rectangle(frame_display, (x1,y1), (x2,y2), color, 2)
        cv2.putText(frame_display, nombre, (x1+4, y1+18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

    # Instrucción actual
    if zona_actual_idx < len(ZONAS_NOMBRES):
        texto = f"Dibuja: {ZONAS_NOMBRES[zona_actual_idx]}"
        cv2.putText(frame_display, texto, (10, frame_display.shape[0]-15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 2)
        cv2.putText(frame_display, texto, (10, frame_display.shape[0]-15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0,0,0), 1)
    else:
        cv2.putText(frame_display, "✅ Listo! Presiona S para guardar",
                    (10, frame_display.shape[0]-15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)

def mouse_callback(event, x, y, flags, param):
    global dibujando, punto_inicio, punto_fin, zona_actual_idx

    if zona_actual_idx >= len(ZONAS_NOMBRES):
        return

    if event == cv2.EVENT_LBUTTONDOWN:
        dibujando = True
        punto_inicio = (x, y)
        punto_fin = (x, y)

    elif event == cv2.EVENT_MOUSEMOVE and dibujando:
        punto_fin = (x, y)
        redibujar()
        cv2.rectangle(frame_display, punto_inicio, punto_fin, (0,200,255), 2)

    elif event == cv2.EVENT_LBUTTONUP:
        dibujando = False
        punto_fin = (x, y)
        x1, y1 = min(punto_inicio[0], punto_fin[0]), min(punto_inicio[1], punto_fin[1])
        x2, y2 = max(punto_inicio[0], punto_fin[0]), max(punto_inicio[1], punto_fin[1])

        nombre = ZONAS_NOMBRES[zona_actual_idx]
        zonas_guardadas[nombre] = (x1, y1, x2, y2)
        zona_actual_idx += 1
        redibujar()
        print(f"✅ Zona '{nombre}' guardada: ({x1},{y1}) → ({x2},{y2})")

cv2.namedWindow("Calibrador de Zonas")
cv2.setMouseCallback("Calibrador de Zonas", mouse_callback)
redibujar()

print("\n🎯 INSTRUCCIONES:")
print("  • Dibuja cada zona arrastrando el mouse")
print("  • Sigue el orden que aparece abajo en la ventana")
print("  • Presiona Z para deshacer la última zona")
print("  • Presiona S para guardar y terminar")
print("  • Presiona Q para salir sin guardar\n")

while True:
    cv2.imshow("Calibrador de Zonas", frame_display)
    key = cv2.waitKey(1) & 0xFF

    if key == ord('q'):
        print("❌ Saliendo sin guardar.")
        break

    elif key == ord('z') and zona_actual_idx > 0:
        # Deshacer última zona
        zona_actual_idx -= 1
        nombre = ZONAS_NOMBRES[zona_actual_idx]
        if nombre in zonas_guardadas:
            del zonas_guardadas[nombre]
        redibujar()
        print(f"↩️  Deshecha zona '{nombre}'")

    elif key == ord('s') and len(zonas_guardadas) == len(ZONAS_NOMBRES):
        # Guardar en JSON
        zonas_serializables = {k: list(v) for k, v in zonas_guardadas.items()}
        with open("zonas.json", "w") as f:
            json.dump(zonas_serializables, f, indent=2)

        # También imprimir para copiar directo al código
        print("\n✅ Zonas guardadas en zonas.json")
        print("\n📋 Copia esto en tu código principal:\n")
        print("zonas = {")
        for nombre, coords in zonas_guardadas.items():
            print(f'    "{nombre}": {list(coords)},')
        print("}")
        break

cv2.destroyAllWindows()