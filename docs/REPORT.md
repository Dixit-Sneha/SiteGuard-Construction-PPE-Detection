# Technical Report — SiteGuard

**Project:** SiteGuard — AI-Based Construction Site PPE Compliance and Spatial Safety Monitoring (`v3.0.0`)

---

## 1. Executive Summary
SiteGuard is a security-hardened, real-time construction site safety monitoring platform that automates Personal Protective Equipment (PPE) compliance checks (`Hardhat`, `Safety Vest`, `Mask`) alongside spatial hazard detection (polygon danger-zone intrusions and worker-machinery proximity alerts). Built using FastAPI, SQLAlchemy, OpenCV, YOLOv8/ONNX Runtime, and COCO-17 pose estimation, the system incorporates SORT-style Hungarian multi-object tracking, 15-frame temporal majority voting, encrypted persistent RTSP/webcam/video camera onboarding, RBAC + IDOR access controls, and automated CSV/PDF safety audit reporting. Local CPU benchmarking measures a **40.8% inference latency reduction** with ONNX Runtime (`84.86 ms` vs. `143.44 ms` PyTorch, reaching `11.78 FPS`) alongside **`87/87` passing automated verification tests**.

## 2. Problem Definition
1. Prevent transient occlusion false alarms through tracked per-worker temporal smoothing and persistence timers.
2. Accurately associate worn PPE to anatomical body zones (head, face, torso) rather than held equipment.
3. Monitor user-drawn spatial danger zones and heavy machinery proximity buffers simultaneously.
4. Provide authenticated, SSRF-safe, persistent multi-camera onboarding and encrypted RTSP credential handling.

## 3. Objectives
- Integrate dual PyTorch/ONNX PPE detection with optional COCO-17 pose keypoints.
- Implement per-camera Hungarian bipartite tracking (`IoUTracker`) and 15-frame temporal smoothing.
- Support polygon danger-zone drawing/detection and struck-by machinery proximity rules.
- Build persistent RTSP/host-webcam/prerecorded-video/demo camera onboarding with bounded concurrency.
- Harden all APIs and UI surfaces using Argon2id, `HS256` JWTs, CSRF tokens, RBAC, IDOR checks, and Bandit/pip-audit verification.

## 4. Baseline & Limitations Addressed
Initial open-source PPE prototypes (including the MIT-licensed `Construction-PPE-Detection` starting reference) operated as unauthenticated single-stream endpoints lacking pose-aligned assignment, polygon zones, ONNX optimization, encrypted camera credential storage, SSRF protection, and multi-camera lifecycle bounds.

## 5. System Architecture
SiteGuard implements a layered architecture:
- **Capture & Lifecycle Layer** (`app/camera/`)
- **Vision & Spatial Engine** (`app/core/detector.py`, `pose.py`, `tracker.py`, `ppe_assigner.py`, `safety_zones.py`, `violation_checker.py`)
- **Security & Persistence Layer** (`app/core/security.py`, `crypto.py`, `url_validator.py`, `upload_validator.py`, `app/db/models.py`)
- **API & Presentation Layer** (`app/api/routes/*`, `app/static/*`)

```text
Client Browser (login.html -> index.html + app.js)
   │  HTTPS/HTTP + HttpOnly JWT Cookie + X-CSRF-Token
   ▼
FastAPI Gateway + SecurityHeadersMiddleware
   ├── Auth/RBAC/IDOR + RateLimiter
   ├── CameraManager (MAX_ACTIVE_CAMERAS=4, _infer_lock, Reconnect Backoff)
   │     ├── RTSPSource / WebcamSource / FileSource
   │     ├── PPEDetector (ONNX/PyTorch) + PoseEstimator (COCO-17)
   │     └── IoUTracker -> analyze_persons -> PPEStatusSmoother -> ViolationChecker
   ├── AlertDispatcher (DB + Email + Webhook) & fpdf2 ReportGenerator
   └── SQLite / PostgreSQL (`users`, `revoked_tokens`, `cameras`, `safety_zones`, `violations`, `alert_log`)
```

## 6. Requirements
- **Software**: Python `>=3.11` (tested `3.12.4`), FastAPI, SQLAlchemy, OpenCV, ONNX Runtime, Ultralytics, PyJWT, Argon2-CFFI, SciPy, FPDF2.
- **Hardware**: Multi-core x86_64/ARM64 CPU (optional NVIDIA CUDA GPU for faster throughput), `>=4 GB` RAM, optional RTSP/USB cameras.

## 7. Methodology
1. **Detection & Preprocessing**: `640x640` letterboxing + ONNXRuntime float32 inference + class-offset OpenCV `NMSBoxes` (`iou=0.45`, `conf=0.50`).
2. **Tracking**: Constant-velocity prediction + Hungarian assignment (`scipy.optimize.linear_sum_assignment`).
3. **Pose-Guided PPE Binding**: Computes `head_region`, `face_region`, and `torso_region` from COCO-17 keypoints; verifies fractional overlap `>= 0.30`.
4. **Spatial Rules**: Normalizes ankle foot point `[15, 16]` for ray-casting `point_in_polygon`; checks `MACHINERY_PROXIMITY_RATIO=0.35`.
5. **Temporal Confirmation**: 15-frame majority vote + per-track/rule `VIOLATION_PERSIST_SECONDS=10` and `ALERT_COOLDOWN_SECONDS=10`.

## 8. Implementation Highlights
Covers [security.py](../app/core/security.py), [crypto.py](../app/core/crypto.py), [url_validator.py](../app/core/url_validator.py), [manager.py](../app/camera/manager.py), [cameras.py](../app/api/routes/cameras.py), and [app.js](../app/static/app.js).

## 9. Database Design
Six normalized relational tables in [models.py](../app/db/models.py):
- `users` (`id`, `username`, `password_hash`, `role`, `is_active`, `allowed_camera_ids`, `created_at`)
- `revoked_tokens` (`jti`, `username`, `expires_at`, `revoked_at`)
- `cameras` (`id`, `name`, `location`, `source_type`, `source_uri`, `is_demo`, `enabled`, `is_active`, `operational_status`, `last_error`, `last_connected_at`, `timeout_seconds`, `encrypted_credentials`, `metadata_json`, `owner_id`, `created_at`, `updated_at`)
- `safety_zones` (`id`, `camera_id`, `name`, `zone_type`, `polygon_json`, `is_active`, `created_at`)
- `violations` (`id`, `camera_id`, `violation_type`, `severity`, `confidence`, `timestamp`, `frame_path`, `track_id`, `details`, `resolved_at`, `resolved_by`, `resolution_note`)
- `alert_log` (`id`, `violation_id`, `handler_type`, `sent_at`, `success`, `error_msg`)

## 10. API Design
REST + WebSocket endpoints under `/api/v1`: `/auth/*`, `/cameras/*` (CRUD, `/test`, `/test-connection`, `/discover/webcams`, `/upload-video`, `/start`, `/stop`, `/status`, `/snapshot`, `/stream`), `/cameras/{id}/zones/*`, `/violations/*` (list, resolve, CSV export, PDF report), `/analytics/*`, `/inference/*`, `/demo/start`, `/health`, `/metrics/prometheus`.

## 11. Testing & Empirical Evaluation
`pytest` suite (`87/87` passing), Bandit (`0` Medium/High issues), `pip-audit` (`0` vulnerabilities), Ruff lint (`0` errors). Full breakdown in [TESTING_AND_EVALUATION.md](testing/TESTING_AND_EVALUATION.md).

- **PyTorch CPU (`Model/ppe.pt`)**: `143.44 ms` mean (`6.97 FPS`)
- **ONNX Runtime CPU (`Model/ppe.onnx`)**: `84.86 ms` mean (`11.78 FPS`, **40.8% faster**)
- **Simulated 15% Detection Drop Smoother Ablation**: `16 -> 0` false violation frames (`100%` reduction)

## 12. Engineering Trade-offs & Limitations
- Shared inference lock vs. duplicate model instances in memory; `/snapshot` fleet cards vs. persistent MJPEG connection starvation; pure-stdlib HKDF-CTR-HMAC credential crypto.
- Model `Model/ppe.pt` inherited from upstream baseline; no local annotated test set to measure real-world `mAP@50`.
- Physical RTSP/USB cameras untested locally due to hardware absence.
- 2D proximity uses bounding-box padding rather than calibrated 3D camera homography.
- Runtime `ultralytics` dependency introduces `AGPL-3.0` licensing considerations.

## 13. References
- Nath, N. D., Behzadan, A. H., & Paal, S. G. (2020), *Automation in Construction*, 112, 103085
- Wang, Z. et al. (2021), *Sensors*, 21(10), 3478
- Gallo, G. et al. (2022), *IEEE Access*
- Redmon, J. et al. (2016), *IEEE CVPR*
- Bewley, A. et al. (2016), *IEEE ICIP* (SORT)
- Kuhn, H. W. (1955), *Naval Research Logistics Quarterly* (Hungarian Method)
- Kim, D. et al. (2019), *Automation in Construction*, 99, 168-182
- Luo, X. et al. (2019), *Automation in Construction*, 104, 1-13
- Biryukov, A. et al. (2021), *RFC 9106* (Argon2)

## 14. Appendices
- **Appendix A:** Environment variables (`.env.example`)
- **Appendix B:** CLI scripts (`scripts/create_user.py`, `scripts/export_onnx.py`, `scripts/benchmark.py`)
- **Appendix C:** Provenance & Upstream Attribution ([IMPLEMENTATION_PROVENANCE.md](audit/IMPLEMENTATION_PROVENANCE.md))
