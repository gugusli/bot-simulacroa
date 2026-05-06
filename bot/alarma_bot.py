import tkinter as tk
from tkinter import font as tkfont
import requests
import threading
import time
import io
import random
from datetime import datetime
from PIL import Image, ImageDraw

# ══════════════════════════════════════════════════════════════
#   CONFIGURACIÓN — Reemplazá estos valores con los tuyos
# ══════════════════════════════════════════════════════════════
TOKEN   = "8795665824:AAFOZlKiE3w6uLM2MTJiEG9biUSTyc32lDw"
CHAT_ID = "6925747862"
# ══════════════════════════════════════════════════════════════

BASE_URL = f"https://api.telegram.org/bot{TOKEN}"

# ── Estado global ─────────────────────────────────────────────
sistema_activo = True
ultimo_evento  = None
last_update_id = None
historial      = []
zona_activa    = "Entrada"
ZONAS          = ["Entrada", "Patio", "Garage"]

# ── Destellos ─────────────────────────────────────────────────
alertando = False
flash_job = None


# ─────────────────────────────────────────────────────────────
#  Helpers de Telegram
# ─────────────────────────────────────────────────────────────
def enviar_mensaje(texto, reply_markup=None):
    payload = {"chat_id": CHAT_ID, "text": texto, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        requests.post(f"{BASE_URL}/sendMessage", json=payload, timeout=10)
    except Exception as e:
        print(f"[ERROR mensaje] {e}")


def enviar_foto(image_bytes, caption=""):
    try:
        requests.post(
            f"{BASE_URL}/sendPhoto",
            data={"chat_id": CHAT_ID, "caption": caption, "parse_mode": "HTML"},
            files={"photo": ("captura.jpg", image_bytes, "image/jpeg")},
            timeout=15
        )
    except Exception as e:
        print(f"[ERROR foto] {e}")


# ─────────────────────────────────────────────────────────────
#  Generador de captura de cámara simulada (PIL)
# ─────────────────────────────────────────────────────────────
def generar_captura(zona, timestamp):
    W, H = 640, 360
    img  = Image.new("RGB", (W, H), (8, 10, 20))
    draw = ImageDraw.Draw(img)

    pixels = img.load()
    for _ in range(4000):
        x, y = random.randint(0, W-1), random.randint(0, H-1)
        v = random.randint(15, 55)
        pixels[x, y] = (v, v, v)

    for y in range(0, H, 3):
        draw.line([(0, y), (W, y)], fill=(0, 0, 0))

    draw.ellipse([14, 14, 28, 28], fill=(210, 30, 30))
    draw.text((34, 12), "REC", fill=(210, 30, 30))
    draw.text((W - 72, 12), "CAM-01", fill=(180, 180, 180))

    cx, cy = W // 2, H // 2
    draw.line([(cx-25, cy), (cx+25, cy)], fill=(0, 210, 80), width=1)
    draw.line([(cx, cy-25), (cx, cy+25)], fill=(0, 210, 80), width=1)
    draw.rectangle([cx-45, cy-45, cx+45, cy+45], outline=(0, 210, 80), width=1)

    draw.rectangle([0, H-44, W, H], fill=(0, 0, 0))
    draw.text((12, H-40), f"ZONA: {zona.upper()}", fill=(200, 200, 200))
    draw.text((12, H-22), timestamp,               fill=(160, 160, 160))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    buf.seek(0)
    return buf


# ─────────────────────────────────────────────────────────────
#  Destellos rojos
# ─────────────────────────────────────────────────────────────
def _flash(rojo):
    global flash_job
    if not alertando:
        return
    color_fondo  = "#2d0000" if rojo else COLOR_BG
    color_banner = "#c0392b" if rojo else "#7b241c"
    color_btn    = "#c0392b" if rojo else "#7b241c"
    root.configure(bg=color_fondo)
    alerta_banner.config(bg=color_banner)
    # Actualizar frames que heredan el fondo
    for w in frames_bg:
        w.config(bg=color_fondo)
    for b in btn_map.values():
        b.config(bg=color_btn)
    flash_job = root.after(500, lambda: _flash(not rojo))


def iniciar_destellos():
    global alertando
    alertando = True
    _flash(True)


def detener_destellos():
    global alertando, flash_job
    alertando = False
    if flash_job:
        root.after_cancel(flash_job)
        flash_job = None
    # Restaurar todo a colores originales
    root.configure(bg=COLOR_BG)
    alerta_banner.config(bg="#c0392b" if False else COLOR_BG)
    for w in frames_bg:
        w.config(bg=COLOR_BG)
    for b in btn_map.values():
        b.config(bg=COLOR_BTN)
    estado_label.config(text="✅  Sistema en espera...", fg=COLOR_OK)


# ─────────────────────────────────────────────────────────────
#  Lógica del botón — simula detección del sensor PIR
# ─────────────────────────────────────────────────────────────
def detectar_movimiento(zona=None):
    global ultimo_evento, zona_activa

    z = zona or zona_activa

    if not sistema_activo:
        estado_label.config(text="⚠️  Sistema DESACTIVADO — alerta omitida", fg="#e67e22")
        return

    ahora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    ultimo_evento = ahora
    historial.append({"zona": z, "hora": ahora})
    if len(historial) > 20:
        historial.pop(0)

    estado_label.config(text=f"🚨  Movimiento — {z} — {ahora}", fg=COLOR_ALERTA)

    # Iniciar destellos rojos
    iniciar_destellos()

    mensaje = (
        f"🚨 <b>¡MOVIMIENTO DETECTADO!</b>\n\n"
        f"📍 <b>Zona:</b> {z}\n"
        f"🕐 <b>Hora:</b> {ahora}\n\n"
        f"Sistema de Alarma activo. Usá /activar para detener la alerta."
    )

    def _enviar():
        enviar_mensaje(mensaje)
        buf = generar_captura(z, ahora)
        enviar_foto(buf, caption=f"📷 <b>Captura automática</b>\n📍 {z}  ·  🕐 {ahora}")

    threading.Thread(target=_enviar, daemon=True).start()


# ─────────────────────────────────────────────────────────────
#  Indicador de conexión en tiempo real
# ─────────────────────────────────────────────────────────────
def check_connection():
    while True:
        try:
            r  = requests.get(f"{BASE_URL}/getMe", timeout=5)
            ok = r.status_code == 200
        except Exception:
            ok = False
        color = COLOR_OK if ok else "#e74c3c"
        texto = "● Conectado" if ok else "● Sin conexión"
        root.after(0, lambda c=color, t=texto: conn_label.config(fg=c, text=t))
        time.sleep(10)


# ─────────────────────────────────────────────────────────────
#  Polling de comandos Telegram
# ─────────────────────────────────────────────────────────────
def poll_commands():
    global last_update_id, sistema_activo, zona_activa

    while True:
        try:
            params = {"timeout": 10}
            if last_update_id:
                params["offset"] = last_update_id

            resp = requests.get(f"{BASE_URL}/getUpdates", params=params, timeout=15)
            data = resp.json()

            for update in data.get("result", []):
                last_update_id = update["update_id"] + 1

                # ── Callback de botones inline (/zona) ───────
                if "callback_query" in update:
                    cb      = update["callback_query"]
                    chat_id = str(cb["message"]["chat"]["id"])
                    if chat_id != str(CHAT_ID):
                        continue
                    dato = cb.get("data", "")
                    if dato.startswith("zona:"):
                        nueva = dato.replace("zona:", "")
                        zona_activa = nueva
                        root.after(0, lambda z=nueva: zona_label.config(
                            text=f"📍 Zona activa: {z}"))
                        enviar_mensaje(f"📍 Zona activa cambiada a <b>{nueva}</b>.")
                    requests.post(f"{BASE_URL}/answerCallbackQuery",
                                  json={"callback_query_id": cb["id"]}, timeout=5)
                    continue

                # ── Mensajes de texto ─────────────────────────
                msg     = update.get("message", {})
                texto   = msg.get("text", "").strip()
                chat_id = str(msg.get("chat", {}).get("id", ""))

                if chat_id != str(CHAT_ID):
                    continue

                cmd = texto.lower().split()[0] if texto else ""

                if cmd == "/estado":
                    est = "✅ ACTIVO" if sistema_activo else "❌ DESACTIVADO"
                    ult = ultimo_evento if ultimo_evento else "Ninguno todavía"
                    al  = "🚨 SÍ" if alertando else "No"
                    enviar_mensaje(
                        f"📊 <b>Estado del Sistema</b>\n\n"
                        f"🔒 Sistema: {est}\n"
                        f"📍 Zona activa: {zona_activa}\n"
                        f"🚨 Alerta activa: {al}\n"
                        f"🕐 Último evento: {ult}"
                    )

                elif cmd == "/historial":
                    partes = texto.split()
                    n = 5
                    if len(partes) > 1 and partes[1].isdigit():
                        n = min(int(partes[1]), 20)
                    if not historial:
                        enviar_mensaje("📋 No hay eventos registrados aún.")
                    else:
                        ultimos = historial[-n:][::-1]
                        lineas  = "\n".join(
                            f"  {i+1}. <b>{e['zona']}</b> — {e['hora']}"
                            for i, e in enumerate(ultimos)
                        )
                        enviar_mensaje(f"📋 <b>Últimos {len(ultimos)} evento(s):</b>\n\n{lineas}")

                elif cmd == "/foto":
                    ahora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                    def _foto(z=zona_activa, t=ahora):
                        buf = generar_captura(z, t)
                        enviar_foto(buf, caption=f"📷 <b>Captura manual</b>\n📍 {z}  ·  🕐 {t}")
                    threading.Thread(target=_foto, daemon=True).start()

                elif cmd == "/zona":
                    keyboard = {"inline_keyboard": [
                        [{"text": f"{'✅ ' if z == zona_activa else ''}{z}",
                          "callback_data": f"zona:{z}"}]
                        for z in ZONAS
                    ]}
                    enviar_mensaje("📍 <b>Seleccioná la zona activa:</b>",
                                   reply_markup=keyboard)

                elif cmd == "/activar":
                    sistema_activo = True
                    # Detener destellos y restaurar la GUI
                    root.after(0, detener_destellos)
                    enviar_mensaje("✅ Sistema de alarma <b>ACTIVADO</b>. Alerta detenida.")

                elif cmd == "/desactivar":
                    sistema_activo = False
                    root.after(0, lambda: estado_label.config(
                        text="🔕  Sistema DESACTIVADO", fg="#e67e22"))
                    enviar_mensaje("🔕 Sistema de alarma <b>DESACTIVADO</b>.")

                elif cmd == "/ayuda":
                    enviar_mensaje(
                        "📋 <b>Comandos disponibles:</b>\n\n"
                        "/estado          — Estado actual del sistema\n"
                        "/historial [N]   — Últimos N eventos (máx 20)\n"
                        "/foto            — Captura de cámara simulada\n"
                        "/zona            — Cambiar zona activa\n"
                        "/activar         — Detener alerta y activar sistema\n"
                        "/desactivar      — Desactivar el sistema\n"
                        "/ayuda           — Esta ayuda"
                    )

        except Exception as e:
            print(f"[POLLING] {e}")
            time.sleep(5)


# ─────────────────────────────────────────────────────────────
#  GUI
# ─────────────────────────────────────────────────────────────
COLOR_BG     = "#0f0f1a"
COLOR_PANEL  = "#16213e"
COLOR_BTN    = "#e74c3c"
COLOR_ALERTA = "#ff6b6b"
COLOR_OK     = "#2ecc71"
COLOR_ACCENT = "#e94560"

root = tk.Tk()
root.title("Sistema de Alarma · Simulación")
root.geometry("560x540")
root.configure(bg=COLOR_BG)
root.resizable(False, False)

f_titulo = tkfont.Font(family="Courier", size=14, weight="bold")
f_sub    = tkfont.Font(family="Courier", size=8)
f_btn    = tkfont.Font(family="Courier", size=10, weight="bold")
f_label  = tkfont.Font(family="Courier", size=9)
f_cmd    = tkfont.Font(family="Courier", size=9)

# Lista de frames cuyo fondo se actualiza durante los destellos
frames_bg = []

# ── Banner de alerta (barra superior que destella) ────────────
alerta_banner = tk.Frame(root, bg=COLOR_BG, height=6)
alerta_banner.pack(fill="x")

# ── Encabezado + indicador de conexión ───────────────────────
header_frame = tk.Frame(root, bg=COLOR_BG)
header_frame.pack(fill="x", padx=22, pady=(16, 0))
frames_bg.append(header_frame)

tk.Label(header_frame, text="▓ SISTEMA DE ALARMA DOMICILIARIA",
         font=f_titulo, bg=COLOR_BG, fg=COLOR_ACCENT).pack(side="left")

conn_label = tk.Label(header_frame, text="● Conectando...",
                      font=f_sub, bg=COLOR_BG, fg="#888899")
conn_label.pack(side="right", pady=(6, 0))

sub_frame = tk.Frame(root, bg=COLOR_BG)
sub_frame.pack()
frames_bg.append(sub_frame)
tk.Label(sub_frame, text="Conectividad 4G/LTE  ·  Simulación con Telegram",
         font=f_sub, bg=COLOR_BG, fg="#555577").pack(pady=(2, 14))

# ── Zona activa ───────────────────────────────────────────────
zona_frame = tk.Frame(root, bg=COLOR_BG)
zona_frame.pack()
frames_bg.append(zona_frame)
zona_label = tk.Label(zona_frame, text=f"📍 Zona activa: {zona_activa}",
                      font=f_label, bg=COLOR_BG, fg="#aaaacc")
zona_label.pack(pady=(0, 10))

# ── Botones de zona ───────────────────────────────────────────
zonas_frame = tk.Frame(root, bg=COLOR_BG)
zonas_frame.pack(pady=6)
frames_bg.append(zonas_frame)

btn_map = {}


def simular(zona):
    global zona_activa
    zona_activa = zona
    zona_label.config(text=f"📍 Zona activa: {zona}")
    detectar_movimiento(zona)


for z in ZONAS:
    b = tk.Button(
        zonas_frame,
        text=f"⚡  {z.upper()}",
        font=f_btn,
        bg=COLOR_BTN,
        fg="white",
        activebackground="#a93226",
        activeforeground="white",
        relief="flat",
        padx=14,
        pady=13,
        cursor="hand2",
        command=lambda z=z: simular(z)
    )
    b.pack(side="left", padx=7)
    btn_map[z] = b

# ── Estado ────────────────────────────────────────────────────
est_frame = tk.Frame(root, bg=COLOR_BG)
est_frame.pack()
frames_bg.append(est_frame)
estado_label = tk.Label(est_frame, text="✅  Sistema en espera...",
                        font=f_label, bg=COLOR_BG, fg=COLOR_OK)
estado_label.pack(pady=16)

# ── Panel de comandos ─────────────────────────────────────────
panel = tk.Frame(root, bg=COLOR_PANEL, padx=22, pady=16)
panel.pack(fill="x", padx=35, pady=6)

tk.Label(panel, text="COMANDOS TELEGRAM",
         font=tkfont.Font(family="Courier", size=8, weight="bold"),
         bg=COLOR_PANEL, fg="#555577").pack(anchor="w", pady=(0, 7))

CMDS = [
    ("/historial [N]", "Ver últimos N eventos (máx 20)"),
    ("/foto",          "Captura de cámara simulada"),
    ("/zona",          "Cambiar zona activa"),
    ("/estado",        "Estado del sistema"),
    ("/activar",       "Detener alerta y activar sistema"),
    ("/desactivar",    "Desactivar sistema"),
    ("/ayuda",         "Ver todos los comandos"),
]
for cmd, desc in CMDS:
    fila = tk.Frame(panel, bg=COLOR_PANEL)
    fila.pack(anchor="w", pady=1)
    tk.Label(fila, text=cmd, font=f_cmd, width=18,
             bg=COLOR_PANEL, fg=COLOR_ACCENT, anchor="w").pack(side="left")
    tk.Label(fila, text=f"— {desc}", font=f_cmd,
             bg=COLOR_PANEL, fg="#888899").pack(side="left")

# ── Hilos ─────────────────────────────────────────────────────
threading.Thread(target=poll_commands,    daemon=True).start()
threading.Thread(target=check_connection, daemon=True).start()

root.mainloop()