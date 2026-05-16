"""
Replay recorder and playback engine.
Records every simulation step and can replay at variable speed.
"""
from __future__ import annotations
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class FrameSnapshot:
    """Lightweight snapshot of all entity states at one time step."""
    time: float
    attackers: list   # list of (id_str, pos_x, pos_y, altitude, active, threat_class)
    interceptors: list # list of (id_str, pos_x, pos_y, altitude, active, fuel, target_id)
    intercepts: list   # list of intercept point positions recorded so far


class ReplayRecorder:
    """
    Records entity states at each simulation step.
    Attach to a simulation and call record() after each step.
    """
    def __init__(self, max_frames: int = 20000):
        self.frames: List[FrameSnapshot] = []
        self.max_frames = max_frames

    def record(self, sim) -> None:
        """Take a snapshot from a live Simulation object."""
        if len(self.frames) >= self.max_frames:
            return  # cap storage

        a_snap = [
            (a.id_str,
             float(a.position[0]), float(a.position[1]),
             float(a.altitude),
             a.active,
             getattr(a, 'threat_class', 'DRONE'))
            for a in sim.attackers
        ]
        i_snap = [
            (iv.id_str,
             float(iv.position[0]), float(iv.position[1]),
             float(iv.altitude),
             iv.active,
             float(getattr(iv, 'fuel', 100.0)),
             iv.target.id_str if iv.target else None)
            for iv in sim.interceptors
        ]
        pt_snap = [
            (float(p['pos'][0]), float(p['pos'][1]), float(p['time']))
            for p in sim.intercept_points
        ]
        self.frames.append(FrameSnapshot(
            time=float(sim.time),
            attackers=a_snap,
            interceptors=i_snap,
            intercepts=pt_snap,
        ))

    def clear(self) -> None:
        self.frames.clear()

    @property
    def duration(self) -> float:
        return self.frames[-1].time if self.frames else 0.0

    @property
    def frame_count(self) -> int:
        return len(self.frames)


class ReplayPlayer:
    """
    Iterates through recorded frames for playback.
    The renderer calls current_frame to get what to draw.
    """
    SPEEDS = [0.25, 0.5, 1.0, 2.0, 4.0]

    def __init__(self, recorder: ReplayRecorder):
        self.recorder   = recorder
        self._idx       = 0
        self._speed_idx = 2      # default 1x
        self.active     = False

    def start(self) -> None:
        self._idx   = 0
        self.active = True

    def stop(self) -> None:
        self.active = False

    @property
    def speed(self) -> float:
        return self.SPEEDS[self._speed_idx]

    def speed_up(self) -> None:
        self._speed_idx = min(self._speed_idx + 1, len(self.SPEEDS) - 1)

    def speed_down(self) -> None:
        self._speed_idx = max(self._speed_idx - 1, 0)

    def advance(self, steps: int = 1) -> None:
        """Advance by steps frames."""
        self._idx = min(self._idx + steps, len(self.recorder.frames) - 1)

    def rewind(self, steps: int = 10) -> None:
        self._idx = max(self._idx - steps, 0)

    @property
    def at_end(self) -> bool:
        return self._idx >= len(self.recorder.frames) - 1

    @property
    def current_frame(self) -> Optional[FrameSnapshot]:
        if not self.recorder.frames:
            return None
        return self.recorder.frames[self._idx]

    @property
    def progress(self) -> float:
        """0–1 playback progress."""
        n = len(self.recorder.frames)
        return self._idx / max(n - 1, 1)

    @property
    def current_time(self) -> float:
        f = self.current_frame
        return f.time if f else 0.0
