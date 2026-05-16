import numpy as np
import random

class BaseDrone:
    _id_counter = 1
    def __init__(self, position, velocity, max_speed=15.0, prefix="DRN"):
        self.position  = np.array(position, dtype=float)
        self.velocity  = np.array(velocity, dtype=float)
        self.max_speed = max_speed
        self.active    = True
        self.id_str    = f"{prefix}-{BaseDrone._id_counter:03d}"
        BaseDrone._id_counter += 1
        self.altitude  = random.uniform(500, 4500)   # 2.5-D altitude (m MSL)


class AttackerDrone(BaseDrone):
    """
    Attacker/threat drone with adaptive zig-zag evasion.
    Evasion intensity increases when a radar lock is detected (proximity-based).
    """
    # Threat classes affect visual colour and physics
    THREAT_CLASSES = {
        "DRONE":    {"color_hint": "RED",    "rcs": 0.01, "speed_mult": 1.0},
        "MISSILE":  {"color_hint": "ORANGE", "rcs": 0.05, "speed_mult": 1.4},
        "FAST_JET": {"color_hint": "YELLOW", "rcs": 0.5,  "speed_mult": 1.8},
    }

    def __init__(self, position, velocity, max_speed=10.0, zig_zag=False,
                 threat_class="DRONE", zig_intensity=1.0):
        super().__init__(position, velocity, max_speed, prefix="TGT")
        self.zig_zag       = zig_zag
        self.base_velocity = self.velocity.copy()
        self.time_alive    = 0.0
        self.threat_class  = threat_class
        self.zig_intensity = zig_intensity   # multiplier on weave amplitude
        self.threat_meta   = self.THREAT_CLASSES.get(threat_class,
                                                      self.THREAT_CLASSES["DRONE"])
        self.altitude = random.uniform(200, 3000) if threat_class == "MISSILE" \
                        else random.uniform(1000, 5000)

    def update_behavior(self, dt, threat_proximity: float = 9999.0):
        """
        Update attacker state.
        threat_proximity: distance to nearest interceptor (m).
                         Causes adaptive evasion when < 400 m.
        """
        self.time_alive += dt
        if not self.zig_zag:
            return

        # Adaptive intensity: ramps up when interceptor is near
        adaptive = self.zig_intensity
        if threat_proximity < 400:
            adaptive *= (1.0 + (400 - threat_proximity) / 200.0)

        weave_amp  = 14.0 * adaptive + random.uniform(-3, 3)
        weave_freq = 1.5 + adaptive * 0.3

        norm_v = float(np.linalg.norm(self.base_velocity))
        if norm_v > 0:
            perp = np.array([-self.base_velocity[1],
                              self.base_velocity[0]]) / norm_v
            weave  = perp * weave_amp * np.cos(weave_freq * self.time_alive)

            # Burst manoeuvre on proximity
            if threat_proximity < 200 and random.random() < 0.08:
                weave += perp * random.uniform(-35, 35) * adaptive

            # Periodic random heading kick
            if random.random() < 0.015:
                weave += perp * random.uniform(-20, 20)

            self.velocity = self.base_velocity + weave
            spd = float(np.linalg.norm(self.velocity))
            if spd > self.max_speed:
                self.velocity = (self.velocity / spd) * self.max_speed


class InterceptorDrone(BaseDrone):
    """
    Interceptor missile with fuel model.
    Fuel depletes over time; when exhausted the missile becomes inactive.
    """
    FUEL_BURN_RATE = 3.8   # % per second

    def __init__(self, position, velocity, max_speed=20.0,
                 fuel_capacity: float = 100.0):
        super().__init__(position, velocity, max_speed, prefix="INT")
        self.target        = None
        self.fuel          = fuel_capacity      # 0-100 %
        self.fuel_capacity = fuel_capacity
        self.launch_time   = 0.0               # set externally by sim
        self.g_load        = 0.0               # updated by renderer

    def update_fuel(self, dt: float) -> bool:
        """
        Burn fuel. Returns False if fuel exhausted (interceptor should deactivate).
        """
        self.fuel -= self.FUEL_BURN_RATE * dt
        if self.fuel <= 0.0:
            self.fuel   = 0.0
            self.active = False
            return False
        return True

    @property
    def fuel_pct(self) -> float:
        return self.fuel

    @property
    def seeker_status(self) -> str:
        """Simplified seeker state based on fuel and target range."""
        if not self.active:
            return "INERT"
        if self.target is None or not self.target.active:
            return "SEARCHING"
        d = float(np.linalg.norm(self.target.position - self.position))
        if d > 500:   return "SEARCHING"
        if d > 200:   return "ACQUIRED"
        return "LOCKED"
