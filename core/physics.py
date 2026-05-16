import numpy as np

def update_kinematics(entity, acceleration, dt):
    """
    Updates the velocity and position of an entity using Euler integration.
    Acceleration is applied to update velocity, and velocity is capped at max_speed.
    """
    entity.velocity += acceleration * dt
    
    # Cap velocity at max_speed
    speed = np.linalg.norm(entity.velocity)
    if speed > entity.max_speed:
        entity.velocity = (entity.velocity / speed) * entity.max_speed
        
    entity.position += entity.velocity * dt
