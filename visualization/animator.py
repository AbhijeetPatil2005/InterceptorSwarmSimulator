import matplotlib.pyplot as plt

def plot_simulation(sim, save_path=None):
    """
    Creates a professional visualization of the simulation paths, showing attackers,
    interceptors, and intercept points.
    """
    plt.figure(figsize=(12, 8))
    ax = plt.gca()
    
    # Plot Attacker Paths (Red)
    for i, path in enumerate(sim.attacker_paths.values()):
        if not path: continue
        x = [p[0] for p in path]
        y = [p[1] for p in path]
        plt.plot(x, y, color='red', linewidth=2, alpha=0.7, label='Attacker Path' if i == 0 else "")
        plt.plot(x[0], y[0], marker='o', color='red', markersize=6)
        
    # Plot Interceptor Paths (Cyan/Blue)
    for i, path in enumerate(sim.interceptor_paths.values()):
        if not path: continue
        x = [p[0] for p in path]
        y = [p[1] for p in path]
        plt.plot(x, y, color='cyan', linewidth=2, alpha=0.8, label='Interceptor Path' if i == 0 else "")
        plt.plot(x[0], y[0], marker='s', color='blue', markersize=6)
        
    # Plot Intercept Points (Yellow Stars)
    if sim.intercept_points:
        ip_x = [p[0] for p in sim.intercept_points]
        ip_y = [p[1] for p in sim.intercept_points]
        plt.scatter(ip_x, ip_y, c='yellow', edgecolors='black', marker='*', s=350, label='Intercept Point', zorder=5)
        
    plt.title('Advanced Drone Swarm Interception', fontsize=16, fontweight='bold')
    plt.xlabel('X Position [m]', fontsize=12)
    plt.ylabel('Y Position [m]', fontsize=12)
    
    # Setup Grid and Limits
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.axis('equal')
    
    # Legend handling
    plt.legend(loc='upper right', fontsize=12, framealpha=0.9)
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Plot saved to {save_path}")
        
    plt.show()
