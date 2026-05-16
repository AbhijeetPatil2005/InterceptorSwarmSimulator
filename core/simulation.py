import numpy as np
from .entities import AttackerDrone, InterceptorDrone
from .guidance import augmented_proportional_navigation, proportional_navigation
from .physics import update_kinematics


class Simulation:
    def __init__(self, dt=0.05, guidance_N: float = 4.0):
        self.attackers   = []
        self.interceptors = []
        self.dt          = dt
        self.guidance_N  = guidance_N   # navigation constant

        self.time                = 0.0
        self.hit_radius          = 6.0   # m — lethal radius
        self.intercept_points    = []
        self.successful_intercepts = 0
        self.fuel_exhausted      = 0     # interceptors lost to fuel

        self.prev_target_vel = {}

    def add_attacker(self, attacker: AttackerDrone):
        self.attackers.append(attacker)
        self.prev_target_vel[id(attacker)] = attacker.velocity.copy()

    def launch_interceptor(self, interceptor: InterceptorDrone,
                           specific_target=None):
        if specific_target and specific_target.active:
            interceptor.target = specific_target
        else:
            active = [a for a in self.attackers if a.active]
            if active:
                interceptor.target = min(
                    active,
                    key=lambda a: float(np.linalg.norm(
                        a.position - interceptor.position)))
        interceptor.launch_time = self.time
        self.interceptors.append(interceptor)

    def step(self):
        # ── 1. Compute nearest interceptor for each attacker (proximity evasion) ──
        active_ivs = [iv for iv in self.interceptors if iv.active]
        proximity  = {}    # id(attacker) -> nearest interceptor distance
        for a in self.attackers:
            if not a.active: continue
            if active_ivs:
                dists = [float(np.linalg.norm(iv.position - a.position))
                         for iv in active_ivs]
                proximity[id(a)] = min(dists)
            else:
                proximity[id(a)] = 9999.0

        # ── 2. Update Attackers ────────────────────────────────────────────────
        for a in self.attackers:
            if not a.active: continue
            self.prev_target_vel[id(a)] = a.velocity.copy()
            a.update_behavior(self.dt, threat_proximity=proximity.get(id(a), 9999.0))
            a.position += a.velocity * self.dt

        # ── 3. Update Interceptors & Detect Hits ──────────────────────────────
        for iv in self.interceptors:
            if not iv.active:
                continue

            # Fuel check
            if not iv.update_fuel(self.dt):
                self.fuel_exhausted += 1
                continue

            # Reassign target if current is gone
            if iv.target is None or not iv.target.active:
                active = [a for a in self.attackers if a.active]
                if active:
                    iv.target = min(
                        active,
                        key=lambda a: float(np.linalg.norm(
                            a.position - iv.position)))
                else:
                    iv.position += iv.velocity * self.dt
                    continue

            tgt = iv.target
            curr_v = tgt.velocity
            prev_v = self.prev_target_vel.get(id(tgt), curr_v)
            tgt_accel = (curr_v - prev_v) / self.dt

            accel = augmented_proportional_navigation(
                iv, tgt, tgt_accel, N=self.guidance_N)
            update_kinematics(iv, accel, self.dt)

            dist = float(np.linalg.norm(iv.position - tgt.position))
            if dist <= self.hit_radius:
                iv.active  = False
                tgt.active = False
                self.intercept_points.append({
                    'pos':  tgt.position.copy(),
                    'time': self.time,
                })
                self.successful_intercepts += 1

        self.time += self.dt
