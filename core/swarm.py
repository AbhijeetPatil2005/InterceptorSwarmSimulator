import numpy as np
from .entities import Drone
from .guidance import compute_command
from .physics import update_position

class Swarm:
    def __init__(self, num_drones, start_pos, max_speed):
        # Initialize drones in a line for simplicity
        self.drones = [Drone(start_pos + np.array([i * 2.0, 0]), [0, 0]) for i in range(num_drones)]
        self.max_speed = max_speed
        
    def update(self, target, dt):
        """
        Updates velocities and positions of all drones in the swarm.
        """
        for drone in self.drones:
            drone.velocity = compute_command(drone, target, self.max_speed)
            update_position(drone, dt)
