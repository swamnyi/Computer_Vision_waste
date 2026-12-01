"""Local Windows scanner. Run: python app.py"""
import argparse
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk
from ultralytics import YOLO

from core import CLASSES, ROOT, ScanGate, destination, load_rules


class Scanner:
    def __init__(self, root, camera_index, threshold):
        self.root = root
        self.index = camera_index
        self.threshold = threshold
        self.rules = load_rules()
        self.gate = ScanGate()
        self.camera = self.model = self.timer = None
        self.locked = False
        self.database = sqlite3.connect(ROOT / "scan_history.sqlite3")
        self.database.execute("""CREATE TABLE IF NOT EXISTS scans
            (id INTEGER PRIMARY KEY, time TEXT, station TEXT, item TEXT, bin TEXT)""")
        root.title("SortWise | Campus waste scanner")
        root.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(root, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="SortWise", font=("Segoe UI", 25, "bold")).pack(anchor="w")
        ttk.Label(frame, text=self.rules["station"]).pack(anchor="w", pady=(0, 12))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        self.view = tk.Label(body, text="Camera preview", bg="#18362f", fg="white",
                             width=52, height=18)
        self.view.pack(side="left", padx=(0, 16))
        side = ttk.Frame(body)
        side.pack(side="left", fill="both", expand=True)
        self.title = tk.StringVar(value="Choose trained weights to start")
        self.detail = tk.StringVar(value="Select the best.pt file from your training run.")
        ttk.Label(side, textvariable=self.title, font=("Segoe UI", 15, "bold"),
                  wraplength=290).pack(anchor="w")
        ttk.Label(side, textvariable=self.detail, wraplength=290).pack(anchor="w", pady=10)
        self.actions = ttk.Frame(side)
        self.actions.pack(anchor="w")
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=(12, 0))
        ttk.Button(bar, text="Open model and camera", command=self.choose).pack(side="left")
        ttk.Button(bar, text="Scan next item", command=self.reset).pack(side="left")
        ttk.Button(bar, text="Scan history", command=self.history).pack(side="left")

    def choose(self):
        path = filedialog.askopenfilename(filetypes=[("YOLO weights", "*.pt")])
        if path:
            self.start(path)

    def start(self, path):
        self.stop_camera()
        try:
            model = YOLO(str(path))
            if model.task != "detect" or set(model.names.values()) != set(CLASSES):
                raise ValueError("Choose the six-class best.pt trained with this project.")
            camera = cv2.VideoCapture(self.index)
            if not camera.isOpened():
                camera.release()
                raise RuntimeError(f"Camera {self.index} unavailable. Try --camera 1.")
            self.model, self.camera = model, camera
            self.reset()
            self.tick()
        except Exception as err:
            self.title.set("Scanner could not start")
            self.detail.set(str(err))
            messagebox.showerror("Start scanner", str(err))

    def reset(self):
        for child in self.actions.winfo_children():
            child.destroy()
        self.locked = False
        self.gate.reset()
        if self.camera is not None:
            self.title.set("Show one item")
            self.detail.set("Hold your phone steady with the item clearly visible.")

    def tick(self):
        self.timer = None
        try:
            ok, frame = self.camera.read()
            if not ok:
                raise RuntimeError("Camera feed stopped. Reopen the camera to retry.")
            if not self.locked:
                self.inspect(frame)
                image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                image.thumbnail((600, 450))
                self.photo = ImageTk.PhotoImage(image)
                self.view.configure(image=self.photo, width=image.width, height=image.height)
            self.timer = self.root.after(35, self.tick)
        except Exception as err:
            self.stop_camera()
            self.title.set("Scanner paused")
            self.detail.set(str(err))

    def inspect(self, frame):
        result = self.model.predict(frame, conf=self.threshold, verbose=False)[0]
        hits = []
        height, width = frame.shape[:2]
        for box in result.boxes:
            key = result.names[int(box.cls.item())]
            left, top, right, bottom = map(int, box.xyxy[0].tolist())
            hits.append((key, (left + right)/(2*width), (top + bottom)/(2*height)))
            label = f"{self.rules['items'][key]['name']} {box.conf.item():.0%}"
            cv2.rectangle(frame, (left, top), (right, bottom), (75, 230, 150), 2)
            cv2.putText(frame, label, (left, max(top-7, 18)), cv2.FONT_HERSHEY_SIMPLEX,
                        .55, (65, 220, 150), 2)
        confirmed = self.gate.observe(hits)
        if confirmed:
            self.confirm(confirmed)
        elif len(hits) > 1:
            self.title.set("Show one item at a time")
        elif hits:
            self.title.set("Hold steady…")
        else:
            self.title.set("No supported item detected")

    def confirm(self, key):
        self.locked = True
        item = self.rules["items"][key]
        self.title.set(item["name"])
        if "question" in item:
            self.detail.set(f"{item['material']}\n\n{item['question']}")
            for answer in ("yes", "no", "unsure"):
                ttk.Button(self.actions, text=answer.title(),
                           command=lambda a=answer: self.finish(key, a)).pack(side="left")
        else:
            self.finish(key, None)

    def finish(self, key, answer):
        item = self.rules["items"][key]
        route = destination(item, answer)
        for child in self.actions.winfo_children():
            child.destroy()
        self.detail.set(f"{item['material']}\n\n{route}\n\nChoose Scan next item to continue.")
        with self.database:
            self.database.execute(
                "INSERT INTO scans(time, station, item, bin) VALUES(datetime('now','localtime'),?,?,?)",
                (self.rules["station"], item["name"], route))
        self.root.bell()

    def history(self):
        rows = self.database.execute(
            "SELECT time,item,bin FROM scans ORDER BY id DESC LIMIT 15").fetchall()
        messagebox.showinfo("Recent scans", "\n\n".join(" • ".join(r) for r in rows)
                            or "No completed scans yet.")

    def stop_camera(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        self.reset()

    def close(self):
        self.stop_camera()
        self.database.close()
        self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", help="Your trained best.pt")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--confidence", type=float, default=.55)
    args = parser.parse_args()
    if not 0 < args.confidence < 1:
        parser.error("--confidence must be between zero and one.")
    window = tk.Tk()
    app = Scanner(window, args.camera, args.confidence)
    if args.weights:
        window.after(100, lambda: app.start(args.weights))
    window.mainloop()
