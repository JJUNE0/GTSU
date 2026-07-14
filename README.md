# GTSU — AI-Based Crane Control System

An end-to-end AI control pipeline for industrial overhead cranes (gantry/trolley/hoist). The system collects expert operator demonstrations via PLC, trains imitation learning models, and deploys them for real-time crane control with a PyQt5 HMI.

---

## Project Structure

```
GTSU/
├── k_tech/          # Behavioral Cloning (BC) pipeline for K-Tech crane
├── lstm/            # LSTM / ResNet sequential model pipeline
├── hmi_app/         # PyQt5 HMI with YOLO-based grab-angle detection
├── dymola_rl/       # Sim-based RL training (SAC / TD3) via Dymola FMU
└── ilidar_api_ros/  # iLiDAR sensor API & ROS integration
```

---

## System Overview

```
┌──────────┐   TCP/IP (state)   ┌─────────────────────────────┐
│   PLC    │ ─────────────────► │  PC  (AI Inference Engine)  │
│  (Crane) │ ◄───────────────── │  model → command            │
└──────────┘  TCP/IP (command)  └─────────────────────────────┘
                                         │
                              ┌──────────▼──────────┐
                              │   PyQt5 HMI App     │
                              │  (monitor / log)    │
                              └─────────────────────┘
```

- **State packet (PLC → PC, 100 bytes):** trolley/hoist/gantry direction, position, speed + joystick
- **Command packet (PC → PLC, 100 bytes):** trolley/hoist/gantry direction & speed

---

## Modules

### `k_tech/` — Behavioral Cloning Pipeline

Train and deploy a BC agent on a real K-Tech crane.

| Script | Purpose |
|---|---|
| `data_collection.py` | Receive PLC state over TCP and log to CSV |
| `data_processing.py` | Convert raw CSV to offline RL dataset (`.pkl`) |
| `data_augmentation.py` | Mirror/augment demonstrations |
| `train_bc.py` | Train MLP or Random Forest regressor on (state → action) |
| `agent.py` | Real-time inference: recv thread → model → send thread |
| `plc_hmi_app.py` | Full GUI combining agent + live plots |
| `inference_test.py` | Offline playback of a trained policy |

**Quick start**

```bash
cd k_tech

# 1. Collect data (run while operator drives crane)
python data_collection.py

# 2. Process raw logs
python data_processing.py

# 3. (Optional) Augment dataset
python data_augmentation.py

# 4. Train a model
python train_bc.py -m random_forest          # or -m mlp
python train_bc.py -m random_forest -d       # with augmentation

# 5. Run the HMI + AI agent
python plc_hmi_app.py
```

**State space (9 features)**

| Feature | Type |
|---|---|
| Trolley / Hoist / Gantry direction | INT |
| Trolley / Hoist / Gantry position (m) | REAL |
| Trolley / Hoist / Gantry speed | REAL |

**Action space (2 outputs):** `target_trolley_speed`, `target_hoist_speed`

---

### `lstm/` — Sequential Model Pipeline

LSTM and ResNet models that capture temporal dependencies across time windows.

| Script | Purpose |
|---|---|
| `data_merge.py` | Merge multiple episode CSVs |
| `data_augmentation.py` | Episode-level data augmentation |
| `data_processing.py` | Feature engineering (error, time, acceleration) |
| `train_lstm.py` | Train LSTM (many-to-one, seq_len=5) |
| `train_resnet.py` | Train 1-D ResNet on time-window sequences |
| `play_lstm.py` | Deploy LSTM model to real crane via PLC |
| `play_resnet.py` | Deploy ResNet model to real crane via PLC |

**LSTM architecture:** `input → LSTM(128, 2 layers) → FC → action`

**ResNet architecture:** 1-D temporal residual blocks over sliding window inputs

**Exports:** TorchScript (`.pt`) for deployment (`lstm_robot_deploy.pt`)

---

### `hmi_app/` — Operator HMI Application

Full-featured PyQt5 desktop app for monitoring and controlling the crane.

**Key features**
- Real-time PLC state display (position, speed, direction)
- Live AI command visualization (charts, logs)
- YOLO-based grab angle detection from USB camera (OpenCV + Ultralytics)
- AI on/off toggle with manual override
- Session data logging to CSV

**Dependencies**

```bash
pip install PyQt5 torch ultralytics opencv-python scikit-learn joblib pandas matplotlib
```

```bash
cd hmi_app
python main.py
```

---

### `dymola_rl/` — Simulation-Based RL

Train SAC or TD3 agents in a physics-accurate Dymola FMU crane simulation before deploying to hardware.

**Crane environment (`CraneEnv`)**

| | |
|---|---|
| State | `[theta, xt, vt, L, xg, yg, target_x, target_y]` |
| Action | `[trolley_acceleration, rope_winding_rate]` |
| Reward | `exp(-0.1·distance) − 0.2·time_penalty` + goal/safety bonuses |
| Done | reach target (< 0.2 m), swing limit (> 45°), boundary, timeout (20 s) |

**Quick start**

```bash
cd dymola_rl
pip install -r requirement.txt

# Train SAC (default)
python main.py

# Train TD3
python main.py algorithm=td3

# Resume from checkpoint
python main.py load_model=true load_checkpoint_dir=logs/SAC/CraneEnv-v0/2025-10-15_16-57-59/
```

Config is managed by [Hydra](https://hydra.cc/). See `configs/` for algorithm and environment parameters.

---

### `ilidar_api_ros/` — iLiDAR Sensor Integration

ROS package and Python API for the iLiDAR iTFS-80 / iTFS-110 ToF sensors used for spatial awareness around the crane.

See [`ilidar_api_ros/README.md`](ilidar_api_ros/README.md) for setup and usage.

---

## Requirements

### Core (BC / LSTM pipeline)
```
torch
scikit-learn
pandas
numpy
joblib
```

### HMI App
```
PyQt5
ultralytics    # YOLOv8
opencv-python
matplotlib
```

### Dymola RL
```
torch
gymnasium
hydra-core
fmpy           # FMU simulation
wandb
matplotlib
```

---

## PLC Communication Protocol

All communication is TCP/IP with fixed-length binary packets (100 bytes, little-endian).

**PLC → PC (state)**

| Offset | Format | Name |
|---|---|---|
| 0 | `<h` | plc_trolley_dir |
| 2 | `<h` | plc_hoist_dir |
| 4 | `<h` | plc_gantry_dir |
| 20 | `<f` | plc_trolley_pos |
| 24 | `<f` | plc_hoist_pos |
| 28 | `<f` | plc_gantry_pos |
| 32 | `<f` | plc_trolley_speed |
| 36 | `<f` | plc_hoist_speed |
| 40 | `<f` | plc_gantry_speed |
| 44 | `<h` | joystick_trolley |
| 46 | `<h` | joystick_hoist |

**PC → PLC (command)**

| Offset | Format | Name |
|---|---|---|
| 0 | `<h` | trolleyDir |
| 4 | `<h` | trolleySpeed |
| 6 | `<h` | hoistDir |
| 10 | `<h` | hoistSpeed |
| 12 | `<h` | gantryDir |
| 16 | `<h` | gantrySpeed |

Default ports: state `2450`, command `2452`

---

## License

See individual sub-package LICENSE files.
