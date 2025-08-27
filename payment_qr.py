"""
Auto-install dependencies if missing.
Will force PySimpleGUI==4.60.3 for compatibility.
"""

import sys
import subprocess

# List of required libraries with versions
REQUIRED = {
    "PySimpleGUI": "4.60.3",     # force this version
    "qrcode": None,              # latest is fine
    "pillow": None,
    "opencv-python": None,
}

def ensure_installed():
    import importlib
    for pkg, version in REQUIRED.items():
        try:
            importlib.import_module(pkg.lower() if pkg != "PySimpleGUI" else pkg)
        except ImportError:
            print(f"[INFO] Installing missing package: {pkg} {version or ''}")
            cmd = [sys.executable, "-m", "pip", "install"]
            if version:
                cmd.append(f"{pkg}=={version}")
            else:
                cmd.append(pkg)
            subprocess.check_call(cmd)

# Ensure all required libs are installed
ensure_installed()

# Now safe to import
import io
import os
import time
import traceback
import cv2
import qrcode
from PIL import Image
import PySimpleGUI as sg

# ---------- Config ----------
ECC_MAP = {
    "L (7%)": qrcode.constants.ERROR_CORRECT_L,
    "M (15%)": qrcode.constants.ERROR_CORRECT_M,
    "Q (25%)": qrcode.constants.ERROR_CORRECT_Q,
    "H (30%)": qrcode.constants.ERROR_CORRECT_H,
}
DEFAULT_ECC = "M (15%)"

# ---------- Helpers ----------
def pil_to_png_bytes(pil_img: Image.Image) -> bytes:
    bio = io.BytesIO()
    pil_img.save(bio, format="PNG")
    return bio.getvalue()

def make_qr_image(text: str, ecc_label: str, box_size: int, border: int) -> Image.Image:
    if text is None:
        text = ""
    if not isinstance(text, str):
        text = str(text)

    ecc_val = ECC_MAP.get(ecc_label, ECC_MAP[DEFAULT_ECC])
    qr = qrcode.QRCode(
        version=None,
        error_correction=ecc_val,
        box_size=max(1, int(box_size)),
        border=max(1, int(border)),
    )
    qr.add_data(text)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")

def decode_qr_from_path(path: str):
    if not path or not os.path.exists(path):
        return None
    img = cv2.imread(path)
    if img is None:
        return None
    detector = cv2.QRCodeDetector()
    data, points, _ = detector.detectAndDecode(img)
    return data if data else None

# ---------- GUI ----------
sg.theme("SystemDefault")

controls_col = [
    [sg.Text("Text to encode:")],
    [sg.Multiline(key="-TEXT-", size=(50, 8))],
    [
        sg.Text("Error correction:"),
        sg.Combo(list(ECC_MAP.keys()), default_value=DEFAULT_ECC, key="-ECC-", readonly=True, size=(12, 1)),
        sg.Text("Box size:"),
        sg.Spin(values=[i for i in range(2, 31)], initial_value=8, key="-BOX-", size=(5, 1)),
        sg.Text("Border:"),
        sg.Spin(values=[i for i in range(1, 11)], initial_value=4, key="-BORDER-", size=(5, 1)),
    ],
    [
        sg.Button("Generate QR", key="-GEN-"),
        sg.Button("Save QR…", key="-SAVE-", disabled=True),
        sg.Button("Clear", key="-CLEAR-"),
    ],
    [sg.HorizontalSeparator()],
    [
        sg.Button("Open QR Image…", key="-OPEN-"),
        sg.Button("Decode from Camera", key="-CAM-"),
        sg.Button("Copy Decoded", key="-COPY-"),
    ],
    [sg.Text("Decoded / Current text:")],
    [sg.Multiline(key="-DECODED-", size=(50, 6))],
]

preview_col = [
    [sg.Text("QR Preview:")],
    [sg.Image(key="-IMG-", size=(320, 320), background_color="white")],
]

layout = [
    [sg.Column(controls_col), sg.VSeparator(), sg.Column(preview_col)]
]

window = sg.Window("Text ↔ QR (PySimpleGUI) — with Camera", layout, finalize=True, resizable=True)

qr_png_bytes = None

# ---------- Event Loop ----------
while True:
    event, values = window.read()
    if event == sg.WINDOW_CLOSED:
        break

    # Generate QR
    if event == "-GEN-":
        try:
            text = values.get("-TEXT-", "").strip()
            if not text:
                sg.popup("Please enter some text to encode.", title="No text")
                continue

            ecc_label = values.get("-ECC-") or DEFAULT_ECC
            box = int(values.get("-BOX-", 8))
            border = int(values.get("-BORDER-", 4))

            img = make_qr_image(text, ecc_label, box, border)
            qr_png_bytes = pil_to_png_bytes(img)
            window["-IMG-"].update(data=qr_png_bytes)
            window["-SAVE-"].update(disabled=False)
            window["-DECODED-"].update(text)
        except Exception:
            sg.popup_error("Failed to generate QR:\n" + traceback.format_exc())

    # Save generated QR
    elif event == "-SAVE-":
        if not qr_png_bytes:
            sg.popup("Generate a QR first.", title="Nothing to save")
            continue
        path = sg.popup_get_file(
            "Save QR code as…",
            save_as=True,
            default_extension=".png",
            file_types=(("PNG Image", "*.png"),),
            no_window=True,
        )
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(qr_png_bytes)
                sg.popup(f"Saved:\n{path}", title="Saved")
            except Exception:
                sg.popup_error("Failed to save:\n" + traceback.format_exc())

    # Open existing QR image
    elif event == "-OPEN-":
        path = sg.popup_get_file(
            "Open a QR image to decode…",
            file_types=(("Images", "*.png;*.jpg;*.jpeg;*.bmp;*.webp"),),
            no_window=True,
        )
        if path:
            decoded = decode_qr_from_path(path)
            if decoded:
                window["-DECODED-"].update(decoded)
                window["-TEXT-"].update(decoded)
            else:
                sg.popup("No QR detected.", title="Decode")
            try:
                with Image.open(path) as im:
                    im = im.convert("RGB")
                    im.thumbnail((512, 512))
                    window["-IMG-"].update(data=pil_to_png_bytes(im))
                    window["-SAVE-"].update(disabled=True)
            except Exception:
                pass

    # Copy decoded text
    elif event == "-COPY-":
        text = values.get("-DECODED-", "")
        if not text.strip():
            sg.popup("Nothing to copy.")
        else:
            sg.clipboard_set(text)
            sg.popup("Copied to clipboard.", auto_close=True, auto_close_duration=1)

    # Clear fields
    elif event == "-CLEAR-":
        window["-TEXT-"].update("")
        window["-DECODED-"].update("")
        window["-IMG-"].update(data=None)
        window["-SAVE-"].update(disabled=True)
        qr_png_bytes = None

    # Camera decode
    elif event == "-CAM-":
        cam_layout = [
            [sg.Text("Camera QR Decoder - Press Close to stop")],
            [sg.Image(filename="", key="-CAM_IMG-")],
            [sg.Text("Decoded:"), sg.Input(key="-CAM_DECODED-", size=(50, 1)), sg.Button("Copy", key="-CAM_COPY-")],
            [sg.Text("Camera index:"), sg.InputText("0", key="-CAM_INDEX-", size=(6,1)),
             sg.Button("Start", key="-CAM_START-"), sg.Button("Close", key="-CAM_CLOSE-")],
        ]
        cam_window = sg.Window("Camera QR Decoder", cam_layout, location=(100, 100), finalize=True)

        cap = None
        camera_running = False

        while True:
            cam_event, cam_vals = cam_window.read(timeout=20)
            if cam_event in (None, "-CAM_CLOSE-"):
                break

            if cam_event == "-CAM_START-":
                try:
                    cam_index = int(cam_vals.get("-CAM_INDEX-", "0"))
                except Exception:
                    cam_index = 0
                cap = cv2.VideoCapture(cam_index)
                if not cap.isOpened():
                    sg.popup("Unable to open camera. Try index 0,1,2…")
                    cap.release()
                    cap = None
                else:
                    camera_running = True

            if cam_event == "-CAM_COPY-":
                txt = cam_vals.get("-CAM_DECODED-", "")
                if txt.strip():
                    sg.clipboard_set(txt)
                    sg.popup("Copied to clipboard.", auto_close=True, auto_close_duration=1)

            if camera_running and cap:
                ret, frame = cap.read()
                if not ret:
                    continue
                detector = cv2.QRCodeDetector()
                data, points, _ = detector.detectAndDecode(frame)
                if data:
                    cam_window["-CAM_DECODED-"].update(data)
                    window["-DECODED-"].update(data)
                    window["-TEXT-"].update(data)
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img_pil = Image.fromarray(frame_rgb)
                img_pil.thumbnail((800, 600))
                cam_window["-CAM_IMG-"].update(data=pil_to_png_bytes(img_pil))

        if cap:
            cap.release()
        cam_window.close()

window.close()
