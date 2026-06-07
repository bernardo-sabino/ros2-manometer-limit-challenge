<h1 align="center"><strong>ROS2 Manometer Limit Challenge 🎯</strong></h1>

<p align="center">
  <img src="https://img.shields.io/badge/ROS%202-Humble-22314E?style=for-the-badge&logo=ros&logoColor=white" height="25" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" height="25" />
  <img src="https://img.shields.io/badge/Python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54" height="25" />
  <img src="https://img.shields.io/badge/Ultralytics%20YOLO-FF6F00?style=for-the-badge&logo=yolo&logoColor=white" height="25" />
  <img src="https://img.shields.io/badge/SAE-Eletroquad-005C97?style=for-the-badge&logo=sae&logoColor=white" height="25" />
</p>

<p align="center">
  <a href="#about">About</a> • 
  <a href="#the-manometer">The Manometer</a> • 
  <a href="#requirements">Requirements</a> • 
  <a href="#usage">Usage</a> • 
  <a href="#structure">Structure</a> • 
  <a href="#services">Services</a> •
  <a href="#configuration">Configuration</a>
</p>

<p align="center">
  <b>Computer Vision system for reading analog manometers using YOLO Pose.</b><br>
  <i>Developed for the SAE EletroQuad autonomous drone competition (Brazil).</i>
</p>

---

<h2 id="about">📌 About</h2>

This project is part of the software stack for the **SAE EletroQuad** competition — a Brazilian autonomous drone competition organized by SAE Brasil. The system uses computer vision to read the needle position on a specific paper manometer used in the competition's **"Faulty or Not?"** mission.

A trained **YOLO Pose (Keypoints)** model detects the manometer's keypoints (center, base, and needle tip), calculates the relative angle, and determines whether the measured value is **within or outside** the configured pressure limit.

### Features

- 🎯 **Manometer Detection:** Detects the paper manometer from SAE EletroQuad in real-time using YOLO Pose.
- 📐 **Angle Calculation:** Measures the needle's angular position with high precision.
- 🚨 **Limit Alert:** Automatically checks if the reading exceeds the configured threshold.
- 📸 **Snapshot Capture:** Saves detection images for auditing in `detections/`.
- 🌐 **Web Streaming:** Live web interface with event history.

---

<h2 id="the-manometer">📄 The Manometer</h2>

This system is specifically designed for the **SAE EletroQuad paper manometer**, a custom printed manometer used in the autonomous drone competition missions. Below is a reference sample:

<p align="center">
  <img src="assets/manometer-sample.png" alt="SAE EletroQuad Paper Manometer Sample" width="400" style="border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.3);" />
  <br>
  <i>SAE EletroQuad paper manometer — the target object for this detection system.</i>
</p>

The model is trained to recognize:
- **Keypoint 0 — Center:** Center of the dial.
- **Keypoint 1 — Base:** Fixed reference point (0 mark).
- **Keypoint 2 — Tip:** Needle tip.

The angle mapping translates the needle position to the corresponding pressure value, which is then compared against the configured limit.

---

<h2 id="requirements">📋 Requirements</h2>

- **Docker Engine** and **Docker Compose** installed.
- **Linux** with V4L2 support (USB camera).
- **NVIDIA GPU** with CUDA (recommended for YOLO performance, but not required).

---

<h2 id="usage">🚀 Usage</h2>

### 1. Clone the repository

```bash
git clone https://github.com/your-username/ros2-manometer-limit-challenge.git
cd ros2-manometer-limit-challenge
```

The trained YOLO model (`gauge-detector.pt`) is already included in `models/`.

### 2. Build the Docker image

```bash
docker compose build
```

### 3. Run the system

Single command to build and start all services with automatic camera detection:

```bash
./run.sh
```

This will automatically open a **tmux** session with three stacked panes:

```
┌──────────────────────────────────┐
│  src/cam_bridge.py (camera)      │
├──────────────────────────────────┤
│  src/manometer-detection.py      │
├──────────────────────────────────┤
│  src/stream.py (web server)      │
└──────────────────────────────────┘
```

To detach from tmux without stopping services: `Ctrl+B, D`
To reattach: `docker attach ros2-manometer`

> 💡 **Manual execution (without tmux):** To run scripts individually in separate terminals:
> ```bash
> ./run.sh python3 src/cam_bridge.py              # Terminal 1
> ./run.sh python3 src/manometer-detection.py     # Terminal 2
> ./run.sh python3 src/stream.py                  # Terminal 3
> ```

### 4. Access the web interface

Open your browser at: **http://localhost:8080**

The interface will display:
- 📹 **Live stream** with YOLO detections (bounding boxes + angle)
- 🖼️ **Snapshot carousel** with captured images
- 📊 **Event history** (within / exceeded limit)

---

<h2 id="services">⚙️ Services</h2>

### `src/cam_bridge.py` — Camera Publisher
- **Published topics:**
  - `/image_raw` (sensor_msgs/Image)
  - `/image_raw/compressed` (sensor_msgs/CompressedImage)
- **Description:** Captures video from V4L2 device and publishes via ROS 2.

### `src/manometer-detection.py` — Detection Node
- **Subscribed topics:**
  - `/camera_info` (sensor_msgs/CameraInfo)
  - `/image_raw/compressed` (sensor_msgs/CompressedImage)
- **Published topics:**
  - `/manometer_reached` (std_msgs/Bool) — indicates manometer was found
  - `/debug/manometer` (sensor_msgs/CompressedImage) — debug overlay image
  - `/manometer_status` (std_msgs/String) — "within" or "exceeded" status
- **Service clients:**
  - `/out_of_boundary` (std_srvs/Empty)
  - `/in_boundary` (std_srvs/Empty)

### `src/stream.py` — Web Server
- **Endpoint:** `http://localhost:8080`
- **Stream:** `/stream.mjpg` (MJPEG)
- **API:**
  - `/api/images` — lists saved snapshots
  - `/api/history` — event history
  - `/logs/<filename>` — image download

---

<h2 id="structure">📂 Project Structure</h2>

```
ros2-manometer-limit-challenge/
├── docker/
│   └── Dockerfile            # ROS 2 Humble based image
├── src/
│   ├── cam_bridge.py         # Camera capture node
│   ├── manometer-detection.py  # YOLO detection node
│   └── stream.py             # Flask web server
├── models/
│   └── gauge-detector.pt     # Trained YOLO Pose model
├── assets/
│   └── manometer-sample.png  # SAE EletroQuad paper manometer reference
├── detections/               # Saved snapshots (auto-created)
├── docker-compose.yml        # Service orchestration
├── run.sh                    # Execution script with automatic camera detection
├── start.sh                  # Tmux script to start all services
├── .dockerignore             # Files ignored by Docker
└── README.md                 # Documentation
```

---

<h2 id="configuration">⚙️ Configuration</h2>

Key parameters can be adjusted directly in the code:

| Parameter | Location | Default | Description |
|---|---|---|---|
| `manometer_limit` | `src/manometer-detection.py` | `40` | Pressure limit for alert |
| `waiting_time` | `src/manometer-detection.py` | `7.0` | Wait time between detections (s) |
| `confiability` | `src/manometer-detection.py` | `0.8` | YOLO minimum confidence |
| `STABILITY_THRESHOLD` | `src/manometer-detection.py` | `1` | Consecutive frames for stabilization |
| `ANGLE_TOLERANCE` | `src/manometer-detection.py` | `5.0` | Angular tolerance for stability (°) |
| stream port | `src/stream.py` | `8080` | Web server port |

---

<p align="center">
  <i>Open-source project for the SAE EletroQuad autonomous drone competition.</i><br><br>
  Built with dedication by me.
</p>