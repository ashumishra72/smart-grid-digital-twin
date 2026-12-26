"""Educational smart-grid twin: measured load, simulated feeder, no control."""
import csv
import io
import json
import math
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk

ROOT = Path(__file__).resolve().parent

def load_hourly():
    cache = ROOT / "hourly.csv"
    if cache.exists():
        with cache.open(newline="") as f:
            return [(datetime.fromisoformat(r[0]), float(r[1])) for r in csv.reader(f)]
    totals = {}
    with zipfile.ZipFile(ROOT / "household.zip") as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        with io.TextIOWrapper(z.open(name), encoding="utf-8") as f:
            rows = csv.reader(f, delimiter=";")
            next(rows)
            for r in rows:
                if len(r) < 3 or r[2] == "?": continue
                key = r[0] + " " + r[1][:2]
                total, count = totals.get(key, (0.0, 0))
                totals[key] = (total + float(r[2]), count + 1)
    data = sorted((datetime.strptime(k, "%d/%m/%Y %H"), s / n) for k, (s, n) in totals.items() if n >= 45)
    with cache.open("w", newline="") as f:
        csv.writer(f).writerows((t.isoformat(), v) for t, v in data)
    return data

def features(data, i):
    t = data[i][0]
    angle = 2 * math.pi * t.hour / 24
    return [1.0, data[i-1][1], data[i-24][1], math.sin(angle), math.cos(angle), float(t.weekday() >= 5)]

def solve(a, b):
    n = len(b)
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[p] = a[p], a[i]
        b[i], b[p] = b[p], b[i]
        d = a[i][i]
        for j in range(i, n): a[i][j] /= d
        b[i] /= d
        for r in range(n):
            if r == i: continue
            factor = a[r][i]
            for j in range(i, n): a[r][j] -= factor * a[i][j]
            b[r] -= factor * b[i]
    return b

def train(data):
    split = int(len(data) * 0.8)
    valid = [i for i in range(24, len(data)) if data[i][0] - data[i-24][0] == timedelta(hours=24)]
    train_idx = [i for i in valid if i < split]
    test_idx = [i for i in valid if i >= split]
    a = [[0.0] * 6 for _ in range(6)]
    b = [0.0] * 6
    for i in train_idx:
        x, y = features(data, i), data[i][1]
        for j in range(6):
            b[j] += x[j] * y
            for k in range(6): a[j][k] += x[j] * x[k]
    for j in range(6): a[j][j] += 0.01
    w = solve(a, b)
    pred = [max(0.0, sum(c * x for c, x in zip(w, features(data, i)))) for i in test_idx]
    mae = sum(abs(p - data[i][1]) for p, i in zip(pred, test_idx)) / len(test_idx)
    baseline = sum(abs(data[i-1][1] - data[i][1]) for i in test_idx) / len(test_idx)
    metrics = {"train_hours": len(train_idx), "test_hours": len(test_idx), "test_start": data[test_idx[0]][0].isoformat()}
    metrics.update({"mae_kw": mae, "persistence_mae_kw": baseline, "weights": w})
    (ROOT / "model.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return w, test_idx, metrics

def feeder(home_kw, fault):
    loads = [home_kw * n / 1000.0 for n in (70, 70, 60)]
    live = [fault != "0-1", fault not in ("0-1", "1-2"), fault not in ("0-1", "1-3")]
    served = [p if on else 0.0 for p, on in zip(loads, live)]
    flow = [sum(served), served[1], served[2]]
    v1 = math.sqrt(max(0.0, 1.0 - 2 * (0.04 + 0.02 * 0.329) * flow[0])) if live[0] else 0.0
    v2 = math.sqrt(max(0.0, v1*v1 - 2 * (0.06 + 0.03 * 0.329) * flow[1])) if live[1] else 0.0
    v3 = math.sqrt(max(0.0, v1*v1 - 2 * (0.05 + 0.03 * 0.329) * flow[2])) if live[2] else 0.0
    voltages = [1.0, v1, v2, v3]
    alerts = []
    for name, p, voltage, active, limit in zip(("0-1", "1-2", "1-3"), flow, voltages[1:], live, (0.25, 0.10, 0.10)):
        if not active:
            alerts.append(name + ": simulated outage")
        elif p > limit or voltage < 0.95:
            alerts.append(name + ": overload or low voltage")
    return {"loads": loads, "flows": flow, "voltages": voltages, "live": live, "alerts": alerts, "unserved_mw": sum(loads) - sum(served)}
def scenario(data, w, test_idx):
    start = next(i for i in test_idx if i + 23 < len(data) and all(data[i+j][0] - data[i][0] == timedelta(hours=j) for j in range(24)))
    actual = [data[start+j][1] for j in range(24)]
    predicted = [max(0.0, sum(c*x for c, x in zip(w, features(data, start+j)))) for j in range(24)]
    shifted = predicted.copy()
    hi, lo = max(range(24), key=predicted.__getitem__), min(range(24), key=predicted.__getitem__)
    amount = min(0.15 * predicted[hi], (predicted[hi] - predicted[lo]) / 2)
    shifted[hi] -= amount
    shifted[lo] += amount
    return start, actual, predicted, shifted, hi, lo, amount
def launch(data, weights, test_idx, metrics):
    start, actual, predicted, shifted, hi, lo, amount = scenario(data, weights, test_idx)
    root = tk.Tk()
    root.title("GridLab | Smart grid digital twin")
    root.geometry("960x570")
    root.configure(bg="#081724")
    tk.Label(root, text="GRIDLAB  /  DIGITAL TWIN", bg="#081724", fg="#61e4cd", font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=24, pady=(12, 0))
    tk.Label(root, text="Educational simulation  •  No connection to a real grid", bg="#081724", fg="#a9bdc9", font=("Segoe UI", 9)).pack(anchor="w", padx=24)
    controls = tk.Frame(root, bg="#081724")
    controls.pack(fill="x", padx=24, pady=5)
    hour = tk.IntVar(value=0)
    fault = tk.StringVar(value="none")
    optimized = tk.BooleanVar(value=False)
    tk.Label(controls, text="HOUR", bg="#081724", fg="#a9bdc9").pack(side="left")
    tk.Scale(controls, from_=0, to=23, orient="horizontal", variable=hour, length=300, bg="#081724", fg="white", highlightthickness=0, command=lambda _: redraw()).pack(side="left", padx=8)
    tk.Label(controls, text="OUTAGE", bg="#081724", fg="#a9bdc9").pack(side="left", padx=(15, 5))
    box = ttk.Combobox(controls, textvariable=fault, values=("none", "0-1", "1-2", "1-3"), state="readonly", width=8)
    box.pack(side="left")
    box.bind("<<ComboboxSelected>>", lambda _: redraw())
    tk.Checkbutton(controls, text="Shift flexible load", variable=optimized, command=lambda: redraw(), bg="#081724", fg="white", selectcolor="#17354a", activebackground="#081724", activeforeground="white").pack(side="left", padx=16)
    summary = tk.Label(root, bg="#081724", fg="white", font=("Segoe UI", 10), anchor="w")
    summary.pack(fill="x", padx=24)
    chart = tk.Canvas(root, width=900, height=180, bg="#102636", highlightthickness=0)
    chart.pack(padx=24, pady=5)
    grid = tk.Canvas(root, width=900, height=135, bg="#102636", highlightthickness=0)
    grid.pack(padx=24, pady=5)
    footer = tk.Label(root, bg="#081724", fg="#a9bdc9", anchor="w", font=("Segoe UI", 9))
    footer.pack(fill="x", padx=24, pady=3)
    def redraw():
        h = hour.get()
        demand = shifted[h] if optimized.get() else predicted[h]
        d = feeder(demand, fault.get())
        summary.config(text=f"{data[start+h][0]:%d %b %Y, %H:%M}   |   Measured {actual[h]:.2f} kW/home   |   Forecast {predicted[h]:.2f} kW/home   |   Twin input {demand:.2f} kW/home")
        chart.delete("all")
        ceiling = max(max(actual), max(predicted), max(shifted), 0.1) * 1.1
        chart.create_text(15, 8, anchor="nw", text="24-HOUR REPLAY  /  kW per home", fill="#b9cbd4", font=("Segoe UI", 9, "bold"))
        chart.create_text(885, 8, anchor="ne", text="Measured  •  Forecast  •  Shifted candidate", fill="#b9cbd4", font=("Segoe UI", 9))
        for fraction in (0, 0.5, 1):
            y = 155 - fraction * 120
            chart.create_line(50, y, 850, y, fill="#234456")
            chart.create_text(44, y, anchor="e", text=f"{ceiling*fraction:.1f}", fill="#8ba6b5")
        for series, color in ((actual, "#e8edf1"), (predicted, "#5de0c6"), (shifted, "#f6b75f")):
            chart.create_line(*[v for j, value in enumerate(series) for v in (50+j*800/23, 155-value/ceiling*120)], fill=color, width=2)
        chart.create_line(50+h*800/23, 30, 50+h*800/23, 155, fill="#6b8b9a", dash=(3, 4))
        chart.create_text(50, 168, anchor="w", text="start", fill="#8ba6b5")
        chart.create_text(850, 168, anchor="e", text="+23 h", fill="#8ba6b5")
        grid.delete("all")
        grid.create_text(15, 8, anchor="nw", text="SIMULATED RADIAL FEEDER  /  MW and p.u.", fill="#b9cbd4", font=("Segoe UI", 9, "bold"))
        points = [(70, 75), (250, 75), (500, 40), (500, 110)]
        for k, (a, b) in enumerate(((0, 1), (1, 2), (1, 3))):
            x1, y1 = points[a]
            x2, y2 = points[b]
            color = "#5de0c6" if d["live"][k] else "#f47d79"
            grid.create_line(x1, y1, x2, y2, fill=color, width=4)
            grid.create_text((x1+x2)/2, (y1+y2)/2-13, text=f"{a}-{b}: {d['flows'][k]:.3f} MW", fill=color)
        for n, (x, y) in enumerate(points):
            grid.create_oval(x-7, y-7, x+7, y+7, fill="#e8edf1", outline="")
            grid.create_text(x, y+17, text=f"Bus {n}  {d['voltages'][n]:.3f} pu", fill="#c9d9df")
        status = " / ".join(d["alerts"]) if d["alerts"] else "No threshold alerts"
        grid.create_text(625, 20, anchor="nw", text="SCENARIO STATUS", fill="#b9cbd4", font=("Segoe UI", 9, "bold"))
        grid.create_text(625, 48, anchor="nw", width=255, text=f"{status}\nUnserved: {d['unserved_mw']:.3f} MW", fill="#f6b75f" if d["alerts"] else "#5de0c6", font=("Segoe UI", 10))
        footer.config(text=f"Test MAE {metrics['mae_kw']:.3f} kW  |  Persistence {metrics['persistence_mae_kw']:.3f} kW  |  Shift {amount:.3f} kWh/home from hour {hi} to {lo}")
    redraw()
    root.mainloop()
if __name__ == "__main__":
    data = load_hourly()
    weights, test_idx, metrics = train(data)
    print(json.dumps(metrics, indent=2))
    launch(data, weights, test_idx, metrics)
    