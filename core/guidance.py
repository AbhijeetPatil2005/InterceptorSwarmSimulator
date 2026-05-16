import numpy as np

def proportional_navigation(interceptor, target, N=3.0):
    """
    Proportional Navigation (PN).
    Commands an acceleration proportional to the Line-Of-Sight (LOS) rate.
    """
    los = target.position - interceptor.position
    distance = np.linalg.norm(los)
    
    if distance < 1e-3:
        return np.zeros(2)
        
    los_dir = los / distance
    v_rel = target.velocity - interceptor.velocity
    
    # LOS rate vector calculation
    los_rate_vector = (v_rel - np.dot(v_rel, los_dir) * los_dir) / distance
    los_rate = np.linalg.norm(los_rate_vector)
    
    if los_rate > 0:
        # Acceleration direction is perpendicular to LOS
        accel_dir = los_rate_vector / los_rate
        closing_velocity = -np.dot(v_rel, los_dir)
        
        if closing_velocity > 0:
            acceleration = N * closing_velocity * los_rate * accel_dir
            return acceleration
            
    # Fallback to simple pursuit if PN isn't viable
    desired_velocity = los_dir * interceptor.max_speed
    return (desired_velocity - interceptor.velocity) * 2.0

def augmented_proportional_navigation(interceptor, target, target_acceleration, N=3.0):
    """
    Augmented Proportional Navigation (APN).
    Takes target acceleration into account, which is crucial against maneuvering targets.
    """
    pn_accel = proportional_navigation(interceptor, target, N)
    
    los = target.position - interceptor.position
    distance = np.linalg.norm(los)
    
    if distance < 1e-3:
        return pn_accel
        
    los_dir = los / distance
    
    # Augment PN acceleration with target's acceleration component perpendicular to LOS
    a_t_perp = target_acceleration - np.dot(target_acceleration, los_dir) * los_dir
    apn_accel = pn_accel + (N * a_t_perp / 2.0)
    
    return apn_accel
