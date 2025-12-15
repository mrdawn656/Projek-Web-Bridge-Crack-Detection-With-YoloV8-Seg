import io
import os
import json
import zipfile
import logging
from typing import List, Optional

import numpy as np
import cv2
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import Response, JSONResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ===========================
# CONFIG
# ===========================
YOLO_MODEL = "best2.pt"
APRILTAG_SIZE_CM = 4.0
APRILTAG_FAMILY = "tag36h11"
TAG_MARGIN_PX = 8
SETCONF = 0.25

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

app = FastAPI(title="Bridge Crack Detector")
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def index():
    page = os.path.join("static", "index.html")
    if os.path.exists(page):
        return FileResponse(page)
    return JSONResponse({"error": "index.html not found"}, status_code=500)

class ThresholdRequest(BaseModel):
    setconf: float

@app.get("/get_conf")
def get_conf():
    return {"setconf": SETCONF}

@app.post("/set_conf")
def set_conf(req: ThresholdRequest):
    global SETCONF
    SETCONF = req.setconf
    return {"status": "ok", "new_value": SETCONF}

# AprilTag
try:
    from pupil_apriltags import Detector as AprilDetector
    APRILTAG_AVAILABLE = True
    logger.info("AprilTag module loaded")
except Exception:
    APRILTAG_AVAILABLE = False
    logger.warning("AprilTag NOT installed")

# Skeleton
try:
    from skimage.morphology import skeletonize
    SKIMAGE_AVAILABLE = True
except Exception:
    SKIMAGE_AVAILABLE = False
    logger.warning("scikit-image NOT installed")

# YOLO
try:
    from ultralytics import YOLO
    model = YOLO(YOLO_MODEL)
    logger.info(f"YOLO loaded: {YOLO_MODEL}")
except Exception:
    logger.exception("Failed to load YOLO")
    model = None


# Initialize AprilTag detector
april_detector: Optional[AprilDetector] = None
if APRILTAG_AVAILABLE:
    try:
        april_detector = AprilDetector(
            families=APRILTAG_FAMILY,
            nthreads=1,
            quad_decimate=1.0,
            quad_sigma=0.0,
            refine_edges=1,
            decode_sharpening=0.25,
        )
        logger.info("AprilTag detector ready")
    except Exception:
        april_detector = None
        logger.exception("AprilTag init failed")


# ===========================
# UTILS
# ===========================
def decode_image_bytes(bts: bytes):
    arr = np.frombuffer(bts, np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def encode_jpeg(img, q=90):
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    if not ok:
        raise RuntimeError("JPEG encode failed")
    return buf.tobytes()


def detect_apriltag_scale(img):
    """
    Returns (mm_per_pixel, tags_list)
    tags_list: {id, center, corners, px_width, mm_per_pixel}
    """
    if april_detector is None:
        return None, []

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    tags = april_detector.detect(gray)

    if len(tags) == 0:
        return None, []

    tag_infos = []
    for t in tags:
        corners = np.array(t.corners).astype(float)
        px_width = float(np.linalg.norm(corners[0] - corners[1]))
        tag_mm = APRILTAG_SIZE_CM * 10.0
        mm_per_pixel = tag_mm / px_width if px_width > 0 else None

        tag_infos.append({
            "id": int(t.tag_id),
            "center": (float(t.center[0]), float(t.center[1])),
            "corners": corners,
            "px_width": px_width,
            "mm_per_pixel": mm_per_pixel
        })

    mmpp = next((ti["mm_per_pixel"] for ti in tag_infos if ti["mm_per_pixel"]), None)
    return mmpp, tag_infos


def longest_pairwise_distance(skel: np.ndarray):
    pts = np.column_stack(np.where(skel > 0))
    if pts.shape[0] < 2:
        return 0.0

    if pts.shape[0] > 3000:
        idx = np.linspace(0, pts.shape[0]-1, 3000).astype(int)
        pts = pts[idx]

    dmax = 0.0
    for i in range(len(pts)):
        diff = pts - pts[i]
        d = np.sqrt((diff ** 2).sum(axis=1))
        dmax = max(dmax, d.max())

    return float(dmax)


def build_combined_tag_mask(h, w, tags, margin_px=0):
    mask = np.zeros((h, w), dtype=np.uint8)
    if not tags:
        return mask

    for t in tags:
        c = t["corners"].astype(int)
        cv2.fillPoly(mask, [c.reshape(-1, 2)], 1)

    if margin_px > 0:
        k = max(3, (margin_px // 2) * 2 + 1)
        kernel = np.ones((k, k), np.uint8)
        mask = cv2.dilate(mask, kernel, iterations=1)

    return mask

def draw_autosize_text(img, text, y_ratio=0.08, color=(0,0,255)):
    h, w = img.shape[:2]

    # +20% dari versi sebelumnya
    base = w / 900
    font_scale = max(0.42, min(1.9, base * 0.78))

    font_thickness = max(1, int(font_scale * 2.2))

    x = int(w * 0.03)
    y = int(h * y_ratio)

    cv2.putText(
        img, text, (x, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        color,
        font_thickness,
        cv2.LINE_AA
    )




# ===========================
# MAIN PROCESSOR
# ===========================
def process_crack_with_apriltag_and_yolo(image_bts: bytes):
    img = decode_image_bytes(image_bts)
    if img is None:
        return False, {"error": "Invalid image"}, "application/json"

    h, w = img.shape[:2]

    # YOLO RUN ONCE
    if model is None:
        return False, {"error": "YOLO not loaded"}, "application/json"

    # note: masih menggunakan SETCONF dari server; kalau mau per-request, ubah panggilan model
    results = model(img, conf=SETCONF)

    masks_available = (
        results and hasattr(results[0], "masks") and results[0].masks is not None
    )

    # AprilTag detection
    mm_per_pixel, tags = detect_apriltag_scale(img)

    # ==================================================
    # CASE A — NO APRILTAG → RAW YOLO (MASK BIRU)
    # ==================================================
    if mm_per_pixel is None:
        raw = results[0].plot()   # YOLO blue mask

        # gambar text ke raw (harus raw, bukan out!)
        draw_autosize_text(raw, "No AprilTag detected, Can't measure crack length")

        return True, (encode_jpeg(raw), {
            "X-Crack-Length-CM": "0",
            "X-Crack-Length-M": "0"
        }), "image/jpeg"

    # ==================================================
    # CASE B — APRILTAG FOUND → NORMAL PIPELINE
    # ==================================================
    out = img.copy()

    # draw detected tags
    for t in tags:
        c = t["corners"].astype(int)
        cv2.polylines(out, [c.reshape(-1, 2)], True, (255, 0, 0), 3)

    if not masks_available:
        cv2.putText(out, "NO CRACK DETECTED", (40, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 255), 3)

        draw_autosize_text(out, f"conf = {SETCONF:.2f}", y_ratio=0.14)

        return True, (encode_jpeg(out), {
            "X-Crack-Length-CM": "0",
            "X-Crack-Length-M": "0"
        }), "image/jpeg"

    # -----------------------------
    # UPDATED: Combine all masks (don't drop small masks)
    # -----------------------------
    tagmask = build_combined_tag_mask(h, w, tags, margin_px=TAG_MARGIN_PX)

    # Start with empty mask (uint8)
    combined_mask = np.zeros((h, w), dtype=np.uint8)

    masks = results[0].masks.data
    for m in masks:
        # get mask, resize to image size
        m_np = m.cpu().numpy().astype(np.uint8)
        mask = cv2.resize(m_np, (w, h), interpolation=cv2.INTER_NEAREST)
        mask = (mask > 0).astype(np.uint8)

        # add to combined mask (logical OR) — preserve all segments
        combined_mask = np.where(mask > 0, 1, combined_mask).astype(np.uint8)

    # Remove april tag region from the combined mask (once)
    if tagmask is not None and tagmask.sum() > 0:
        combined_mask[tagmask == 1] = 0

    # OPTIONAL: morphological closing to connect small fragments (tweak kernel size if needed)
    # This helps if model outputs many tiny disconnected segments that should be one crack.
    try:
        kernel = np.ones((5, 5), np.uint8)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    except Exception:
        # if OpenCV morph fails for any reason, continue with raw combined_mask
        pass

    # If after combining there is nothing, return no crack
    if combined_mask.sum() < 5:
        cv2.putText(out, "NO CRACK DETECTED", (40, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 255), 3)

        draw_autosize_text(out, f"conf = {SETCONF:.2f}", y_ratio=0.14)

        return True, (encode_jpeg(out), {
            "X-Crack-Length-CM": "0",
            "X-Crack-Length-M": "0"
        }), "image/jpeg"

    # -----------------------------
    # UPDATED: skeletonize ONCE on combined_mask
    # -----------------------------
    if SKIMAGE_AVAILABLE:
        skel = skeletonize(combined_mask).astype(np.uint8)
    else:
        # fallback: thin by simple morphological thinning is not available, use mask directly
        skel = combined_mask

    # compute length once (diameter-like estimation)
    total_px = longest_pairwise_distance(skel)

    # visualize skeleton
    thick = cv2.dilate((skel * 255), np.ones((7, 7), np.uint8))
    out[thick > 0] = (0, 255, 0)

    # convert distance
    total_mm = total_px * mm_per_pixel
    total_cm = total_mm / 10
    total_m = total_mm / 1000

    cv2.putText(out, f"{total_cm:.2f} cm | {total_m:.3f} m", (40, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 255), 4)

    # display used conf (only when apriltag present)
    draw_autosize_text(out, f"conf = {SETCONF:.2f}", y_ratio=0.14)

    return True, (encode_jpeg(out), {
        "X-Crack-Length-CM": f"{total_cm:.3f}",
        "X-Crack-Length-M": f"{total_m:.4f}",
    }), "image/jpeg"



# ===========================
# FASTAPI ROUTES
# ===========================
@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    try:
        bts = await file.read()
        ok, payload, media = process_crack_with_apriltag_and_yolo(bts)

        if not ok:
            img = np.zeros((350, 900, 3), dtype=np.uint8)
            cv2.putText(img, payload.get("error", "ERROR"), (30, 180),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 255), 4)
            return Response(encode_jpeg(img), media_type="image/jpeg")

        out_img, headers = payload
        return Response(out_img, media_type=media, headers=headers)

    except Exception:
        img = np.zeros((350, 900, 3), dtype=np.uint8)
        cv2.putText(img, "SERVER ERROR", (30, 180),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 0, 255), 4)
        return Response(encode_jpeg(img), media_type="image/jpeg")


@app.post("/predict/batch")
async def predict_batch(files: List[UploadFile] = File(...)):
    mem = io.BytesIO()
    results = []

    with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            name = f.filename
            bts = await f.read()

            ok, payload, media = process_crack_with_apriltag_and_yolo(bts)

            if not ok:
                img = np.zeros((350, 900, 3), dtype=np.uint8)
                cv2.putText(img, payload.get("error", "error"), (30, 180),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
                zf.writestr(name + "_error.jpg", encode_jpeg(img))
                continue

            out_img, headers = payload
            outname = os.path.splitext(name)[0] + "_result.jpg"
            zf.writestr(outname, out_img)

            results.append({
                "file": name,
                "length_cm": headers["X-Crack-Length-CM"],
                "length_m": headers["X-Crack-Length-M"]
            })

        zf.writestr("results.json", json.dumps(results, indent=2))

    mem.seek(0)
    return StreamingResponse(mem, media_type="application/zip")
