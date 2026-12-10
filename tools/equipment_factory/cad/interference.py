"""Mechanical interference QA of a generated reel, on the exact B-rep (no meshes).

    python -I cad/interference.py SPEC.json OUT.json

Moves the parts the way the reel works and measures the common volume of every pair that may meet:
  - the spool group (Spool, LineClip, DragKnob) over the oscillation stroke (-s/2 .. +s/2 along the axis);
  - the rotor group (Rotor + the closed bail) turning about the spool axis;
  - the bail (arm, roller, wire, holder, screws) swinging open about its hinge axis 0 .. open_angle_deg;
  - the crank (arm + knob) turning about the drive axis;
and reports the minimum clearance of the key pairs at rest. A pair touching by design (the bail arm on its
boss' seat, screws in their counterbores) is listed as 'contact' when the overlap is below 0.05 mm^3.
"""
import gc
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
from OCP.BRepGProp import BRepGProp  # noqa: E402
from OCP.GProp import GProp_GProps  # noqa: E402
from build123d import Axis, Location, Vector  # noqa: E402

from cad.reel_front import FrontDragReel  # noqa: E402

_n = 0
TOL = 0.05   # mm^3: below this an overlap is a touching contact (tessellation/boolean noise)


def common_volume(a, b):
    # a quick enlarged box only rejects far pairs; the optimal one (BRepBndLib.AddOptimal) crashed OCC (access
    # violation) after ~20 min of thousands of moved copies; garbage is collected every 50 checks
    global _n
    _n += 1
    if _n % 50 == 0:
        gc.collect()
    bb1, bb2 = a.bounding_box(optimal=False), b.bounding_box(optimal=False)
    if (bb1.max.X < bb2.min.X or bb2.max.X < bb1.min.X or bb1.max.Y < bb2.min.Y or bb2.max.Y < bb1.min.Y or
            bb1.max.Z < bb2.min.Z or bb2.max.Z < bb1.min.Z):
        return 0.0
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    if not op.IsDone():
        return float('nan')
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), g)
    return abs(g.Mass())


def clearance(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    return d.Value() if d.IsDone() else float('nan')


def rot(shape, origin, axis, deg):
    return shape.rotate(Axis(Vector(*origin), Vector(*axis)), deg)


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path, encoding="utf-8"))
    r = FrontDragReel(spec)
    t0 = time.time()
    P = {}
    for _, fn in r.components():
        for name, (shape, _) in fn().items():
            P[name] = shape
    print("[qa] parts built in %.1f s: %s" % (time.time() - t0, sorted(P)))
    stroke = spec['gear']['oscillation_stroke']
    open_deg = spec['bail']['open_angle_deg']
    py = spec['rotor']['pivot_y']
    cy, cz = spec['body']['crank_axis']
    static = ['Body', 'SidePlate', 'RearProtector', 'Screws']
    spool = ['Spool', 'LineClip', 'DragKnob']
    bail = ['BailArm', 'Roller', 'BailWire', 'BailHolder', 'BailScrews']
    rotor = ['Rotor'] + bail
    crank = ['Crank', 'Knob']
    rows = []

    def check(case, A, B):
        v = common_volume(A[1], B[1])
        state = 'clash' if v > TOL else ('contact' if v > 0 else 'free')
        rows.append(dict(case=case, a=A[0], b=B[0], overlap_mm3=round(v, 3), state=state))
        if state == 'clash':
            print("[qa] CLASH %-28s %s x %s  %.2f mm^3" % (case, A[0], B[0], v))

    # 1. at rest, every pair of different groups
    groups = [static, spool, rotor, crank]
    for gi, g in enumerate(groups):
        for h in groups[gi + 1:]:
            for a in g:
                for b in h:
                    check('rest', (a, P[a]), (b, P[b]))
    # 2. oscillation x rotor turn (the two arms repeat every 180 deg)
    for dy in (-stroke / 2, -stroke / 4, 0.0, stroke / 4, stroke / 2):
        S_ = {n: P[n].moved(Location((0, dy, 0))) for n in spool}
        for th in range(0, 180, 20):
            R_ = {n: rot(P[n], (0, 0, 0), (0, 1, 0), th) for n in rotor}
            for a in spool:
                for b in rotor:
                    check('osc %+.1f / rotor %d' % (dy, th), (a, S_[a]), (b, R_[b]))
        for a in spool:
            for b in static:
                check('osc %+.1f' % dy, (a, S_[a]), (b, P[b]))
    # 3. rotor turn vs body
    for th in range(0, 360, 30):
        for a in rotor:
            Ra = rot(P[a], (0, 0, 0), (0, 1, 0), th)
            for b in static:
                check('rotor %d' % th, (a, Ra), (b, P[b]))
    # 4. bail swing (about the hinge axis X through (0, py, 0), the opening's sign from the generator) vs the spool at
    #    both stroke ends, the rotor, the body
    sign = r.points.get('BailOpenSign', 1.0)
    for ph in range(0, int(open_deg) + 1, 10):
        B_ = {n: rot(P[n], (0, py, 0), (1, 0, 0), sign * ph) for n in ['BailWire', 'Roller', 'BailArm', 'BailHolder']}
        for dy in (-stroke / 2, stroke / 2):
            for a in B_:
                for b in spool:
                    check('bail %d / osc %+.1f' % (ph, dy), (a, B_[a]), (b, P[b].moved(Location((0, dy, 0)))))
        for a in ['BailWire', 'Roller']:
            check('bail %d' % ph, (a, B_[a]), ('Rotor', P['Rotor']))
            for b in static:
                check('bail %d' % ph, (a, B_[a]), (b, P[b]))
    # 5. crank turn vs body (drive axis = X through (cy, cz))
    for th in range(0, 360, 30):
        for a in crank:
            Ca = rot(P[a], (0, cy, cz), (1, 0, 0), th)
            for b in static:
                check('crank %d' % th, (a, Ca), (b, P[b]))
    clear = {}
    for a, b in [('Spool', 'Rotor'), ('BailWire', 'Spool'), ('Roller', 'Spool'), ('Rotor', 'Body'),
                 ('Spool', 'Body'), ('DragKnob', 'BailWire'), ('Crank', 'Body'), ('Knob', 'Body')]:
        clear['%s-%s' % (a, b)] = round(clearance(P[a], P[b]), 3)
    clashes = [x for x in rows if x['state'] == 'clash']
    rep = dict(spec=os.path.basename(spec_path), checks=len(rows), clashes=len(clashes),
               contacts=sum(1 for x in rows if x['state'] == 'contact'), clearance_at_rest_mm=clear,
               stroke_mm=stroke, bail_open_deg=open_deg, clash_list=clashes,
               contact_list=[x for x in rows if x['state'] == 'contact'][:40])
    json.dump(rep, open(out, 'w', encoding='utf-8'), indent=1)
    print("[qa] %d checks, %d clashes, %d contacts; clearance %s (%.0f s)" % (
        len(rows), len(clashes), rep['contacts'], clear, time.time() - t0))


if __name__ == '__main__':
    main()
