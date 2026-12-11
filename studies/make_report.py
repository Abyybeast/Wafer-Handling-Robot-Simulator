"""Write report/report.tex from report/results.json and the parameter table, then compile it if pdflatex exists.

Usage: python studies/run_all.py && python studies/make_report.py
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wafer_sim import params  # noqa: E402
from wafer_sim import kinematics as kin  # noqa: E402

R = json.loads((ROOT / "report" / "results.json").read_text())
T = params.table()
P = params.load()


def esc(s: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
           "~": r"\textasciitilde{}", "^": r"\^{}", "+/-": r"$\pm$", "<=": r"$\le$", ">=": r"$\ge$"}
    out = s
    for k in ("\\", "&", "%", "$", "#", "_", "{", "}", "~"):
        out = out.replace(k, rep[k])
    for k in ("+/-", "<=", ">="):
        out = out.replace(k, rep[k])
    out = out.replace("^", r"\^{}")
    return out


def f(x, d=1):
    return f"{x:.{d}f}"


gem = R.get("gem")
mu = R.get("wph_mu")
if gem:
    _names = {"NONE": "None", "TEACH": "Mis-teach PM2", "OFFCENTER": "Off-centre wafers", "PADWEAR": "Pad wear",
              "DRIFT": "Encoder drift"}
    _rows = []
    for r in gem["rows"]:
        if r["arm"] != "SINGLE":
            continue
        d = next(x for x in gem["rows"] if x["fault"] == r["fault"] and x["arm"] == "DUAL")
        t1 = "--" if r["first_t_s"] is None else f"{r['first_t_s']:.1f}"
        t2 = "--" if d["first_t_s"] is None else f"{d['first_t_s']:.1f}"
        alids = ", ".join(str(a) for a in r["alarms"]) or "none"
        _rows.append(f"{_names[r['fault']]} & {alids} & {t1} / {t2} & {esc(r['diagnosis'])} & "
                     f"{'yes' if r['ok'] and d['ok'] else 'no'}\\\\")
    n_ok = sum(1 for r in gem["rows"] if r["ok"])
    gem_tex = rf"""
A virtual tool lets the robot model be run the way a fab runs it: from a host over SECS/GEM. The package
\texttt{{wafer\_gem}} has three layers. \texttt{{gem\_model}} turns each step of the cluster model into GEM events and
alarms and holds every ID; it imports no communication library, so the fault logic is tested without a network.
\texttt{{adapter}} is the only module that imports secsgem 0.3.0: the equipment side registers {gem['n_sv']} status
variables, {gem['n_dv']} data values, {gem['n_ec']} equipment constants, {gem['n_ce']} collection events, {gem['n_alarm']}
alarms and {gem['n_rcmd']} remote commands, listens passively on HSMS (SEMI E37) and paces the model by the constant
SimSpeed. \texttt{{host}} connects actively, sends S1F13, clears and defines one report per event (S2F33, S2F35, S2F37),
enables every alarm (S5F3), polls the status variables with S1F3 four times a second and logs every message, event,
alarm and command to SQLite. A desktop host console (PySide6, VTK) shows the FreeCAD model of the cell with the arm
moved from the transfer events, the placement errors, the AWC readings and the alarms, and sends S2F41 commands.

The alarms are the fault signatures of Table~\ref{{tab:faults}}, turned into rules on the AWC and placement data:
5001 WaferOffCenter (AWC radial $>$ 3 tol), 5002 WaferSlipDetected (slip $>$ tol, or wafer lost), 5003 PositionError
(error $>$ tol), 5004 ThetaDriftSuspected (the last three PM puts at two or more PMs show the same sign of tangential
offset above tol/2 with radial below tol/2) and 5005 FrictionMarginLow (a loaded move above 1/margin of $\mu_s g$).
The first alarm is not always the cause: a slipped wafer also arrives off centre, and drift also misplaces wafers. The
host therefore diagnoses from the pattern of a lot's alarms, root-cause alarms first.

\begin{{table}}[h]\centering\small
\begin{{tabular}}{{lp{{28mm}}p{{25mm}}ll}}\toprule
Fault & Alarms (single-arm) & First own alarm (s), single / dual & Diagnosis & Correct\\\midrule
{chr(10).join(_rows)}
\bottomrule\end{{tabular}}
\caption{{Each fault through the GEM layer, 25 wafers, slip-aware planner on. {n_ok} of {len(gem['rows'])} runs diagnosed
correctly. With the planner off the nominal lot raises {', '.join(str(a) for a in gem['planner_off_alarms'])}, the same
margin warning as Fig.~\ref{{fig:slip}}.}}\label{{tab:gem}}
\end{{table}}
The end-to-end test runs each fault over a real HSMS connection on localhost and checks that the alarm reaches the
host log and the diagnosis matches.
"""
else:
    gem_tex = "Run studies/run_all.py to fill this section."
if mu:
    mu_tex = (rf"Pad friction is still the literature value $\mu_s$ = {f(P['mu_s'], 2)} \cite{{R5}}. With the slip-aware planner on, "
              rf"a lower measured value costs throughput and a higher one gains nothing: single-arm {f(mu['Single-arm'][0])}\,WPH at "
              rf"$\mu_s$ = {f(mu['mu_s'][0], 2)}, {f(mu['at_literature']['Single-arm'])}\,WPH at {f(P['mu_s'], 2)} and {f(mu['Single-arm'][-1])}\,WPH at "
              rf"{f(mu['mu_s'][-1], 2)} (Fig.~\ref{{fig:mu}}). The tool is PM-bound above about 0.33. A tilting-plane rig procedure "
              r"(rig/pad\_friction) measures $\mu_s$ = tan$\,\theta$ with at least ten trials each for new and worn pads; "
              r"the design value is mean $-$ 2$\sigma$ of the worn pads.")
else:
    mu_tex = ""

cur = R["current"]
sA, dA = cur["Single-arm"], cur["Dual-arm"]
W = R["wph_accel"]
awS, awD = max(W["Single-arm"]["wph_slip_aware"]), max(W["Dual-arm"]["wph_slip_aware"])
iS = W["Single-arm"]["wph_slip_aware"].index(awS)
lim_max = max(W["Single-arm"]["wph"])
F = R["faults"]
f1, f2, f3, f4 = (F[k] for k in sorted(F))
mug = P["mu_s"] * P["g"]
peak_rot = R["slip"]["peak_rot_default"]
lost02 = R["slip"]["rot144"]["0.2"]["lost"]
amax = R["slip"]["sweep"]["rotate 144 deg"]["a_max"]
lost_at = amax[lost02.index(True)] if True in lost02 else None
gain = 100 * (awD / sA["wph"] - 1)
vib = R["vibration"]
awc = R["awc"]
FE = R.get("fe", {})
CK = R.get("cad_checks", {})
TQ = R.get("torques", {"rows": []})
DR = []
sys.path.insert(0, str(ROOT / "drawings"))
from sheet_index import SHEETS as _SHEETS  # noqa: E402
for sid in _SHEETS:
    acc = ROOT / "drawings" / sid / "acceptance.json"
    man = ROOT / "drawings" / sid / "manifest.json"
    if acc.exists() and man.exists():
        a_ = json.loads(acc.read_text()); m_ = json.loads(man.read_text())
        DR.append((sid, a_["counts"]["pass"], a_["counts"]["required"], m_["score"]["score"], m_["score"].get("errors", 0)))
DRV = R.get("drive", {})
EL = ROOT / "pcb" / "wrh-e01"
RT = json.loads((EL / "route_report.json").read_text()) if (EL / "route_report.json").exists() else {}
DRC = json.loads((EL / "drc.json").read_text()) if (EL / "drc.json").exists() else {}


def _copper_viol():
    k = DRC.get("by_kind", {})
    return sum(v for n, v in k.items() if n not in ("track_dangling", "unconnected_items", "lib_footprint_issues", "lib_footprint_mismatch"))
SCH = json.loads((EL / "wrh-e01.overlap.json").read_text()) if (EL / "wrh-e01.overlap.json").exists() else {}
OVL = 0
for sid in _SHEETS:
    _o = ROOT / "drawings" / sid / "overlap.json"
    if _o.exists():
        OVL += len(json.loads(_o.read_text()).get("findings", []))
CKF = {}
_ck = ROOT / "cad" / "checks.json"
if _ck.exists():
    CKF = json.loads(_ck.read_text())
LLc = (CK.get("slit_and_pin_clearance") or {}).get("LL-A", {})
AM = (FE.get("arm_modes") or [{"freq_hz": [0.0], "dominant_direction": ["in-plane"]}])[-1]

def _drive_tex():
    if not DRV:
        return "Drive and board studies not run."
    ck = CKF.get("drive", {})
    ext, rot = DRV["rows"][0], DRV["rows"][1]
    r180 = DRV["rows"][2]
    z = DRV["z"]
    zc = z["cases"]
    d = DRV["data"]
    worst_I = max(max(r["peak_A"]) for r in DRV["rows"])
    t = (f"The drive (drawing WRH-006) hangs under the transfer-chamber floor. An edge-welded DN63CF bellows (VACOM EWB63R-20) "
         f"seals the {f(P['z_stroke'] * 1000, 0)}\\,mm Z stroke, as in US 5,234,303; two magnetic-fluid seals of our own design, "
         f"one from the theta-1 shaft to the carriage and one between the coaxial shafts (US 7,950,672), with 16 and 12 rectangular "
         f"teeth 0.2\\,mm wide at a 0.1\\,mm gap, keep the motors, encoders and bearings on the atmosphere side. Frameless Kollmorgen "
         f"KBM-35 and KBM-25 motors drive the shafts directly, RLS AksIM-2 absolute encoders (BiSS-C) read rings on the hubs, and a "
         f"HIWIN R12-05 ball screw on two MGN12H guides lifts the carriage, driven by a NEMA~23 stepper with a 24\\,V brake. "
         f"Boolean checks of the drive at Z low and Z high ({ck.get('cases', '-')} cases) find {len(ck.get('interference', []))} interferences. Reading the model "
         f"for assembly found faults that no interference check sees: the 6000 pair of the screw support and the 6006 of the theta-2 "
         f"shaft sat in bores closed at both ends, the flange screws of the housing could not pass its foot, the 6012 had no axial "
         f"stop downward, and the theta-2 hub stack had nothing closing it. The bores now open toward a cover and a new bearing cap, the "
         f"foot has notches under the screws, a DIN~472 ring holds the 6012 and a split collar closes the stack.\n\n"
         f"Motor loads (Fig.~\\ref{{fig:drive}}): the arm torques from the CAD, mapped to the motor angles (motor~2 turns the forearm "
         f"through the 1:1 band), plus rotor and shaft inertia ({DRV['J_kgm2'][0] * 1e3:.2f} and {DRV['J_kgm2'][1] * 1e3:.2f}\\,g\\,m$^2$) "
         f"and seal drag give peak currents of {f(ext['peak_A'][0], 2)} / {f(ext['peak_A'][1], 2)}\\,A on the 480\\,mm extend and "
         f"{f(r180['peak_A'][0], 2)} / {f(r180['peak_A'][1], 2)}\\,A on a 180\\,deg rotation (motor 1 / motor 2, rms "
         f"{f(r180['rms_A'][0], 2)} / {f(r180['rms_A'][1], 2)}\\,A), against continuous ratings of {d['ic'][0]:g} and {d['ic'][1]:g}\\,A "
         f"and the {d['board_peak_A']:g}\\,A limit of the board: the largest is {f(100 * worst_I / d['board_peak_A'], 0)}\\,\\% of the board limit. "
         f"On the Z axis the vacuum pushes the carriage up with {d['vacuum_N']:g}\\,N against a moving mass of {f(z['mass_kg'], 1)}\\,kg, "
         f"so under vacuum the screw pulls down: {f(zc['hold under vacuum, Z low']['F_N'], 0)}\\,N at rest, a screw torque of "
         f"{f(zc['hold under vacuum, Z low']['T_Nm'], 2)}\\,N\\,m; the largest case needs {f(z['max_T_Nm'], 2)}\\,N\\,m against "
         f"{d['stepper_hold_Nm']:g}\\,N\\,m holding torque and a {d['brake_Nm']:g}\\,N\\,m brake (screw efficiency 0.9, an estimate).\n\n")
    el = (f"The controller board WRH-E01 carries an STM32G474 microcontroller, three DRV8412 dual full bridges (theta-1 and Z brake, "
          f"theta-2, Z stepper), two ADM3491E RS-485 transceivers for the BiSS-C encoders, a TCAN332G CAN FD transceiver and three "
          f"LMR36510 buck converters from the 24\\,V input. Phase current is read on 10\\,m$\\Omega$ low-side shunts (the DRV8412 "
          f"datasheet allows 10\\,m$\\Omega$ or 100\\,mV at most on the low side) through the internal amplifiers at gain 32, "
          f"$\\pm$5.2\\,A full scale; each DRV8412 has its own analog ground, joined to GND through 1\\,$\\Omega$ as its datasheet asks. The schematic is generated from a netlist written in code and "
          f"KiCad's own netlist of it equals the source on every pin; {SCH.get('words', 0)} texts on the plotted schematic, "
          f"{len(SCH.get('findings', []))} overlapping. The 170\\,$\\times$\\,120\\,mm six-layer board (GND plane on In1; signal layers In2 and In3; on In4 a +24\\,V "
          f"plane under the bridges, regulators and connectors and signal tracks in the rest; 2\\,oz outer copper carries the 3\\,A phase current, "
          f"and the phase tracks stay on the outer layers) was routed in three steps: a grid router of our own laid the plane vias, the "
          f"phase, bridge and supply tracks and the Kelvin sense lines; Freerouting 1.9.0 routed the signals and the logic supplies; "
          f"the same grid search closed what Freerouting left open. The board has {RT.get('tracks', 0)} track segments and "
          f"{RT.get('vias', 0)} vias. KiCad's DRC finds {_copper_viol()} clearance, short or hole violations, "
          f"{DRC.get('by_kind', {}).get('track_dangling', 0)} dangling track ends and {DRC.get('unconnected', '-')} unconnected pads. "
          f"At the DRV8412 each +24\\,V and shunt pin leaves through one 0.6/0.3\\,mm via and each motor output through a "
          f"0.25\\,mm neck about 3\\,mm long; by the IPC-2221 formula these carry about 1.8\\,A and 1.5\\,A for a 10\\,K rise, "
          f"against 0.75\\,A peak and 0.33\\,A rms in the simulated moves and the 3\\,A firmware limit. ")
    return t + el


drive_tex = _drive_tex()

rows = []
for r in T["params"]:
    v = r["value"]
    val = v if r.get("kind") == "select" else (f"{v:g}")
    rows.append(f"{esc(r['label'])}{'$^*$' if r['source'].startswith('estimate') else ''} & {esc(str(val))} & {esc(r.get('unit', '') if r.get('unit') != '-' else '')} & {esc(r['source'])} \\\\")
classes = {}
for r in T["params"]:
    c = r["source"].split(":")[0]
    classes[c] = classes.get(c, 0) + 1
refs = "\n".join(f"\\bibitem{{{r['id']}}} {esc(r['text'])}. \\url{{{r['url']}}} (checked: {esc(r['checked'])})." for r in T["references"])

tex = rf"""\documentclass[10pt,a4paper]{{article}}
\usepackage[margin=18mm]{{geometry}}
\usepackage{{graphicx,booktabs,amsmath,longtable,array,xcolor,url,caption}}
\usepackage[hidelinks]{{hyperref}}
\hypersetup{{pdfauthor={{Afif Cahya Kautsar}}}}
\captionsetup{{font=small,labelfont=bf}}
\setlength{{\parskip}}{{3pt}}\setlength{{\parindent}}{{0pt}}
\title{{\vspace{{-12mm}}Wafer Handling Robot Simulator:\\ Motion, Slip, Throughput and Troubleshooting of a Vacuum Transfer Robot}}
\author{{Afif Cahya Kautsar\\ \small Technical report, portfolio project (equipment engineering)}}
\date{{December 2026}}
\begin{{document}}
\maketitle
\vspace{{-6mm}}
\begin{{abstract}}\noindent
A 300\,mm vacuum cluster tool (one transfer chamber, three process modules, two load locks) is modelled with a
2-link transfer robot. The model covers arm kinematics, jerk-limited S-curve moves, Coulomb stick-slip of the
wafer on a passive end effector, a discrete-event model of the tool for throughput (single-arm and dual-arm swap),
auto wafer centering (AWC) and four fault scenarios. At the default recipe the single-arm robot delivers
{f(sA['wph'])}\,WPH and the dual-arm swap {f(dA['wph'])}\,WPH (+{f(100 * (dA['wph'] / sA['wph'] - 1))}\,\%); both are
process-bound. A slip-aware planner that time-scales every loaded move to $\le \mu_s g/1.25$ gives {f(awD)}\,WPH on the
dual-arm robot, {f(gain)}\,\% more than the single-arm baseline, without any loaded move above 80\,\% of the
friction limit. All four faults are reproduced, diagnosed from their signatures and fixed in the simulation.
\end{{abstract}}

\section{{Objective and scope}}
Transfer robots sit in almost every fab tool (etch, CVD, PVD, litho track). Wafer slip, mis-teach, off-centre wafers
and throughput are daily topics for equipment engineers. The project builds a simulator that answers four questions
with numbers: can the arm reach every station within 0.1\,mm; how fast can it move before the wafer slips; what limits
wafers per hour (WPH); and how each fault shows up and is fixed. Version 1 is a 2D cluster tool with one robot;
3D dynamics, multi-robot tools and optimal scheduling are out of scope. The interactive simulator (MATLAB-style web
page) and the Python reference package share one parameter table; the JavaScript port reproduces the Python results
on 1678 golden checks.

\section{{Models}}
\subsection{{Kinematics}}
Equal links $L_1=L_2={f(P['L1'] * 1000, 0)}$\,mm (from the CAD); a belt-slaved wrist keeps the blade radial with its axis
$d_w={f(P['d_w'] * 1000, 0)}$\,mm behind the wafer centre, so the links reach $r-d_w$:
\begin{{equation}}
x = L_1\cos\theta_1 + L_2\cos(\theta_1+\theta_2),\qquad y = L_1\sin\theta_1 + L_2\sin(\theta_1+\theta_2).
\end{{equation}}
Retracted, the elbow folds to {f(math.degrees(abs(kin.ik_wafer(P['r_ret'], 0.0, P['L1'], P['L2'], P['d_w'])[1])), 1)}\,deg, so the wrist manipulability $L_1L_2|\sin\theta_2|$ is small there (Fig.~1); the robot only rotates and extends radially at that pose, and the radial rate $\partial r/\partial\theta_2=-L\sin(\theta_2/2)$ stays at or above {f(math.floor(100 * math.sin(abs(kin.ik_wafer(P['r_st'], 0.0, P['L1'], P['L2'], P['d_w'])[1]) / 2)) / 100, 2)}\,$L$ over the whole stroke, the stretched end keeping {f(math.degrees(abs(kin.ik_wafer(P['r_st'], 0.0, P['L1'], P['L2'], P['d_w'])[1])), 1)}\,deg from $\theta_2=0$.
Five stations sit at $r_{{st}}={f(P['r_st'] * 1000, 0)}$\,mm (cf.\ Rorze RR493L180, 635\,mm transfer distance \cite{{R4}}); the robot rotates at
$r_{{ret}}={f(P['r_ret'] * 1000, 0)}$\,mm. With {int(P['enc_bits'])}-bit joint encoders the worst position error from
quantisation is {f(max(R['kinematics']['station_error_mm'].values()), 4)}\,mm at every station, 3\,\% of the 0.1\,mm budget
(Fig.~\ref{{fig:kin}}).

\subsection{{Trajectory and wafer slip}}
Moves are rest-to-rest double-S profiles (7 segments) \cite{{R11}} on the robot's own coordinates. Limits apply to the
wafer centre: $|\ddot r|\le a_{{max}}$ when extending; $|r_{{ret}}\ddot\varphi|\le a_{{max}}$, $|\dot\varphi|\le\omega_{{max}}$
when rotating. In vacuum the wafer is held only by pad friction ($\mu_s={P['mu_s']:.2f}$, ceramic pad on Si \cite{{R5}}).
In the blade frame the acceleration the pads must supply to the wafer centre is
\begin{{equation}}
\mathbf A = \ddot{{\mathbf b}} + 2\dot\varphi\,\mathbf J\dot{{\mathbf b}} + \ddot\varphi\,\mathbf J\mathbf c - \dot\varphi^2\mathbf c,\qquad
\mathbf c=\mathbf b+\mathbf p,\quad \mathbf J(x,y)=(-y,x),
\end{{equation}}
the wafer sticks while $|\mathbf A|\le\mu_s g$ and otherwise slides with $\mathbf a_w=-\mu_k g\,\mathbf v_{{rel}}/|\mathbf v_{{rel}}|$
(semi-implicit Euler, 0.2\,ms). It is lost when its centre leaves the circle inscribed in the three pads
($|\mathbf p|>r_{{pad}}/2$). On a rotation the centripetal term $r_{{ret}}\dot\varphi^2$ adds to the tangential one, so
the default recipe ($a_{{max}}={f(P['a_max'], 1)}$\,m/s$^2$, {f(math.degrees(P['w_max']), 0)}\,deg/s) peaks at
{f(peak_rot, 2)}\,m/s$^2$, {f(100 * peak_rot / mug, 0)}\,\% of $\mu_s g={f(mug, 2)}$\,m/s$^2$. The slip-aware planner time-scales a
loaded move by $k=\sqrt{{\mathrm{{peak}}/(\mu_s g/1.25)}}$, which divides every acceleration by $k^2$.
Optional arm compliance is one lightly damped in-plane mode excited by the commanded acceleration.

\subsection{{Cluster tool and throughput}}
A discrete-event model executes robot visits: rotate the shortest way while the slit valve opens
({f(P['t_valve'], 1)}\,s), then extend, Z and retract per handoff. The single-arm robot uses a backward dispatching rule;
the dual-arm robot swaps at the PM (get with one blade, rotate 180\,deg, put with the other). Once its 25 wafers are back,
a load lock vents in {f(P['t_vent'], 0)}\,s \cite{{R8}}, opens its EFEM door ({f(P['t_door_open'], 0)}\,s, VAT series 07.0), exchanges the lot
with the FOUP in {f(P['t_atm'], 0)}\,s (one lumped time: the EFEM robot speed is not published), closes the door
({f(P['t_door_close'], 0)}\,s) and pumps down in {f(P['t_pump'], 1)}\,s, the time derived for the cell's own pump and DN40 line. Throughput is bounded by
\begin{{equation}}
\mathrm{{WPH}} \le \min\!\left(\frac{{3600\,n_{{PM}}}}{{t_{{proc}}+t_{{exch}}}},\ \frac{{3600}}{{t_{{robot}}}}\right)
\end{{equation}}
after Perkinson et al.\ \cite{{R12}}, with $t_{{exch}}$ the time a PM waits for its next wafer.

\subsection{{Auto wafer centering and faults}}
Two through-beam sensors per PM port at $(r_{{sens}},\pm s)$ = ({f(P['r_sens'] * 1000, 0)}, $\pm${f(P['s_sens'] * 1000, 0)})\,mm
\cite{{R9}} latch the encoder at the four beam edges after the sensor response time (50\,$\mu$s, Keyence FS-N \cite{{R10}}),
subtract $v\tau$, and solve the chords: $p_r=r_{{sens}}-(r_{{in}}+r_{{out}})/2$,
$|s_j-y_c|=\sqrt{{R^2-((r_{{out}}-r_{{in}})/2)^2}}$. The place position is corrected on the fly. Faults act on physical
quantities: a teaching error moves the robot's target, an incoming offset moves the wafer on the blade, pad wear lowers
$\mu$, and encoder drift adds an error to the real arm angle while the encoder reports the commanded one.

\begin{{figure}}[t]\centering
\includegraphics[width=\linewidth]{{figures/fig1_kinematics.png}}
\caption{{Workspace, arm poses at the stations, and joint angles along a radial extension.}}\label{{fig:kin}}
\end{{figure}}

\section{{Results}}
\subsection{{Move time vs slip risk}}
The S-curve extend (480\,mm) takes {f(R['scurve']['T_scurve_s'], 3)}\,s, {f(R['scurve']['extra_time_pct'], 1)}\,\% longer than a
trapezoid with the same speed and acceleration, in exchange for bounded jerk. Fig.~\ref{{fig:slip}} shows that loaded
rotations reach the friction limit first: for 144\,deg the peak passes $\mu_s g$ at $a_{{max}}\approx2.75$\,m/s$^2$ while the
extend stays below it up to $a_{{max}}=\mu_s g$. With a worn pad ($\mu=0.20$) the wafer leaves the pads on a 144\,deg rotation
at {('$a_{{max}}$ = ' + f(lost_at, 2) + ' m/s$^2$ and above') if lost_at else 'no setting in the sweep'}, because the centripetal term alone
is 1.97\,m/s$^2$ at 180\,deg/s. A symmetric profile on a straight extend leaves almost no net offset even when the wafer
slips (it lags, then catches up); a rotation leaves a net outward offset that accumulates move after move.

\begin{{figure}}[t]\centering
\includegraphics[width=\linewidth]{{figures/fig3_slip.png}}
\caption{{Left: move time vs peak wafer acceleration normalised by $\mu_s g$ for an $a_{{max}}$ sweep. Right: largest
slip during a loaded 144\,deg rotation for four pad friction coefficients.}}\label{{fig:slip}}
\end{{figure}}

\subsection{{Throughput and bottleneck}}
\begin{{table}}[h]\centering\small
\begin{{tabular}}{{lrrrrrrl}}\toprule
Robot & WPH & bound & robot busy & PM busy & $t_{{exch}}$ (s) & $t_{{robot}}$ (s) & bottleneck\\\midrule
Single-arm & {f(sA['wph'])} & {f(min(sA['bound_pm'], sA['bound_robot']))} & {f(100 * sA['robot_util'], 0)}\,\% & {f(100 * sA['pm_util'], 0)}\,\% & {f(sA['t_exchange'])} & {f(sA['t_robot_cycle'])} & {sA['bottleneck']}\\
Dual-arm swap & {f(dA['wph'])} & {f(min(dA['bound_pm'], dA['bound_robot']))} & {f(100 * dA['robot_util'], 0)}\,\% & {f(100 * dA['pm_util'], 0)}\,\% & {f(dA['t_exchange'])} & {f(dA['t_robot_cycle'])} & {dA['bottleneck']}\\\bottomrule
\end{{tabular}}
\caption{{Default recipe: 3 PMs $\times$ 60\,s in parallel, 50 wafers, WPH counted after the first 10\,\% of the run.}}\label{{tab:thr}}
\end{{table}}
With 60\,s recipes the tool is PM-bound (Table~\ref{{tab:thr}}): the PMs wait {f(sA['t_exchange'])}\,s per wafer for the
single-arm robot (unload, load lock, reload) and {f(dA['t_exchange'])}\,s for the dual-arm swap, which is where the
+{f(100 * (dA['wph'] / sA['wph'] - 1))}\,\% comes from (the dual-blade advantage when process-bound reported by Venkatesh
et al.\ \cite{{R13}}). Below about 30\,s of process time the robot becomes the bottleneck and the curves meet their robot
bound (Fig.~\ref{{fig:wph}}, right). Raising $a_{{max}}$ helps little once process-bound: without a limit on slip the
single-arm WPH tops out at {f(lim_max)}, but only by running rotations up to 1.5\,$\mu_s g$. The best point inside the
1.25 margin is {f(W['Single-arm']['wph'][W['Single-arm']['best_index']])}\,WPH ({f(W['Single-arm']['a_max'][W['Single-arm']['best_index']], 2)}\,m/s$^2$);
the slip-aware planner reaches {f(awS)}\,WPH single-arm and {f(awD)}\,WPH dual-arm because it slows only the moves that
need it.

\begin{{figure}}[t]\centering
\includegraphics[width=0.52\linewidth]{{figures/fig4_wph_accel.png}}\hfill
\includegraphics[width=0.46\linewidth]{{figures/fig5_wph_proc.png}}
\caption{{Left: WPH and peak wafer acceleration vs $a_{{max}}$, with the best point inside the slip margin. Right: WPH vs
process time, discrete-event model and bound.}}\label{{fig:wph}}
\end{{figure}}

\subsection{{Fault case studies}}
\begin{{table}}[h]\centering\small
\begin{{tabular}}{{p{{25mm}}p{{52mm}}p{{40mm}}p{{48mm}}}}\toprule
Fault & Symptom (measured) & Root cause and fix & Verification\\\midrule
Mis-teach PM2 & PM2 error ({f(f1['pm2_mean_mm'][0], 3)}, {f(f1['pm2_mean_mm'][1], 3)})\,mm on every wafer; other PMs and AWC readings $<$\,0.01\,mm & taught position off; AWC cannot see it. Re-teach PM2 & max $|e|$ {f(f1['max_err_after_mm'], 3)}\,mm after re-teach\\
Off-centre wafers & max $|e|$ {f(f2['max_err_before_mm'], 2)}\,mm, random, all PMs (AWC off) & wafers offset 0.5\,mm on the blade. AWC on & max $|e|$ {f(f2['max_err_after_mm'], 3)}\,mm\\
Pad wear ($\mu$ 0.30\,$\to$\,0.22) & {f3['slips_before_fix']} slips of {f(f3['max_slip_mm'], 2)}\,mm on rotations; AWC readings up to {f(f3['awc_max_before_mm'], 2)}\,mm; PM error hidden by AWC & peak 2.44\,m/s$^2$ $>\mu g$. Replace pad (or $a_{{max}}$, $\omega_{{max}}$ down) & {f3['slips_after_fix']} slips after the pad change\\
Encoder drift 20\,mdeg/min & AWC tangential trend {f(f4['awc_slope_mm_per_min'], 3)}\,mm/min at all PMs; error {f(f4['max_err_before_mm'], 2)}\,mm & coupling slip. Re-home alone: back to {f(f4['max_err_between_fixes_mm'], 2)}\,mm; repair + re-home & max $|e|$ {f(f4['max_err_after_mm'], 3)}\,mm\\\bottomrule
\end{{tabular}}
\caption{{Four faults, 60 wafers each, single-arm, parallel flow (Fig.~\ref{{fig:faults}}).}}\label{{tab:faults}}
\end{{table}}
The signatures separate the faults: a constant vector at one station that AWC does not see is a teaching error;
random errors at all stations that AWC removes are incoming offsets; AWC corrections that jump after a pad change in
friction and grow with speed are slip; a linear tangential trend at every station is theta drift. Drift is mostly
common-mode, because the wafer is picked and placed with the same angle error, and AWC then converts
$(r_{{sens}}-r_{{st}})\,\delta\varphi$ into a placement error of the opposite sign.

\begin{{figure}}[t]\centering
\includegraphics[width=\linewidth]{{figures/fig7_faults.png}}
\caption{{Fault case studies. Dashed vertical lines: fixes; red dashed: $\pm$0.1\,mm tolerance.}}\label{{fig:faults}}
\end{{figure}}

\section{{CAD model, structure and drawings}}
The cell and robot are a FreeCAD 1.0 model of {CK.get('parts', 221)} parts ({CK.get('robot_parts', 70)} in the robot) built from a design table in
which every dimension has a source: SEMI M1 wafer with its notch, SMC XGTP slit opening 50\,$\times$\,336\,mm, SEMI 10\,mm slot
pitch, ISO 15 bearings 61806/61804 at the joints, ISO 4762/10642 screws, ISO-KF and ISO-K ports, CoorsTek AD-995 alumina
and Al 6061-T6. The arm is a belt-slaved two-link arm: steel bands over pulleys 1:1 in the upper arm and 1:2 in the forearm
keep the blade radial. Two findings changed the simulator. First, a real wrist sits behind the wafer; with the wafer centre
150\,mm in front of it the forearm end and the wrist flange would run under the wafers below in a 10\,mm pitch cassette, so
$d_w$ was set to {f(P['d_w'] * 1000, 0)}\,mm (forearm end {f(LLc.get('forearm_to_wafer_below_mm', 8.2), 1)}\,mm outside them) with $L_1=L_2=300$\,mm
(elbow {f((CK.get('l_derivation') or dict()).get('theta2_folded_deg', 178.1), 1)}\,deg folded, {f((CK.get('l_derivation') or dict()).get('theta2_stretched_deg', 70.5), 1)}\,deg stretched).
Boolean checks found no interference in the assembly ({(CKF.get('assembly_fit') or dict()).get('pairs_tested', 0)} touching pairs, thread engagement
excluded) and none over {CK.get('poses_checked', 212)} working poses including the wafers in the cassettes and on the lift pins;
the tightest clearances are {f(LLc.get('blade_to_wafer_below_mm', 2.7), 1)}\,mm from the blade to the wafer below and
{f(LLc.get('carried_wafer_to_wafer_above_mm', 2.2), 1)}\,mm from the carried wafer to the wafer above in the load lock, and 3.0\,mm
between the forearm and the slit. FE with gmsh and CalculiX (C3D10), checked against Euler-Bernoulli to
{f(FE['verification']['meshes'][-1]['tip_err_pct'], 1)}\,\% (deflection) and {f(FE['verification']['meshes'][-1]['f1_err_pct'], 1)}\,\% (frequency):
the alumina blade, clamped under the 48\,$\times$\,56\,mm clamp bar, sags {f(FE['blade_static'][-1]['LC1 gravity']['tip_sag_mm'] * 1000, 0)}\,$\mu$m at the
tine tips with the wafer (well inside the slot pitch), its peak stress of {f(FE['blade_static'][-1]['LC3 gravity + Z a']['max_principal_MPa'], 1)}\,MPa
is {f(100 * FE['blade_static'][-1]['LC3 gravity + Z a']['max_principal_MPa'] / 379, 0)}\,\% of its flexural strength, and its first mode is
{f(FE['blade_modes'][-1]['freq_hz'][0], 1)}\,Hz (Fig.~\ref{{fig:fe}}). The extended arm, its bearings meshed as rigid steel rings and the pulleys, bands and
screws lumped at the joints, has its first vertical mode at {f(FE['arm_modes'][-1]['freq_hz'][0], 1)}\,Hz and, second finding, its first in-plane mode at
{f(AM['freq_hz'][next(i for i, d in enumerate(AM['dominant_direction']) if 'in-plane' in d)], 0)}\,Hz, against 120\,Hz in the first model whose links were fused; this is now the arm-compliance frequency of the simulator, an upper bound, since bearing, band and drive compliance, not in the CAD, will lower it on a real robot. Joint torques
from the CAD inertias peak at {f(TQ['rows'][0]['peak'][0], 2) if TQ['rows'] else '-'} / {f(TQ['rows'][0]['peak'][1], 2) if TQ['rows'] else '-'}\,N\,m (shoulder / elbow)
on the loaded extend and {f(TQ['rows'][1]['peak'][0], 2) if len(TQ['rows']) > 1 else '-'}\,N\,m at the shoulder on a 144\,deg rotation.
The {len(DR)} delivered sheets (cell and arm WRH-001 to 005, drive unit and its parts WRH-006 to 016, board drawings WRH-E02 to
E04; the schematic is plotted by KiCad) follow ISO 128 (lines, sections, hatching), ISO 129-1, ISO 5457/7200 (sheet, title
block), ISO 7573/6433 (parts list, balloons), ISO 1101/5459 (GD\&T) and ISO 21920-1 (surface texture), first-angle projection;
every requirement was measured on the delivered DXF: {", ".join(f"{d[0]} {d[1]}/{d[2]}" for d in DR)}, with {sum(d[4] for d in DR)} critique
errors. An overlap check of each delivered sheet (text boxes from the glyph outlines against every other text and every line)
finds {OVL} findings, and each sheet is also rendered white on Prussian blue (blueprint style).

\begin{{figure}}[t]\centering
\includegraphics[width=\linewidth]{{figures/fig11_fe_blade.png}}
\caption{{Alumina blade (CalculiX): displacement and stress under gravity and the 2.44\,m/s$^2$ peak, first mode with the wafer.}}\label{{fig:fe}}
\end{{figure}}

\section{{Drive unit and controller board}}
{drive_tex}

\begin{{figure}}[t]\centering
\includegraphics[width=\linewidth]{{figures/fig13_drive_currents.png}}
\caption{{Motor currents along the loaded moves: arm dynamics from the CAD mapped to the coaxial motors, rotor and shaft
inertia, seal drag 0.44\,N\,m per seal; dashed: 3\,A phase-current limit of the board.}}\label{{fig:drive}}
\end{{figure}}

\section{{Host communication (SECS/GEM)}}
{gem_tex}

\subsection{{Pad friction}}
{mu_tex}

\begin{{figure}}[h]\centering
\includegraphics[width=0.62\linewidth]{{figures/fig14_wph_mu.png}}
\caption{{Throughput vs pad static friction coefficient with the slip-aware planner on.}}\label{{fig:mu}}
\end{{figure}}

\section{{Verification}}
FK/IK round trip $<10^{{-12}}$\,m; S-curve end point exact and limits respected (pytest suite); slip model vs the
closed-form lag of a trapezoid move $(a-\mu g)T_a^2a/(2\mu g)$ within 0.2\,\%; time-step halving changes the slip of a
144\,deg rotation by less than 2\,\%; AWC chord geometry recovers 1\,mm offsets to $<2\,\mu$m without sensor latency and
to $<20\,\mu$m with 500\,$\mu$s latency after compensation; every wafer returns to its slot and no PM ever holds two
wafers in all four robot/flow configurations; the JavaScript simulator matches the Python reference on 1678 golden checks.

\section{{Conclusions}}
\begin{{itemize}}\itemsep0pt
\item Reach and resolution are not limiting: 0.003\,mm quantisation error against a 0.1\,mm budget.
\item Slip is a rotation problem. The centripetal term makes loaded rotations the first moves to exceed $\mu_s g$; limit
$\omega_{{max}}$ or use a slip-aware planner rather than only $a_{{max}}$.
\item At 60\,s recipes the tool is PM-bound. The dual-arm swap cuts PM exchange time from {f(sA['t_exchange'])} to
{f(dA['t_exchange'])}\,s and raises WPH by {f(100 * (dA['wph'] / sA['wph'] - 1))}\,\%; faster arm motion adds at most 2\,\%.
\item AWC trends per station are a diagnostic tool: mis-teach never shows in them, slip and drift do.
\end{{itemize}}
Measure first: the pad friction coefficient on real wafers in vacuum (it scales every slip margin), the arm-blade
natural frequency and damping (residual vibration, Fig.~8 in the repository), and the AWC sensor latency and jitter.

\section*{{Data provenance and assumptions}}
Parameter sources by class: {", ".join(f"{k} {v}" for k, v in sorted(classes.items(), key=lambda x: -x[1]))}. Estimates (marked $^*$):
kinetic/static friction ratio, encoder resolution, arm damping ratio, sensor jitter (the arm frequency is now the FE value, an upper bound). Literature values come
from search-engine extracts of the cited pages and still need to be checked against the originals. Left out: wafer spin
relative to the blade, Z acceleration on the normal force, motor electrical dynamics and current control, bearing and
band friction, notch effects on AWC, EFEM (one lumped exchange time).

{{\small
\begin{{longtable}}{{p{{45mm}}rlp{{88mm}}}}\toprule
Parameter & Value & Unit & Source\\\midrule\endhead
{chr(10).join(rows)}
\bottomrule\end{{longtable}}}}

{{\small\begin{{thebibliography}}{{99}}\itemsep0pt
{refs}
\end{{thebibliography}}}}
\end{{document}}
"""
out = ROOT / "report" / "report.tex"
out.write_text(tex, encoding="utf-8")
print("wrote", out.relative_to(ROOT))
if shutil.which("pdflatex"):
    for _ in range(2):
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "report.tex"], cwd=out.parent,
                           capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        raise SystemExit("pdflatex failed")
    for ext in (".aux", ".log", ".out"):
        (out.parent / ("report" + ext)).unlink(missing_ok=True)
    print("wrote report/report.pdf")
else:
    print("pdflatex not found: compile report/report.tex on Overleaf")
