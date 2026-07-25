#!/usr/bin/env python3
"""
gather.py -- collect verification signals from the whole battery into one summary.

Run from the solverVerification/ root AFTER the cases have run:
    python3 gather.py
It parses each cases/*/log.solver and cases/*/postProcessing/probes/*, then writes
summary/SUMMARY.txt (also echoed to stdout) plus a few CSVs. Paste SUMMARY.txt back.

Pure standard library. Degrades gracefully if a case aborted before writing output.
"""
import os, re, math, csv

ROOT   = os.path.dirname(os.path.abspath(__file__))
CASES  = os.path.join(ROOT, "cases")
OUT    = os.path.join(ROOT, "summary")
os.makedirs(OUT, exist_ok=True)

C_EXPECTED = 1473.0                     # water sound speed, sqrt(R*T)=sqrt(7403*293)
PROBE_X    = {0: 0.25, 1: 0.50, 2: 0.75}
STEP_THRESH = 1.10e5                    # Tier 1: half-way up the +0.2 bar inlet step
NEGT_THRESH = 250.0                     # below this T = divergence signature
LADDER_RATIO = {"rung_03259": 3259, "rung_06849": 6849,
                "rung_17100": 17100, "rung_47300": 47300}

# ----------------------------------------------------------------- log parsing
def read_log(case):
    p = os.path.join(case, "log.solver")
    d = dict(last_time=None, completed=False, aborted=False, reason="",
             n_steps=0, maxCo=0.0, n_bounding=0,
             minT=math.inf, minT_time=None, maxT=-math.inf,
             vap_max=-math.inf, alpha_lo=math.inf, alpha_hi=-math.inf,
             negT_time=None)
    if not os.path.exists(p):
        d["reason"] = "no log.solver (did the case run?)"
        return d
    cur = None
    with open(p, errors="ignore") as f:
        for ln in f:
            m = re.match(r"^Time = ([\d.eE+\-]+)", ln)
            if m:
                cur = float(m.group(1)); d["last_time"] = cur; d["n_steps"] += 1
                continue
            if ln.startswith("End"):
                d["completed"] = True
            if "FOAM FATAL" in ln:
                d["aborted"] = True
            if d["aborted"] and not d["reason"] and ln.lstrip().startswith("-->"):
                d["reason"] = ln.strip()[:200]
            mc = re.search(r"Courant Number mean: [\d.eE+\-]+ max: ([\d.eE+\-]+)", ln)
            if mc:
                d["maxCo"] = max(d["maxCo"], float(mc.group(1)))
            if "bounding" in ln.lower():
                d["n_bounding"] += 1
            mt = re.search(r"[Mm]in\(T\)\s*=\s*([-\d.eE+]+)", ln)
            if mt:
                v = float(mt.group(1))
                if v < d["minT"]:
                    d["minT"] = v; d["minT_time"] = cur
                if v < NEGT_THRESH and d["negT_time"] is None:
                    d["negT_time"] = cur
            xt = re.search(r"[Mm]ax\(T\)\s*=\s*([-\d.eE+]+)", ln)
            if xt:
                d["maxT"] = max(d["maxT"], float(xt.group(1)))
            mv = re.search(r"[Mm]ax\(alpha\.vapor\)\s*=\s*([-\d.eE+]+)", ln)
            if mv:
                d["vap_max"] = max(d["vap_max"], float(mv.group(1)))
            ma = re.search(r"[Mm]in\(alpha\.\w+\)\s*=\s*([-\d.eE+]+)", ln)
            if ma:
                d["alpha_lo"] = min(d["alpha_lo"], float(ma.group(1)))
            xa = re.search(r"[Mm]ax\(alpha\.\w+\)\s*=\s*([-\d.eE+]+)", ln)
            if xa:
                d["alpha_hi"] = max(d["alpha_hi"], float(xa.group(1)))
    return d

# --------------------------------------------------------------- probe parsing
def read_probe(case, field):
    base = os.path.join(case, "postProcessing", "probes")
    if not os.path.isdir(base):
        return None
    def keyf(s):
        try: return float(s)
        except ValueError: return 0.0
    times, rows = [], []
    for sub in sorted(os.listdir(base), key=keyf):
        fp = os.path.join(base, sub, field)
        if not os.path.exists(fp):
            continue
        with open(fp, errors="ignore") as f:
            for ln in f:
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                parts = ln.split()
                try:
                    t = float(parts[0]); vals = [float(x) for x in parts[1:]]
                except ValueError:
                    continue
                times.append(t); rows.append(vals)
    return (times, rows) if times else None

def crossing_time(times, rows, idx, thresh):
    pt = pv = None
    for t, vals in zip(times, rows):
        if idx >= len(vals):
            return None
        v = vals[idx]
        if v >= thresh:
            if pv is not None and pv < thresh and v != pv:
                return pt + (thresh - pv) / (v - pv) * (t - pt)
            return t
        pt, pv = t, v
    return None

def series(times, rows, idx):
    return [(t, vals[idx]) for t, vals in zip(times, rows) if idx < len(vals)]

# --------------------------------------------------------------------- reports
lines = []
def emit(s=""):
    lines.append(s)

emit("=" * 68)
emit("  compressibleMultiphaseInterFoamCavitation -- verification summary")
emit("=" * 68)

if not os.path.isdir(CASES):
    emit("No cases/ directory found. Run build.sh and the cases first.")
    print("\n".join(lines)); raise SystemExit

logrows = []
for name in sorted(os.listdir(CASES)):
    case = os.path.join(CASES, name)
    if not os.path.isdir(case):
        continue
    L = read_log(case)
    status = ("COMPLETED" if L["completed"] else
              "ABORTED"   if L["aborted"]   else
              "no-log"    if L["last_time"] is None else "STOPPED")
    logrows.append((name, L, status))

# ---- overview table ----
emit()
emit("OVERVIEW")
emit("-" * 68)
emit(f"{'case':22} {'status':10} {'last t':>10} {'minT':>8} {'maxCo':>7} {'bound':>6}")
for name, L, status in logrows:
    lt = f"{L['last_time']:.2e}" if L["last_time"] is not None else "-"
    mn = f"{L['minT']:.0f}" if L["minT"] != math.inf else "-"
    emit(f"{name:22} {status:10} {lt:>10} {mn:>8} {L['maxCo']:>7.2f} {L['n_bounding']:>6}")
    if L["aborted"] and L["reason"]:
        emit(f"    -> {L['reason']}")

# ---- Tier 0 ----
emit()
emit("TIER 0 (build/run sanity) -- expect COMPLETED, T~293, small Co, no bounding")
for name, L, status in logrows:
    if "tier0" in name:
        flat = (L["minT"] != math.inf and abs(L["minT"] - 293) < 5
                and abs(L["maxT"] - 293) < 5)
        emit(f"  {name}: {status}  T in [{L['minT']:.1f},{L['maxT']:.1f}]  "
             f"phase-bounded={-0.01 <= L['alpha_lo'] and L['alpha_hi'] <= 1.01}  "
             f"{'LOOKS CLEAN' if flat and status=='COMPLETED' else 'CHECK'}")

# ---- Tier 1 ----
emit()
emit("TIER 1 (zero-transfer wave) -- expect arrivals ~1.70/3.39/5.09e-4 s, c~1473")
t1csv = [("probe", "x_m", "t_arrival_s", "implied_c_ms", "expected_t_s")]
for name, L, status in logrows:
    if "tier1" not in name:
        continue
    pr = read_probe(os.path.join(CASES, name), "p")
    if not pr:
        emit(f"  {name}: no probe data"); continue
    times, rows = pr
    emit(f"  {name}: {status}")
    for i in sorted(PROBE_X):
        ta = crossing_time(times, rows, i, STEP_THRESH)
        x = PROBE_X[i]; texp = x / C_EXPECTED
        if ta:
            c = x / ta
            emit(f"    x={x:.2f} m  arrival={ta:.3e} s  c={c:7.1f} m/s  "
                 f"(expected {texp:.3e} s, {100*(c-C_EXPECTED)/C_EXPECTED:+.1f}%)")
            t1csv.append((i, x, f"{ta:.6e}", f"{c:.1f}", f"{texp:.6e}"))
        else:
            emit(f"    x={x:.2f} m  no threshold crossing (front didn't arrive?)")
    pv = read_probe(os.path.join(CASES, name), "alpha.vapor")
    if pv:
        mx = max(v for _, v in series(pv[0], pv[1], 1))
        emit(f"    max alpha.vapor at midpoint = {mx:.2e} (should be ~0, transfer off)")

# ---- Tier 2 / 3 ----
for tier, label, direction in (("tier2", "vaporization (Cv on)", "grow"),
                               ("tier3", "condensation (Cc on)", "shrink")):
    emit()
    emit(f"{tier.upper()} ({label}) -- midpoint alpha.vapor should {direction}")
    for name, L, status in logrows:
        if tier not in name:
            continue
        pv = read_probe(os.path.join(CASES, name), "alpha.vapor")
        if not pv:
            emit(f"  {name}: {status}, no probe data (log minT={L['minT']})"); continue
        s = series(pv[0], pv[1], 1)
        a0, aN = s[0][1], s[-1][1]
        amax = max(v for _, v in s); amin = min(v for _, v in s)
        trend = "GREW" if aN > a0 + 1e-6 else "SHRANK" if aN < a0 - 1e-6 else "flat"
        emit(f"  {name}: {status}  alpha.vapor@mid {a0:.3f}->{aN:.3f} "
             f"[min {amin:.3f}, max {amax:.3f}]  {trend}")

# ---- Tier 4 ladder ----
emit()
emit("TIER 4 (density-ratio ladder) -- expect earlier divergence as ratio rises")
emit(f"  {'rung':12} {'ratio':>8} {'last t':>10} {'minT':>8} {'negT@':>10} {'status':>10}")
t4csv = [("rung", "ratio", "last_time_s", "minT_K", "negT_time_s", "status")]
ladder = [(n, L, s) for n, L, s in logrows if "tier4" in n]
def rungkey(row):
    for k, r in LADDER_RATIO.items():
        if k in row[0]:
            return r
    return 0
for name, L, status in sorted(ladder, key=rungkey):
    ratio = next((r for k, r in LADDER_RATIO.items() if k in name), "?")
    lt = f"{L['last_time']:.2e}" if L["last_time"] is not None else "-"
    mn = f"{L['minT']:.0f}" if L["minT"] != math.inf else "-"
    ng = f"{L['negT_time']:.2e}" if L["negT_time"] else "-"
    emit(f"  {name:12} {str(ratio):>8} {lt:>10} {mn:>8} {ng:>10} {status:>10}")
    t4csv.append((name, ratio, lt, mn, ng, status))

# ------------------------------------------------------------------- write out
with open(os.path.join(OUT, "SUMMARY.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
def write_csv(fn, rows):
    with open(os.path.join(OUT, fn), "w", newline="") as f:
        csv.writer(f).writerows(rows)
write_csv("overview.csv",
          [("case", "status", "last_time", "minT", "maxT", "maxCo", "bounding")] +
          [(n, s, L["last_time"], L["minT"] if L["minT"] != math.inf else "",
            L["maxT"] if L["maxT"] != -math.inf else "", L["maxCo"], L["n_bounding"])
           for n, L, s in logrows])
write_csv("tier1_arrivals.csv", t1csv)
write_csv("tier4_ladder.csv", t4csv)

emit()
emit("Wrote summary/SUMMARY.txt, overview.csv, tier1_arrivals.csv, tier4_ladder.csv")
emit("Paste SUMMARY.txt back and I'll work up the arrival-time and divergence tables.")
print("\n".join(lines))
