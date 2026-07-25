#!/usr/bin/env python3
"""
verifyPost.py -- diagnostic harvester for the compressibleMultiphaseInterFoamCavitation
verification battery.

Pure Python. No OpenFOAM environment needed -- it parses the ASCII field files and
logs directly. Run it from the battery root (the folder that contains cases/):

    python3 verifyPost.py                # scans ./cases
    python3 verifyPost.py path/to/cases  # explicit path

It prints a human-readable report and writes diag.json with the full time series,
so you can either eyeball the report or send me diag.json.

Central questions it answers per case:
  - Did any phase fraction actually change?           (is the model doing anything)
  - Did p drop below pSat, where, and for how long?   (vaporization driving force)
  - Are there interface cells 0.01<alpha_v<0.99?      (kinematic condensation term)
  - Is there a mass-transfer / source field, nonzero? (auto-discovered)
  - deltaT / Courant / bounding / negative-T history  (from the log)
"""

import os, re, sys, json, math
from pathlib import Path

PSAT = 2890.0          # from constant/cavitationProperties
ALPHA_LO, ALPHA_HI = 0.01, 0.99

# ----------------------------------------------------------------------------- parsing
_num = r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?'

def _strip_comments(txt):
    txt = re.sub(r'/\*.*?\*/', ' ', txt, flags=re.S)
    txt = re.sub(r'//[^\n]*', ' ', txt)
    return txt

def parse_field(path):
    """Return dict: object, class, kind('scalar'|'vector'|'other'), values(list)."""
    try:
        raw = Path(path).read_text(errors='replace')
    except Exception:
        return None
    txt = _strip_comments(raw)
    obj = re.search(r'\bobject\s+([^\s;]+)\s*;', txt)
    cls = re.search(r'\bclass\s+([^\s;]+)\s*;', txt)
    obj = obj.group(1) if obj else Path(path).name
    cls = cls.group(1) if cls else ''
    kind = 'scalar' if 'Scalar' in cls else ('vector' if 'Vector' in cls else 'other')

    m = re.search(r'\binternalField\b', txt)
    if not m:
        return {'object': obj, 'class': cls, 'kind': kind, 'values': [], 'note': 'no internalField'}
    tail = txt[m.end():]

    # uniform
    mu = re.match(r'\s*uniform\s+(.+?);', tail, flags=re.S)
    if mu:
        body = mu.group(1).strip()
        if body.startswith('('):
            vec = [float(x) for x in re.findall(_num, body)][:3]
            return {'object': obj, 'class': cls, 'kind': 'vector',
                    'values': [vec], 'uniform': True}
        else:
            return {'object': obj, 'class': cls, 'kind': 'scalar',
                    'values': [float(re.findall(_num, body)[0])], 'uniform': True}

    # nonuniform
    mn = re.search(r'nonuniform\s+List<(scalar|vector)>\s*(\d+)?\s*\((.*?)\)\s*;',
                   tail, flags=re.S)
    if mn:
        vkind = mn.group(1)
        block = mn.group(3)
        nums = [float(x) for x in re.findall(_num, block)]
        if vkind == 'vector':
            vals = [nums[i:i+3] for i in range(0, len(nums) - len(nums) % 3, 3)]
            return {'object': obj, 'class': cls, 'kind': 'vector',
                    'values': vals, 'uniform': False}
        return {'object': obj, 'class': cls, 'kind': 'scalar',
                'values': nums, 'uniform': False}

    return {'object': obj, 'class': cls, 'kind': kind, 'values': [], 'note': 'unparsed'}

def scalar_stats(vals):
    if not vals:
        return None
    return {'min': min(vals), 'max': max(vals), 'mean': sum(vals) / len(vals), 'n': len(vals)}

def vector_mag_stats(vecs):
    if not vecs:
        return None
    mags = [math.sqrt(sum(c * c for c in v)) for v in vecs]
    return {'min': min(mags), 'max': max(mags), 'mean': sum(mags) / len(mags), 'n': len(mags)}

# ----------------------------------------------------------------------------- time dirs
def time_dirs(case):
    out = []
    for d in os.listdir(case):
        p = os.path.join(case, d)
        if not os.path.isdir(p):
            continue
        if d in ('constant', 'system') or d == '0.orig' or d.startswith('processor'):
            continue
        try:
            out.append((float(d), d, p))
        except ValueError:
            continue
    out.sort(key=lambda t: t[0])
    return out

# ----------------------------------------------------------------------------- log parse
def parse_log(case):
    log = os.path.join(case, 'log.solver')
    info = {'exists': os.path.exists(log), 'last_time': None, 'ended': False,
            'co_max': [], 'deltaT': [], 'warnings': [], 'negativeT': False,
            'bounding_events': 0}
    if not info['exists']:
        return info
    txt = Path(log).read_text(errors='replace')
    times = re.findall(r'^Time = (' + _num + r')', txt, flags=re.M)
    if times:
        info['last_time'] = float(times[-1])
    info['ended'] = bool(re.search(r'\bEnd\b', txt))
    for mm in re.finditer(r'Courant Number mean: ' + _num + r' max: (' + _num + r')', txt):
        info['co_max'].append(float(mm.group(1)))
    for mm in re.finditer(r'^deltaT = (' + _num + r')', txt, flags=re.M):
        info['deltaT'].append(float(mm.group(1)))
    info['bounding_events'] = len(re.findall(r'bounding', txt, flags=re.I))
    info['negativeT'] = bool(re.search(r'negative temperature|T < 0', txt, flags=re.I))
    # tight patterns -- avoid matching benign substrings like "Info"/"infinite"
    warn_patterns = {
        'FOAM FATAL':   r'FOAM FATAL',
        'max-iter':     r'Maximum number of iterations exceeded',
        'FPE':          r'[Ff]loating point exception',
        'nan':          r'(?<![A-Za-z])-?nan(?![A-Za-z])',
        'inf-value':    r'(?<![A-Za-z])[-+]?inf(?![A-Za-z])',
        'stacktrace':   r'#\d+\s+Foam::',
    }
    for label, pat in warn_patterns.items():
        n = len(re.findall(pat, txt))
        if n:
            info['warnings'].append(f'{label} x{n}')
    return info

# ----------------------------------------------------------------------------- probes
def parse_probes(case):
    base = os.path.join(case, 'postProcessing', 'probes')
    out = {}
    if not os.path.isdir(base):
        return out
    for root, _, files in os.walk(base):
        for f in files:
            fp = os.path.join(root, f)
            try:
                lines = [l for l in Path(fp).read_text(errors='replace').splitlines()
                         if l.strip() and not l.strip().startswith('#')]
            except Exception:
                continue
            series = []
            for l in lines:
                nums = [float(x) for x in re.findall(_num, l)]
                if len(nums) >= 2:
                    series.append(nums)
            if series:
                out[f] = series
    return out

# ----------------------------------------------------------------------------- per case
def analyze_case(case):
    name = os.path.basename(case.rstrip('/'))
    tdirs = time_dirs(case)
    rep = {'name': name, 'n_times': len(tdirs), 'times': [t[0] for t in tdirs],
           'fields_seen': set(), 'series': {}, 'log': parse_log(case),
           'probes_present': os.path.isdir(os.path.join(case, 'postProcessing'))}

    # which fields exist in the last time dir
    if tdirs:
        last = tdirs[-1][2]
        for fn in os.listdir(last):
            if os.path.isfile(os.path.join(last, fn)):
                rep['fields_seen'].add(fn)

    # per-time stats for the fields we care about + auto-discovered scalars
    track = ['p', 'p_rgh', 'T', 'U', 'alpha.water', 'alpha.vapor', 'alpha.air']
    # add any extra scalar field that looks like a source/rate (mDot, vDot, Sp, Su, ...)
    extra = [f for f in rep['fields_seen']
             if f not in track and re.search(r'(mdot|vdot|dgdt|source|rate|Sp|Su|dmdt)', f, re.I)]
    track += extra
    rep['extra_source_fields'] = extra

    for _, _, tp in tdirs:
        tval = os.path.basename(tp)
        for fld in track:
            fpath = os.path.join(tp, fld)
            if not os.path.exists(fpath):
                continue
            pf = parse_field(fpath)
            if not pf:
                continue
            if pf['kind'] == 'vector':
                st = vector_mag_stats(pf['values'])
            else:
                st = scalar_stats(pf['values'])
            if st is None:
                continue
            rep['series'].setdefault(fld, {})[tval] = st
            # interface + subsaturation diagnostics
            if fld == 'alpha.vapor' and not pf.get('uniform', False):
                nint = sum(1 for v in pf['values'] if ALPHA_LO < v < ALPHA_HI)
                rep['series'].setdefault('_interfaceCells', {})[tval] = nint
            if fld == 'p':
                nsub = sum(1 for v in pf['values'] if v < PSAT)
                rep['series'].setdefault('_subPsatCells', {})[tval] = nsub

    rep['probes'] = parse_probes(case)
    rep['fields_seen'] = sorted(rep['fields_seen'])
    return rep

# ----------------------------------------------------------------------------- verdicts
def delta_alpha(rep):
    s = rep['series'].get('alpha.vapor', {})
    if not s:
        return None
    ts = sorted(s.keys(), key=float)
    a0, a1 = s[ts[0]], s[ts[-1]]
    return {'t0_max': a0['max'], 't1_max': a1['max'],
            'max_ever': max(v['max'] for v in s.values()),
            'min_ever': min(v['min'] for v in s.values()),
            'moved': abs(a1['max'] - a0['max']) > 1e-6 or abs(a1['min'] - a0['min']) > 1e-6}

def min_p_ever(rep):
    s = rep['series'].get('p', {})
    if not s:
        return None
    return min(v['min'] for v in s.values())

def interface_ever(rep):
    s = rep['series'].get('_interfaceCells', {})
    return max(s.values()) if s else 0

def subpsat_ever(rep):
    s = rep['series'].get('_subPsatCells', {})
    return max(s.values()) if s else 0

def mean_delta_vapor(rep):
    s = rep['series'].get('alpha.vapor', {})
    if not s:
        return None
    ts = sorted(s.keys(), key=float)
    return s[ts[-1]]['mean'] - s[ts[0]]['mean']

# ----------------------------------------------------------------------------- main
def main():
    cases_dir = sys.argv[1] if len(sys.argv) > 1 else 'cases'
    if not os.path.isdir(cases_dir):
        print(f'No such directory: {cases_dir}'); sys.exit(1)
    cases = sorted(os.path.join(cases_dir, d) for d in os.listdir(cases_dir)
                   if os.path.isdir(os.path.join(cases_dir, d)))
    reports = [analyze_case(c) for c in cases]

    W = 74
    print('=' * W)
    print('  cavitation verification -- diagnostic harvest')
    print('=' * W)
    print(f'{"case":<22}{"times":>6}{"dAlpha_v":>10}{"d_mean_av":>11}{"min p":>11}{"iface":>7}{"subP":>6}')
    print('-' * W)
    for r in reports:
        da = delta_alpha(r); mp = min_p_ever(r); dm = mean_delta_vapor(r)
        moved = 'YES' if (da and da['moved']) else 'no'
        mps = f'{mp:.0f}' if mp is not None else '-'
        dms = f'{dm:+.2e}' if dm is not None else '-'
        print(f'{r["name"]:<22}{r["n_times"]:>6}{moved:>10}{dms:>11}{mps:>11}'
              f'{interface_ever(r):>7}{subpsat_ever(r):>6}')
    print('-' * W)
    print(f'(pSat = {PSAT:.0f} Pa; iface = max cells with '
          f'{ALPHA_LO}<alpha_v<{ALPHA_HI}; subPsat = max cells with p<pSat)')

    # per-case detail
    for r in reports:
        print('\n' + '=' * W)
        print(f'  {r["name"]}')
        print('-' * W)
        lg = r['log']
        print(f'  log: ended={lg["ended"]}  last_time={lg["last_time"]}  '
              f'bounding={lg["bounding_events"]}  warnings={lg["warnings"] or "none"}')
        if lg['co_max']:
            print(f'       Co max: start {lg["co_max"][0]:.3g}  peak {max(lg["co_max"]):.3g}  '
                  f'end {lg["co_max"][-1]:.3g}')
        if lg['deltaT']:
            print(f'       deltaT: start {lg["deltaT"][0]:.3g}  min {min(lg["deltaT"]):.3g}  '
                  f'end {lg["deltaT"][-1]:.3g}')
        print(f'  fields written: {", ".join(r["fields_seen"]) or "none"}')
        if r['extra_source_fields']:
            print(f'  >> source-like fields found: {r["extra_source_fields"]}')
        else:
            print('  >> no mass-transfer/source field written to disk')
        da = delta_alpha(r)
        if da:
            print(f'  alpha.vapor: max {da["t0_max"]:.4f} -> {da["t1_max"]:.4f}  '
                  f'(range over run [{da["min_ever"]:.4f}, {da["max_ever"]:.4f}])  '
                  f'moved={da["moved"]}')
        # DECISIVE: is the phase-change source actually nonzero anywhere?
        srcflds = sorted(f for f in r['series'] if f.startswith('dgdt') or f in r['extra_source_fields'])
        for sf in srcflds:
            s = r['series'][sf]
            lo = min(v['min'] for v in s.values()); hi = max(v['max'] for v in s.values())
            tag = '(NONZERO -> source computed)' if max(abs(lo), abs(hi)) > 1e-25 else '(identically zero)'
            print(f'  SOURCE {sf}: [{lo:.3e}, {hi:.3e}]  {tag}')
        for fld in ('p', 'T'):
            s = r['series'].get(fld, {})
            if s:
                ts = sorted(s.keys(), key=float)
                lo = min(v['min'] for v in s.values())
                hi = max(v['max'] for v in s.values())
                print(f'  {fld}: over run min {lo:.4g}  max {hi:.4g}  '
                      f'(final mean {s[ts[-1]]["mean"]:.4g})')
        # verdict
        moved = da and da['moved']
        sub = subpsat_ever(r); iface = interface_ever(r)
        v = []
        if not moved:
            v.append('phase fraction never changed -> cavitation source inert here')
        if sub == 0 and 'vapor' in r['name'].lower():
            v.append('p never dropped below pSat -> no vaporization driving force')
        if iface == 0:
            v.append('no interface cells -> kinematic (interface-based) transfer cannot act')
        if v:
            print('  VERDICT: ' + '; '.join(v))

    # dump machine-readable
    def _ser(o):
        return sorted(o) if isinstance(o, set) else o
    with open('diag.json', 'w') as f:
        json.dump(reports, f, indent=1, default=_ser)
    print('\n' + '=' * W)
    print('  wrote diag.json  (send me this file, or paste the tables above)')
    print('=' * W)

if __name__ == '__main__':
    main()
