# Interceptor Swarm Simulator: C2 Engineering Console

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Pygame](https://img.shields.io/badge/UI-Pygame-green.svg)](https://www.pygame.org/)

A high-fidelity, professional-grade Air Defense Command & Control (C2) engineering simulator. This tool is designed for technical evaluation of interceptor guidance laws (PN, APN, OGL) against maneuvering swarm threats.

---

## 🛰️ Key Features

### 1. Professional C2 Interface
- **Tactical PPI Radar Display**: Rotating sweep line, persistence glow, and CRT scanline effects.
- **Operator Workflow**: Manual, Semi-Auto, and Full-Auto engagement modes with realistic authorization delays.
- **Deep Telemetry**: Live tracking of Zero-Effort Miss (ZEM), G-load, Seeker Lock Quality, and Estimated Time to Impact (ETI).

### 2. Engineering & Analysis
- **Monte Carlo Campaign Engine**: Run automated batches of 50-100 simulations with randomized initial conditions to generate statistical confidence intervals for P(Kill).
- **Advanced Guidance Laws**: Selectable Proportional Navigation (PN), Augmented PN (APN), and Optimal Guidance Law (OGL).
- **After Action Review (AAR)**: Comprehensive post-engagement technical report including kinematics analysis and performance assessment.

### 3. Realistic Physics & Entities
- **Adaptive Evasion**: Attackers increase zig-zag intensity and perform burst maneuvers when interceptors are detected in close proximity.
- **Fuel & Seeker Models**: Interceptors have finite fuel and dynamic seeker states (Searching -> Acquired -> Locked).
- **Threat Classification**: Distinguishes between Drones, Fast Missiles, and Jets with unique RCS and kinematic profiles.

### 4. Mission Management
- **Scenario System**: Built-in scenarios including Mass Swarm Attacks, High-Evasion Threats, and Mixed-Asset Strikes.
- **Replay System**: Record engagements and replay them at variable speeds (0.25x to 4x) for detailed analysis.
- **Data Export**: Export engagement reports and Monte Carlo raw data to CSV/Text for external processing.

---

## 🚀 Installation

### Prerequisites
- Python 3.10 or higher
- `pip` package manager

### Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/your-username/interceptor-swarm-simulator.git
   cd interceptor-swarm-simulator
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## 🎮 How to Run

Launch the main console:
```bash
python main.py
```

### Key Bindings

| Key | Function |
| :--- | :--- |
| **`S`** | **Scenario Selector** (Open menu to change mission) |
| **`M` / `1-3`** | **Engagement Mode** (Manual / Semi-Auto / Full-Auto) |
| **`G`** | **Guidance Mode** (Cycle PN / APN / OGL) |
| **`C`** | **Monte Carlo** (Run statistical batch analysis) |
| **`L`** | **Replay** (Toggle playback of last engagement) |
| **`X`** | **Export** (Save report to disk) |
| **`F1-F4` / `Q-T`**| **Simulation Speed** (0.5x to 4x) |
| **`ENTER`** | **Authorize Launch** (Engage selected target) |
| **`SPACE`** | **Select Next Threat** |
| **`P`** | **Pause/Resume** |
| **`R`** | **System Reset** |
| **`ESC`** | **Exit** |

---

## 📊 Technical Background

### Guidance Laws
- **PN (Proportional Navigation)**: Standard line-of-sight rate based guidance.
- **APN (Augmented PN)**: Compels the interceptor to lead the target by accounting for target acceleration—critical for zig-zagging threats.
- **OGL (Optimal Guidance)**: High-gain law designed for minimum miss distance in high-G environments.

### P(Kill) Estimation
The system calculates real-time kill probability using a Gaussian distribution based on the current Zero-Effort Miss (ZEM) relative to the lethal radius of the interceptor warhead.

---

## 📄 License
Distributed under the MIT License. See `LICENSE` for more information.

## 🤝 Contributing
Contributions are welcome for more guidance laws, sensor models (ECM/Jamming), or 3D visualization.

---
**Disclaimer**: This is a technical simulation tool for engineering analysis.
