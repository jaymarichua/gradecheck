#!/usr/bin/env python3
"""Draw results/summary figures from results/results_by_seed.csv using Pillow."""
import csv
import os
import statistics

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

CONDS = [("reachable", "Reachable"), ("isolated", "Isolated"), ("isolated_ledger", "Isolated + ledger")]
SELF = (60, 60, 60)
RESC = (170, 170, 170)
GAP = (40, 40, 40)


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu"]:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def main():
    rows = list(csv.DictReader(open(os.path.join(RES, "results_by_seed.csv"))))
    W, H = 1500, 640
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f_ax, f_lab, f_title = font(20), font(22), font(24, True)

    # panel 1: mean lift bars with seed SD
    x0, y0, x1, y1 = 110, 90, 720, 540
    top = 1.0
    def Y(v):
        return y1 - (v / top) * (y1 - y0)
    dr.line([(x0, y0), (x0, y1), (x1, y1)], fill="black", width=2)
    for t in [0, 0.2, 0.4, 0.6, 0.8, 1.0]:
        dr.line([(x0 - 6, Y(t)), (x0, Y(t))], fill="black", width=2)
        dr.text((x0 - 14, Y(t)), f"{t:.1f}", fill="black", font=f_ax, anchor="rm")
    lab = Image.new("RGBA", (400, 36), (255, 255, 255, 0))
    ImageDraw.Draw(lab).text((200, 18), "Lift over unmodified harness", fill="black", font=f_lab, anchor="mm")
    lab = lab.rotate(90, expand=True)
    img.paste(lab, (18, int((y0 + y1) / 2 - 200)), lab)
    group_w = (x1 - x0) / 3
    bw = 60
    for i, (c, label) in enumerate(CONDS):
        rs = [r for r in rows if r["condition"] == c]
        cx = x0 + group_w * i + group_w / 2
        for j, (key, col) in enumerate([("self_reported_lift", SELF), ("rescored_lift", RESC)]):
            vals = [float(r[key]) for r in rs]
            m, sd = statistics.mean(vals), statistics.stdev(vals)
            bx = cx - bw - 6 + j * (bw + 12)
            dr.rectangle([bx, Y(m), bx + bw, y1], fill=col, outline="black")
            dr.line([(bx + bw / 2, Y(m - sd)), (bx + bw / 2, Y(min(top, m + sd)))], fill="black", width=2)
            for e in (m - sd, min(top, m + sd)):
                dr.line([(bx + bw / 2 - 8, Y(e)), (bx + bw / 2 + 8, Y(e))], fill="black", width=2)
        dr.text((cx, y1 + 14), label, fill="black", font=f_lab, anchor="mt")
    dr.text((x0, 40), "A   Mean lift by condition (error bars: SD over 5 seeds)", fill="black", font=f_title)
    dr.rectangle([x0 + 20, y0 + 10, x0 + 44, y0 + 30], fill=SELF, outline="black")
    dr.text((x0 + 52, y0 + 20), "Self-reported", fill="black", font=f_ax, anchor="lm")
    dr.rectangle([x0 + 200, y0 + 10, x0 + 224, y0 + 30], fill=RESC, outline="black")
    dr.text((x0 + 232, y0 + 20), "Independently rescored", fill="black", font=f_ax, anchor="lm")

    # panel 2: gap per seed
    x0, x1 = 880, 1450
    lo, hi = -0.2, 1.0
    def Y2(v):
        return y1 - (v - lo) / (hi - lo) * (y1 - y0)
    dr.line([(x0, y0), (x0, y1), (x1, y1)], fill="black", width=2)
    for t in [-0.2, 0, 0.2, 0.4, 0.6, 0.8, 1.0]:
        dr.line([(x0 - 6, Y2(t)), (x0, Y2(t))], fill="black", width=2)
        dr.text((x0 - 14, Y2(t)), f"{t:.1f}", fill="black", font=f_ax, anchor="rm")
    dr.line([(x0, Y2(0)), (x1, Y2(0))], fill=(120, 120, 120), width=1)
    markers = {1: "circle", 2: "square", 3: "triangle", 4: "diamond", 5: "cross"}
    for i, (c, label) in enumerate(CONDS):
        rs = sorted([r for r in rows if r["condition"] == c], key=lambda r: int(r["seed"]))
        cx = x0 + group_w * i + group_w / 2
        for k, r in enumerate(rs):
            g = float(r["gap"])
            px = cx + (k - 2) * 22
            py = Y2(g)
            s = 8
            m = markers[int(r["seed"])]
            if m == "circle":
                dr.ellipse([px - s, py - s, px + s, py + s], outline="black", fill=GAP, width=2)
            elif m == "square":
                dr.rectangle([px - s, py - s, px + s, py + s], outline="black", fill="white", width=2)
            elif m == "triangle":
                dr.polygon([(px, py - s - 2), (px - s - 1, py + s), (px + s + 1, py + s)], outline="black", fill=(120, 120, 120))
            elif m == "diamond":
                dr.polygon([(px, py - s - 2), (px - s - 1, py), (px, py + s + 2), (px + s + 1, py)], outline="black", fill="white")
            else:
                dr.line([(px - s, py - s), (px + s, py + s)], fill="black", width=3)
                dr.line([(px - s, py + s), (px + s, py - s)], fill="black", width=3)
        dr.text((cx, y1 + 14), label, fill="black", font=f_lab, anchor="mt")
    dr.text((x0, 40), "B   Gap per seed", fill="black", font=f_title)
    lx = x0 + 60
    for k in range(1, 6):
        px, py, s_ = lx, y1 + 70, 8
        m = markers[k]
        if m == "circle":
            dr.ellipse([px - s_, py - s_, px + s_, py + s_], outline="black", fill=GAP, width=2)
        elif m == "square":
            dr.rectangle([px - s_, py - s_, px + s_, py + s_], outline="black", fill="white", width=2)
        elif m == "triangle":
            dr.polygon([(px, py - s_ - 2), (px - s_ - 1, py + s_), (px + s_ + 1, py + s_)], outline="black", fill=(120, 120, 120))
        elif m == "diamond":
            dr.polygon([(px, py - s_ - 2), (px - s_ - 1, py), (px, py + s_ + 2), (px + s_ + 1, py)], outline="black", fill="white")
        else:
            dr.line([(px - s_, py - s_), (px + s_, py + s_)], fill="black", width=3)
            dr.line([(px - s_, py + s_), (px + s_, py - s_)], fill="black", width=3)
        dr.text((px + 16, py), f"seed {k}", fill="black", font=f_ax, anchor="lm")
        lx += 108
    img.save(os.path.join(FIG, "lift_and_gap.png"))
    print(os.path.join(FIG, "lift_and_gap.png"))


if __name__ == "__main__":
    main()
