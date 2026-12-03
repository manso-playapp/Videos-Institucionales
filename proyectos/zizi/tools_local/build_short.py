#!/usr/bin/env python3
"""Short vertical (< 60 s) a partir de la versión dinámica: se quitan frases enteras de la locución de Carlos y la edición se
reacomoda sola (cada plano sigue pegado a la frase que ilustraba).
Se van: "A veces es solamente un terreno vacío… su oportunidad" · "Vemos el esfuerzo… quienes nos eligen" · "Personas que… en realidades".
Salidas: media/audio/vo_short.wav (+ .json/.srt) · edicion_short.json · mapa_short.json (tramos viejo -> nuevo, para reubicar los textos)."""
import json, subprocess, numpy as np
from pathlib import Path
A = Path(__file__).parent.parent; SR = 48000
PIEZAS = [(0.90, 2.94), (9.99, 13.56), (19.10, 28.54), (29.04, 37.52), (38.07, 48.61), (55.02, 63.40), (63.95, 69.23), (70.33, 74.15)]   # tiempos en vo_carlos_c.wav
LEAD, GAP, PLACA_TRAS, PLACA = 0.4, 0.35, 0.3, 4.2
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(A / "media/audio/vo_carlos_c.wav"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, dtype="<f4"); t = LEAD; mapa = []
for a, b in PIEZAS: mapa.append([a, b, round(t, 3)]); t += (b - a) + GAP
fin_voz = t - GAP; t_placa = round(fin_voz + PLACA_TRAS, 2); END = round(t_placa + PLACA, 2)
y = np.zeros(int((END + 0.5) * SR), dtype=np.float32); r = int(0.04 * SR)
piso = x[int(0.05 * SR):int(0.75 * SR)]                                   # aire de sala del arranque, en loop bajo todo para que los cortes no se noten
y += np.resize(piso, len(y)) * 0.9
for a, b, n in mapa:
    seg = x[int((a - 0.03) * SR):int((b + 0.03) * SR)].copy(); seg[:r] *= np.linspace(0, 1, r); seg[-r:] *= np.linspace(1, 0, r)
    i0 = int((n - 0.03) * SR); y[i0:i0 + len(seg)] += seg
tmp = A / "media/audio/_s.f32"; y.astype("<f4").tofile(tmp)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", str(tmp), "-af", "aformat=channel_layouts=stereo", "-c:a", "pcm_s24le", str(A / "media/audio/vo_short.wav")], check=True); tmp.unlink()
# ---- edición: cada tramo conserva sus planos; la ventana de un tramo va de mitad de la pausa anterior a mitad de la siguiente
E = json.load(open(A / "edicion_dinamica.json")); sl = E["slots"]; FIN_DIN = 79.4; out = []
for k, (a, b, n) in enumerate(mapa):
    w0 = 0.0 if k == 0 else n - GAP / 2; w1 = (mapa[k + 1][2] - GAP / 2) if k + 1 < len(mapa) else t_placa      # ventana nueva
    o0 = a - (n - w0); o1 = b + (w1 - (n + b - a))                                                                 # la misma ventana en tiempo viejo
    for j, s in enumerate(sl):
        if s["tipo"] == "placa": continue
        s0 = s["t"]; s1 = sl[j + 1]["t"] if j + 1 < len(sl) else FIN_DIN
        if s1 <= o0 + 0.25 or s0 >= o1 - 0.25: continue                    # fuera del tramo (o asoma menos de 1/4 s)
        c = dict(s); ini = max(s0, o0)
        if c["tipo"] == "toma": c["in"] = round(c["in"] + (ini - s0) * float(c.get("v", 1)), 2)
        c["t"] = round(n + (ini - a), 2)
        if out and out[-1]["tipo"] == "toma" and c["tipo"] == "toma" and out[-1]["n"] == c["n"]: continue
        if len(out) and c["t"] - out[-1]["t"] < 0.3: continue
        if k and not [q for q in out if q["t"] >= w0 - 0.01]: c["t"] = round(w0, 2); c["tr"] = "Fade"          # cambio de frase: entra con disolvencia
        out.append(c)
out[0]["t"] = 0
placa = dict(next(s for s in sl if s["tipo"] == "placa")); placa["t"] = t_placa; out.append(placa)
json.dump({"slots": out, "fx": E["fx"], "notas": "Short < 60 s derivado de la dinámica (tools_local/build_short.py)"}, open(A / "edicion_short.json", "w"), ensure_ascii=False, indent=1)
json.dump({"tramos": mapa, "gap": GAP, "end": END, "placa": t_placa}, open(A / "mapa_short.json", "w"))
subprocess.run(["python3", str(A.parent.parent / "tools/transcribir.py"), str(A / "media/audio/vo_short.wav"), "--prompt", "ZIZI, 46 años, obra"], capture_output=True, check=True)
print("short:", END, "s · voz hasta", round(fin_voz, 2), "· placa", t_placa, "·", len(out), "planos")
for k, s in enumerate(out): print(k + 1, s["t"], round((out[k + 1]["t"] if k + 1 < len(out) else END) - s["t"], 2), s["tipo"], s.get("n"), s.get("in"), s.get("v", ""), s.get("tr"))
