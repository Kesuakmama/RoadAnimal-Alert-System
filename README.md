# RoadAnimal Alert 🛣️🐄

### AI-Based Road Animal Detection and Driver Warning System

**RoadAnimal Alert** is a complete, working computer vision application designed to assist drivers and traffic operators by detecting animals near or on roads, evaluating whether they have entered a virtual road danger zone, calculating real-time risk, issuing audible and visual alerts, capturing photographic evidence, and recording verifiable event history in an SQLite database accessible through a real-time web dashboard.

---

## 1. Problem

Wildlife-vehicle collisions and stray animal accidents represent a critical road safety crisis globally, particularly on rural highways, forest reserves, and unlit suburban roads. Drivers often have limited reaction time when cows, stray dogs, deer, horses, or goats suddenly venture into vehicle lanes.

## 2. Solution

RoadAnimal Alert provides proactive driver assistance through an automated vision pipeline:
1. Detects animals in video streams or live webcams using Ultralytics YOLO.
2. Filters out non-animal objects (vehicles, pedestrians, signs) to prevent false warnings.
3. Tracks individual animals across consecutive frames using ByteTrack.
4. Computes whether the animal's ground contact is within a virtual road danger zone (SAFE, NEAR ROAD, ON ROAD).
5. Computes transparent scene-level risk (LOW, MEDIUM, HIGH).
6. Fires non-intrusive voice warnings and flashing visual HUD banners with rate-limiting cooldowns.
7. Captures annotated photographic evidence to `evidence/` on high-risk incursions.
8. Stores all events in a local SQLite database for history analysis and interactive dashboard telemetry.

---

## 3. Technology Stack

Built using clean, beginner-friendly technologies without unnecessary cloud or framework complexity:

- **Language:** Python 3.10+
- **Computer Vision:** OpenCV (`opencv-python`)
- **Deep Learning:** Ultralytics YOLOv8 (`ultralytics`)
- **Object Tracking:** ByteTrack (integrated in YOLOv8)
- **Backend API & Web Server:** Flask
- **Database:** SQLite3 (standard library)
- **Voice Synthesis:** Native Windows Speech Synthesizer (`System.Speech.Synthesis`)
- **Frontend Dashboard:** Pure HTML5, CSS3, Vanilla JavaScript, and Chart.js

---

## 4. Main Pipeline Architecture

```
Camera Feeds (Highway / Wildlife / Rural / Mountain / Dashcam)
       │
       ▼
   OpenCV Frame Capture
       │
       ▼
 YOLOv8 Object Detection (models/animal_model.pt)
       │
       ▼
 Animal Class Filtering (backend/config.py)
       │
       ▼
 ByteTrack Animal Tracking (Persistent Track IDs)
       │
       ▼
 Road Danger Zone Polygon Test (backend/road_zone.py)
       │
       ▼
 Risk Engine Evaluation (LOW / MEDIUM / HIGH)
       │
       ▼
 Alert System (Visual Banner + Windows TTS Voice Alert)
       │
       ├──► Evidence Capture (evidence/animal_*.jpg)
       └──► SQLite Database (database/road_animal.db)
                │
                ▼
          Flask REST API & Live MJPEG Stream
                │
                ▼
       Interactive Web Dashboard & Analytics
```

---

## 5. Multi-Camera Channels

RoadAnimal Alert supports multiple camera channels monitoring different road sectors and animal environments:

| Channel ID | Camera Feed Name | Target Environment & Animals | Default File / Device |
|---|---|---|---|
| `cam1` | **Camera 1: Highway Corridor** | Highway crossing with cattle, cows, and livestock | `videos/road.mp4` |
| `cam2` | **Camera 2: National Park Sector** | Forest reserve crossing with bison and large wildlife | `videos/road_cam2_wildlife.mp4` |
| `cam3` | **Camera 3: Rural Junction** | Rural roadway with bulls, cows, and livestock incursions | `videos/road_cam3_bulls.mp4` |
| `cam4` | **Camera 4: Mountain Pass** | Mountain road with sheep flock and roaming herds | `videos/road_cam4_sheep.mp4` |
| `webcam` | **Live Vehicle Dashcam** | Real-time USB webcam or laptop camera | Camera Device Index `0` |

---

## 6. Folder Structure

```
Roadanimal/
├── backend/
│   ├── __init__.py           # Package marker
│   ├── config.py             # Global configurable thresholds, classes, camera channels
│   ├── detector.py           # YOLO detector & class filtering
│   ├── road_zone.py          # Virtual trapezoid danger zone & pointPolygonTest
│   ├── risk_engine.py        # Transparent LOW/MEDIUM/HIGH risk rules
│   ├── tracker.py            # ByteTrack wrapper for track ID persistence
│   ├── alerts.py             # Cooldown manager, visual banner & voice synthesis
│   ├── evidence.py           # Snapshot capture & deduplication
│   ├── database.py           # SQLite connection, queries & statistics
│   └── app.py                # Flask server, REST APIs & live MJPEG worker
│
├── database/
│   └── road_animal.db        # SQLite database storing real detections
│
├── evidence/
│   └── animal_*.jpg          # High-risk detection photographic snapshots
│
├── frontend/
│   ├── index.html            # Single-page web dashboard (5 functional pages)
│   ├── style.css             # Dark/Light professional styling, responsive cards
│   └── script.js             # API polling, Chart.js graphs, multi-camera switching
│
├── models/
│   └── animal_model.pt       # YOLOv8 weight file (default: COCO pretrained)
│
├── output/
│   └── road_animal_output.mp4 # Processed output video from detect.py
│
├── tests/
│   ├── test_full_suite.py    # Comprehensive test suite covering all requirements
│   └── test_*.py             # Unit test modules
│
├── videos/
│   ├── road.mp4              # Camera 1: Highway Corridor (Cattle)
│   ├── road_cam2_wildlife.mp4# Camera 2: National Park Sector (Wildlife)
│   ├── road_cam3_bulls.mp4   # Camera 3: Rural Junction (Bulls)
│   └── road_cam4_sheep.mp4   # Camera 4: Mountain Pass (Sheep)
│
├── detect.py                 # Standalone CLI computer vision script
├── requirements.txt          # Python dependencies
└── README.md                 # Complete documentation
```

---

## 7. Installation & Quick Start (Windows PowerShell)

Open PowerShell and navigate to the project directory:

```powershell
cd D:\Roadanimal
```

### Step 1: Create and Activate Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Step 2: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: Run the Application

#### Option A: Run the Web Dashboard Application (Recommended)
```powershell
python backend/app.py
```
Open your browser and navigate to:
**http://127.0.0.1:5000**

#### Option B: Run Standalone Computer Vision CLI
```powershell
python detect.py
```
To run without interactive window popup (headless):
```powershell
python detect.py --no-view
```

---

## 8. Multi-Camera Operation

### Using the Web Dashboard:
1. Open **http://127.0.0.1:5000**.
2. In the **Camera Feed Selection** dropdown on the Dashboard, choose any channel:
   - `Camera 1: Highway Corridor (Cattle Crossing)`
   - `Camera 2: National Park Sector (Bison & Wildlife)`
   - `Camera 3: Rural Junction (Bulls & Livestock)`
   - `Camera 4: Mountain Pass (Sheep Herd)`
   - `Live Vehicle Dashcam (Webcam 0)`
   - `Custom Video File Path` or `Custom Camera Index`
3. Click **▶ Start Detection**.
4. Switch to the **Live Monitor** tab to view the live annotated feed.
5. In the Live Monitor tab, you can click any of the **Quick Camera Buttons** (`Cam 1`, `Cam 2`, `Cam 3`, `Cam 4`, `Live Dashcam`) to switch live camera feeds on the fly!

### Using the Command Line (`detect.py`):
```powershell
# Run on Camera 1 (Highway)
python detect.py --channel cam1

# Run on Camera 2 (National Park Wildlife)
python detect.py --channel cam2

# Run on Camera 3 (Rural Bulls)
python detect.py --channel cam3

# Run on Camera 4 (Mountain Sheep Herd)
python detect.py --channel cam4

# Stream live from Webcam 0
python detect.py --webcam 0

# Adjust confidence threshold to 50%
python detect.py --conf 0.50
```

---

## 9. Model Configuration & Custom Model Training

### Configurable Model Path
The default model weight is located at `models/animal_model.pt`. You can change this path in `backend/config.py` or directly from the **Settings** page in the Web Dashboard.

### Supported Classes vs. Custom Classes
- **Standard Pretrained YOLOv8 (COCO 80 classes):**
  Natively detects: `cow`, `dog`, `horse`, `sheep`, `cat`, `elephant`, `bear`, `zebra`, `giraffe`.
- **Custom Classes:**
  Classes such as `deer`, `goat`, `camel`, and `wild_boar` require a custom-trained model.

### Step-by-Step Custom Training Workflow:
```
1. Dataset Collection
   Gather 500-2000 images of target wildlife in diverse road conditions.

2. Annotation
   Label animal bounding boxes in YOLO format (txt files) using Roboflow or CVAT.

3. Training
   Train YOLOv8 on your dataset using GPU:
   yolo detect train data=dataset.yaml model=yolov8n.pt epochs=50 imgsz=640

4. Validation
   Check precision, recall, and mAP50 scores in runs/detect/train/

5. Deployment
   Copy best.pt to models/animal_model.pt:
   Copy-Item runs/detect/train/weights/best.pt models/animal_model.pt

6. Verification
   Start the application and verify detection performance.
```

---

## 10. Robust Error Handling

RoadAnimal Alert detects and handles operational errors gracefully without crashing:
- **Missing Model File:** If `models/animal_model.pt` is missing, the application outputs:
  ```
  ERROR: Animal model not found.
  Expected: models/animal_model.pt
  ```
- **Missing Video File:** If the video file is not found, clear path guidance is shown.
- **Camera Unavailable:** If a webcam index cannot be opened or is in use by another application, a descriptive warning is displayed on the UI and terminal.
- **Empty Detections:** The pipeline continues smooth execution and displays `0 active animals`.

---

## 11. Database & REST API Reference

### SQLite Schema (`database/road_animal.db`)
Table: `detections`
| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PRIMARY KEY | Unique auto-increment record ID |
| `animal_type` | TEXT | Animal species (e.g. `COW`, `DOG`, `SHEEP`) |
| `animal_id` | INTEGER | ByteTrack persistent tracking ID |
| `confidence` | REAL | Model confidence (0.0 to 1.0) |
| `zone` | TEXT | `SAFE`, `NEAR ROAD`, or `ON ROAD` |
| `risk_level` | TEXT | `LOW`, `MEDIUM`, or `HIGH` |
| `risk_reason` | TEXT | Transparent explanation for risk rating |
| `timestamp` | TEXT | Format: `YYYY-MM-DD HH:MM:SS` |
| `image_path` | TEXT | Relative path to evidence JPEG |

### REST Endpoints
- `GET /api/status`: Current pipeline status, active camera ID, camera name, FPS, active alert, active animal count.
- `GET /api/cameras`: List of all available multi-camera channels with active indicator.
- `GET /api/detections`: Paginated history records with `?search=`, `?animal=`, `?risk=`, `?zone=`, `?date_from=`, `?date_to=`.
- `GET /api/statistics`: SQLite aggregated distributions, detection timeline, and counts.
- `GET /api/animal_types`: List of distinct detected animal types in the database.
- `GET /api/config` & `POST /api/config`: Read or update confidence threshold and model path.
- `POST /api/start` & `POST /api/stop`: Start or stop the computer vision worker (accepts `camera_id` or `source_path`).
- `GET /video_feed`: Live MJPEG annotated streaming route.
- `GET /evidence/<filename>`: Serves captured snapshot images.

---

## 12. Automated Testing

Run the full automated test suite:

```powershell
python -m pytest tests/ -v
```

### Manual Testing Checklist:
1. [ ] **Video Detection:** Launch `backend/app.py`, start video, verify animal bounding boxes appear.
2. [ ] **Multi-Camera Switching:** Switch between Camera 1 (Cows), Camera 2 (Wildlife), Camera 3 (Bulls), Camera 4 (Sheep), and verify stream updates.
3. [ ] **Tracking:** Verify the same animal retains its Track ID across sequential frames.
4. [ ] **Road Danger Zone:** Verify animals in the lower trapezoid are marked `ON ROAD`.
5. [ ] **Risk Assignment:** Verify animals on the road receive `HIGH` risk with a red badge.
6. [ ] **Voice Warning:** Verify voice alert triggers once and honors the 5.0-second cooldown.
7. [ ] **Evidence Snapshots:** Verify JPEG snapshots are saved to `evidence/`.
8. [ ] **SQLite History:** Verify new records appear in the **Detection History** table.
9. [ ] **Filter and Search:** Type "COW" in the search box; verify only cow records appear.
10. [ ] **Analytics:** Verify Chart.js timeline and distribution charts update with real numbers.
11. [ ] **Stop & Restart:** Stop pipeline and restart with webcam or custom settings.

---

## 13. Safety Notice & Limitations

> **⚠️ Prototype Disclaimer:** RoadAnimal Alert is an experimental driver-assistance aid designed for prototype testing and educational research. It is **not** a certified automotive safety system and must not be used as an autopilot or sole safety mechanism.

### Known Limitations:
- **Low Light & Night Driving:** Standard visible-light cameras require illumination; headlights may cause glare or wash out animal features.
- **Severe Weather:** Heavy rain, dense fog, and snow occlude the lens and degrade detection confidence.
- **Motion Blur:** Rapidly moving vehicles or fast animals cause motion blur reducing detection accuracy.
- **Unusual Poses:** Lying down, sleeping, or occluded animals behind foliage may not be recognized.
- **Image-Space Virtual Zone:** Road danger zones are estimated using 2D perspective geometry rather than 3D LiDAR or stereo depth mapping.

---

## 14. Future Improvements

- Integration with thermal / infrared night-vision camera sensors.
- Stereo camera depth estimation for metric distance (meters) to target.
- Edge deployment on embedded hardware (NVIDIA Jetson / Raspberry Pi with Coral TPU).
- CAN bus integration for vehicle speed adaptive danger zone sizing.
- Custom wildlife model fine-tuned on regional road ecology datasets.
