"""
Monte Carlo Analysis Engine — runs headless simulations and returns statistics.
"""
import numpy as np
import random
import csv
import os
from datetime import datetime
from core.entities import AttackerDrone, InterceptorDrone, BaseDrone
from core.simulation import Simulation
from core.guidance import augmented_proportional_navigation, proportional_navigation
from core.physics import update_kinematics


SCENARIOS = {
    "BASIC_SWARM": {
        "label": "Basic Swarm (8 targets, low evasion)",
        "n_attackers": 8, "zig_zag": True, "zig_intensity": 1.0,
        "attacker_speed": 62.0, "interceptor_speed": 165.0,
        "n_interceptors": 12,
    },
    "HEAVY_ATTACK": {
        "label": "Heavy Attack (12 targets, low evasion)",
        "n_attackers": 12, "zig_zag": False, "zig_intensity": 0.0,
        "attacker_speed": 80.0, "interceptor_speed": 165.0,
        "n_interceptors": 16,
    },
    "ZIGZAG_HEAVY": {
        "label": "Zig-Zag Heavy (8 targets, high evasion)",
        "n_attackers": 8, "zig_zag": True, "zig_intensity": 2.5,
        "attacker_speed": 62.0, "interceptor_speed": 180.0,
        "n_interceptors": 12,
    },
    "SATURATION": {
        "label": "Saturation (16 targets, mixed)",
        "n_attackers": 16, "zig_zag": True, "zig_intensity": 1.5,
        "attacker_speed": 70.0, "interceptor_speed": 175.0,
        "n_interceptors": 20,
    },
}


def _run_single(scenario_key: str, N: float = 4.0, randomize: bool = True) -> dict:
    """Run one complete headless simulation. Returns result dict."""
    BaseDrone._id_counter = 1
    sc = SCENARIOS[scenario_key]
    sim = Simulation(dt=0.05)

    speed_var = random.uniform(0.85, 1.15) if randomize else 1.0
    pos_var   = random.uniform(-40, 40)    if randomize else 0.0

    for i in range(sc["n_attackers"]):
        pos = np.array([800.0 + i * 55 + pos_var, 420.0 + 80.0 * i + pos_var])
        spd = sc["attacker_speed"] * speed_var
        vel = np.array([-46.0 * speed_var, -16.0 * speed_var])
        a = AttackerDrone(pos, vel, max_speed=spd, zig_zag=sc["zig_zag"])
        if randomize and sc["zig_zag"]:
            a.base_velocity = vel * random.uniform(0.9, 1.1)
        sim.add_attacker(a)

    launched = 0
    max_i = sc["n_interceptors"]
    base = np.array([0.0, 0.0])
    zem_list = []
    prev_target_vel = {}

    # Simple auto-engagement loop
    for step in range(5000):  # max 250s at dt=0.05
        sim.step()

        # Miss detection
        for a in sim.attackers:
            if a.active and a.position[0] < -80:
                a.active = False

        # Auto launch
        if step % 20 == 0 and launched < max_i:
            eng = {iv.target for iv in sim.interceptors if iv.active}
            free = [a for a in sim.attackers if a.active and a not in eng]
            if free:
                tgt = min(free, key=lambda a: float(np.linalg.norm(a.position - base)))
                iv = InterceptorDrone(base.copy(), np.array([12.0, 55.0]),
                                      max_speed=sc["interceptor_speed"])
                sim.launch_interceptor(iv, specific_target=tgt)
                launched += 1

        # Approximate ZEM for each active engagement
        for iv in sim.interceptors:
            if iv.active and iv.target and iv.target.active:
                los = iv.target.position - iv.position
                ld = float(np.linalg.norm(los))
                if ld < 1: continue
                ls = los / ld
                vr = iv.target.velocity - iv.velocity
                clos = -float(np.dot(vr, ls))
                tgo = ld / max(clos, 0.5)
                vperp = vr - np.dot(vr, ls) * ls
                zem_list.append(float(np.linalg.norm(vperp) * tgo))

        if not any(a.active for a in sim.attackers):
            break

    miss = sum(1 for a in sim.attackers if not a.active and
               a.position[0] <= -80)
    intercepts = sim.successful_intercepts
    total = sc["n_attackers"]
    pk = intercepts / total * 100 if total > 0 else 0.0
    avg_zem = float(np.mean(zem_list)) if zem_list else 999.0
    min_zem = float(np.min(zem_list)) if zem_list else 999.0

    return {
        "pk": pk,
        "intercepts": intercepts,
        "miss": miss,
        "launched": launched,
        "avg_zem": avg_zem,
        "min_zem": min_zem,
        "duration": sim.time,
    }


def run_monte_carlo(scenario_key: str, n_runs: int = 50,
                    N: float = 4.0,
                    progress_cb=None) -> dict:
    """
    Run n_runs simulations and aggregate statistics.
    progress_cb(i, n_runs) called after each run for UI updates.
    Returns aggregate results dict.
    """
    results = []
    for i in range(n_runs):
        r = _run_single(scenario_key, N=N, randomize=True)
        results.append(r)
        if progress_cb:
            progress_cb(i + 1, n_runs)

    pks      = [r["pk"]       for r in results]
    zems     = [r["avg_zem"]  for r in results]
    launched = [r["launched"] for r in results]
    durations= [r["duration"] for r in results]

    pk_mean = float(np.mean(pks))
    pk_std  = float(np.std(pks))
    # 95% CI (normal approximation)
    ci95_lo = pk_mean - 1.96 * pk_std / (n_runs**0.5)
    ci95_hi = pk_mean + 1.96 * pk_std / (n_runs**0.5)

    return {
        "scenario":     scenario_key,
        "scenario_lbl": SCENARIOS[scenario_key]["label"],
        "n_runs":        n_runs,
        "pk_mean":       pk_mean,
        "pk_std":        pk_std,
        "pk_min":        float(np.min(pks)),
        "pk_max":        float(np.max(pks)),
        "ci95_lo":       max(0.0, ci95_lo),
        "ci95_hi":       min(100.0, ci95_hi),
        "avg_zem":       float(np.mean(zems)),
        "avg_launched":  float(np.mean(launched)),
        "avg_duration":  float(np.mean(durations)),
        "success_rate":  sum(1 for p in pks if p == 100.0) / n_runs * 100,
        "raw":           results,
        "timestamp":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def export_report(aar: dict, mc: dict | None, filepath: str) -> str:
    """
    Export a formatted text report (AAR + optional MC).
    Returns the filepath written.
    """
    lines = []
    sep = "=" * 65
    lines += [sep,
              "  AIR DEFENSE INTERCEPTOR SWARM SIMULATOR",
              "  ENGAGEMENT REPORT",
              f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
              sep, ""]

    # AAR section
    lines += ["AFTER ACTION REVIEW", "-" * 40]
    for k, v in aar.items():
        lines.append(f"  {k:<30}: {v}")
    lines.append("")

    # Monte Carlo section
    if mc:
        lines += [sep,
                  "MONTE CARLO ANALYSIS RESULTS", "-" * 40,
                  f"  Scenario             : {mc['scenario_lbl']}",
                  f"  Simulation Runs      : {mc['n_runs']}",
                  f"  Timestamp            : {mc['timestamp']}",
                  "",
                  f"  P(Kill) Mean         : {mc['pk_mean']:.2f}%",
                  f"  P(Kill) Std Dev      : {mc['pk_std']:.2f}%",
                  f"  P(Kill) Min          : {mc['pk_min']:.2f}%",
                  f"  P(Kill) Max          : {mc['pk_max']:.2f}%",
                  f"  95% Confidence Int.  : [{mc['ci95_lo']:.2f}%, {mc['ci95_hi']:.2f}%]",
                  f"  Full-Success Rate    : {mc['success_rate']:.1f}%",
                  f"  Avg ZEM              : {mc['avg_zem']:.2f} m",
                  f"  Avg Interceptors Used: {mc['avg_launched']:.1f}",
                  f"  Avg Engagement Time  : {mc['avg_duration']:.1f} s",
                  ""]
        # CSV of raw runs
        csv_path = filepath.replace(".txt", "_raw.csv")
        with open(csv_path, "w", newline="") as cf:
            w = csv.DictWriter(cf, fieldnames=mc["raw"][0].keys())
            w.writeheader(); w.writerows(mc["raw"])
        lines.append(f"  Raw run data: {csv_path}")

    lines += ["", sep, "END OF REPORT", sep]

    with open(filepath, "w") as f:
        f.write("\n".join(lines))

    return filepath
