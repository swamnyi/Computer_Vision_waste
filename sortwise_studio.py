"""SortWise Studio. Place beside core.py and run with the existing environment."""
import argparse
import sqlite3
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageTk
from core import CLASSES, ROOT, ScanGate, destination, load_rules

PAPER = "#fbf5f4"
INK = "#182b26"
MUTED = "#536660"
PINK = "#ffd3e4"
MINT = "#c9f4d7"
SCREEN = "#102722"
WHITE = "#ffffff"
FONT = "Segoe UI"


def caption(parent, text, bg, color=INK, size=11, bold=False, **opts):
    return tk.Label(parent, text=text, bg=bg, fg=color, anchor="w",
                    justify="left", font=(FONT, size, "bold" if bold else "normal"), **opts)


def button(parent, title, command, bg=WHITE):
    return tk.Button(parent, text=title, command=command, bg=bg, fg=INK,
                     activebackground=MINT, activeforeground=INK, relief="flat",
                     font=(FONT, 10, "bold"), padx=12, pady=7, cursor="hand2")


class Studio:
    def __init__(self, root, camera=0, confidence=.55):
        self.root, self.index, self.threshold = root, camera, confidence
        self.rules = load_rules()
        self.database = sqlite3.connect(ROOT / "scan_history.sqlite3")
        self.database.execute("""CREATE TABLE IF NOT EXISTS scans
            (id INTEGER PRIMARY KEY, time TEXT, station TEXT, item TEXT, bin TEXT)""")
        self.gate = ScanGate()
        self.camera = self.model = self.timer = self.photo = None
        self.locked = False
        self.pending = None
        self.session_count = 0
        root.title("SortWise Studio")
        root.geometry(f"{min(1050,root.winfo_screenwidth()-40)}x{min(690,root.winfo_screenheight()-90)}")
        root.minsize(740, 480)
        root.configure(bg=PAPER)
        root.protocol("WM_DELETE_WINDOW", self.close)

        nav = tk.Frame(root, bg=INK, padx=20, pady=8)
        nav.pack(fill="x")
        caption(nav, "SortWise", INK, MINT, 21, True).pack(side="left")
        button(nav, "Scan history", self.history, PINK).pack(side="right")
        self.counter = caption(nav, "0 scans this session", INK, WHITE)
        self.counter.pack(side="right", padx=16)
        heading = tk.Frame(root, bg=PAPER)
        heading.pack(fill="x", padx=20, pady=(12, 8))
        caption(heading, "Waste scanner", PAPER, size=22, bold=True).pack(anchor="w")
        caption(heading, self.rules["station"], PAPER, MUTED).pack(anchor="w")
        controls = tk.Frame(root, bg=PAPER)
        controls.pack(side="bottom", fill="x", padx=20, pady=12)
        self.open_button = button(controls, "Open model & camera", self.choose, MINT)
        self.open_button.pack(side="left")
        self.next_button = button(controls, "Scan next item", self.reset, PINK)
        self.next_button.pack(side="right")
        self.next_button.configure(state="disabled")

        body = tk.Frame(root, bg=PAPER)
        body.pack(fill="both", expand=True, padx=20)
        body.columnconfigure(0, weight=3, uniform="panel")
        body.columnconfigure(1, weight=2, uniform="panel")
        body.rowconfigure(0, weight=1)
        left = tk.Frame(body, bg=SCREEN)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.feed_status = caption(left, "CAMERA  /  OFFLINE", SCREEN, MINT, 10, True)
        self.feed_status.pack(anchor="w", padx=14, pady=(10, 0))
        self.view = tk.Canvas(left, bg=SCREEN, highlightthickness=0, width=1, height=1)
        self.view.pack(fill="both", expand=True)
        self.view.bind("<Configure>", self.resize)
        self.last_image = None

        card = tk.Frame(body, bg=WHITE, padx=16, pady=14)
        card.grid(row=0, column=1, sticky="nsew")
        self.stage = caption(card, "GET STARTED", PINK, size=9, bold=True, padx=9, pady=3)
        self.stage.pack(anchor="w")
        self.title = caption(card, "Set up your scanner", WHITE, size=19, bold=True)
        self.title.pack(fill="x", pady=(10, 4))
        self.material = caption(card, "", WHITE, MUTED)
        self.material.pack(fill="x")
        self.detail = caption(card, "Choose Open model & camera and select your trained best.pt file.",
                              WHITE, size=13)
        self.detail.pack(fill="x", pady=8)
        self.actions = tk.Frame(card, bg=WHITE)
        self.actions.pack(fill="x")
        self.progress = tk.Canvas(card, height=6, bg="#e7eeea", highlightthickness=0)
        self.progress.pack(fill="x", pady=(10, 0))
        self.progress_value = 0
        self.progress.bind("<Configure>", lambda _: self.meter(self.progress_value))
        self.score = caption(card, "", WHITE, MUTED, 10)
        self.score.pack(fill="x", pady=5)
        card.bind("<Configure>", lambda e: self.wrap(e.width-40))

    def wrap(self, width):
        for widget in (self.title, self.material, self.detail, self.score):
            widget.configure(wraplength=max(100, width))

    def meter(self, value):
        self.progress_value = value
        self.progress.delete("all")
        self.progress.create_rectangle(0, 0, self.progress.winfo_width()*value, 6,
                                       fill="#29815a", outline="")

    def resize(self, event=None):
        w, h = self.view.winfo_width(), self.view.winfo_height()
        if min(w, h) < 4:
            return
        self.view.delete("all")
        if self.last_image is not None:
            image = self.last_image.copy()
            image.thumbnail((w, h))
            self.photo = ImageTk.PhotoImage(image)
            self.view.create_image(w/2, h/2, image=self.photo)
            return
        # Bottle silhouette inside the scanner's framing guides.
        cx, cy = w/2, h*.46
        scale = min(w/360, h/290, 1.25)
        def points(coords):
            return [cx+x*scale if i%2==0 else cy+x*scale for i,x in enumerate(coords)]
        self.view.create_oval(*points((-76,-76,76,76)), fill="#1c4035", outline="")
        self.view.create_polygon(*points((-13,-45,13,-45,13,-29,27,-14,27,42,
                                          21,49,-21,49,-27,42,-27,-14,-13,-29)),
                                 fill=MINT, outline="")
        self.view.create_rectangle(*points((-14,-53,14,-46)), fill=PINK, outline="")
        self.view.create_rectangle(*points((-27,-2,27,23)), fill="#39846a", outline="")
        for sx in (-1,1):
            for sy in (-1,1):
                self.view.create_line(*points((sx*69,sy*88,sx*90,sy*88,sx*90,sy*67)),
                                      fill=PINK, width=3)
        self.view.create_text(cx, cy+113*scale, text="Camera preview", fill=MINT,
                              font=(FONT, 12, "bold"))

    def choose(self):
        path = filedialog.askopenfilename(filetypes=[("Trained model", "*.pt")])
        if path:
            self.start(path)

    def start(self, path):
        self.stop()
        self.show("OPENING", "Starting camera…", "Loading the selected model.")
        self.root.update_idletasks()
        try:
            import cv2
            from ultralytics import YOLO
            self.cv = cv2
            self.model = YOLO(str(path))
            if self.model.task != "detect" or set(self.model.names.values()) != set(CLASSES):
                raise ValueError("Select the six-class best.pt created by SortWise training.")
            self.camera = cv2.VideoCapture(self.index)
            if not self.camera.isOpened():
                raise RuntimeError("Camera unavailable. Close other camera apps or try --camera 1.")
            self.reset()
        except Exception as error:
            self.fail(error)

    def show(self, stage, title, detail, material="", color=PINK):
        self.stage.configure(text=stage, bg=color)
        self.title.configure(text=title)
        self.material.configure(text=material)
        self.detail.configure(text=detail)

    def clear_buttons(self):
        for widget in self.actions.winfo_children():
            widget.destroy()

    def reset(self):
        if self.camera is None:
            return
        self.pending = None
        self.locked = False
        self.gate.reset()
        self.clear_buttons()
        self.next_button.configure(state="disabled")
        self.feed_status.configure(text="CAMERA  /  LIVE")
        self.show("READY", "Show one item", "Hold up an object or a photo on your phone.")
        self.score.configure(text="")
        self.meter(0)
        if self.timer is None:
            self.timer = self.root.after(15, self.tick)

    def tick(self):
        self.timer = None
        try:
            ok, frame = self.camera.read()
            if not ok:
                raise RuntimeError("Camera stopped sending frames. Reopen the camera to try again.")
            result = self.model.predict(frame, conf=self.threshold, verbose=False)[0]
            hits = []
            height, width = frame.shape[:2]
            for box in result.boxes:
                key = result.names[int(box.cls.item())]
                x,y,r,b = map(int, box.xyxy[0].tolist())
                hits.append((key, (x+r)/(2*width), (y+b)/(2*height)))
                self.cv.rectangle(frame,(x,y),(r,b),(155,242,186),3)
                self.cv.putText(frame, self.rules["items"][key]["name"], (x,max(20,y-6)),
                                self.cv.FONT_HERSHEY_SIMPLEX,.58,(155,242,186),2)
            self.last_image = Image.fromarray(self.cv.cvtColor(frame,self.cv.COLOR_BGR2RGB))
            self.resize()
            confirmed = self.gate.observe(hits)
            if len(hits)==1:
                votes = self.gate.window.count(hits[0][0])
                self.meter(min(votes/5, 1))
                self.score.configure(text=f"Confirming detection  ·  {votes}/5 observations")
            else:
                self.meter(0)
                self.score.configure(text="")
            if confirmed:
                self.confirm(confirmed)
            else:
                if len(hits)>1:
                    self.show("MULTIPLE ITEMS", "Center one item", "Move other items outside the camera view.")
                elif hits:
                    self.show("SCANNING", "Hold steady", "Checking the item across camera frames.")
                else:
                    self.show("READY", "Show one item", "Move closer or reduce glare on the phone screen.")
                self.timer = self.root.after(35, self.tick)
        except Exception as error:
            self.fail(error)

    def confirm(self, key):
        self.locked = True
        self.pending = key
        self.next_button.configure(state="normal")
        self.feed_status.configure(text="CAMERA  /  CONFIRMED FRAME")
        self.score.configure(text="Item confirmed")
        item = self.rules["items"][key]
        if "question" in item:
            self.show("CONDITION CHECK", item["name"], item["question"], item["material"])
            for answer in ("yes","no","unsure"):
                button(self.actions, answer.title(), lambda a=answer: self.finish(key,a),
                       MINT if answer=="yes" else PAPER).pack(side="left", padx=(0,4))
        else:
            self.finish(key,None)

    def finish(self,key,answer):
        if self.pending != key:
            return
        item = self.rules["items"][key]
        route = destination(item,answer)
        with self.database:
            self.database.execute("""INSERT INTO scans(time,station,item,bin)
                VALUES(datetime('now','localtime'),?,?,?)""",
                (self.rules["station"],item["name"],route))
        self.pending = None
        self.clear_buttons()
        self.show("SORTING INSTRUCTION", route, "Select Scan next item when you’re ready.",
                  item["name"]+"  ·  "+item["material"], MINT)
        self.session_count += 1
        suffix = "" if self.session_count == 1 else "s"
        self.counter.configure(text=f"{self.session_count} scan{suffix} this session")
        self.root.bell()

    def history(self):
        window = tk.Toplevel(self.root)
        window.title("SortWise | Scan history")
        window.geometry("760x430")
        window.configure(bg=PAPER)
        caption(window,"Scan history",PAPER,size=20,bold=True).pack(anchor="w",padx=16,pady=12)
        choice = tk.StringVar(value="All items")
        selector = ttk.Combobox(window, textvariable=choice, state="readonly",
            values=["All items"]+sorted(v["name"] for v in self.rules["items"].values()))
        selector.pack(anchor="w",padx=16)
        area = tk.Frame(window,bg=PAPER)
        area.pack(fill="both",expand=True,padx=16,pady=12)
        table = ttk.Treeview(area,columns=("time","item","bin"),show="headings")
        for col,heading,width in (("time","Time",145),("item","Item",145),("bin","Instruction",355)):
            table.heading(col,text=heading)
            table.column(col,width=width,minwidth=80)
        scroll = ttk.Scrollbar(area,orient="vertical",command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        table.pack(fill="both",expand=True)
        status = caption(window,"",PAPER,MUTED)
        status.pack(anchor="w",padx=16,pady=(0,8))
        def refresh(event=None):
            table.delete(*table.get_children())
            rows = self.database.execute("""SELECT time,item,bin FROM scans
                    WHERE ?='All items' OR item=? ORDER BY id DESC LIMIT 200""",
                    (choice.get(),choice.get())).fetchall()
            for row in rows:
                table.insert("","end",values=row)
            status.configure(text=f"Showing {len(rows)} most recent matching scans" if rows
                             else "No completed scans for this selection.")
        selector.bind("<<ComboboxSelected>>",refresh)
        refresh()

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        self.pending = None
        self.clear_buttons()
        self.next_button.configure(state="disabled")
        self.feed_status.configure(text="CAMERA  /  OFFLINE")
        self.last_image = None
        self.resize()
        self.meter(0)
        self.score.configure(text="")

    def fail(self,error):
        self.stop()
        self.show("NEEDS ATTENTION","Scanner paused",str(error))

    def close(self):
        self.stop()
        self.database.close()
        self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights")
    parser.add_argument("--camera",type=int,default=0)
    parser.add_argument("--confidence",type=float,default=.55)
    args = parser.parse_args()
    if not 0 < args.confidence < 1:
        parser.error("--confidence must be between zero and one.")
    root = tk.Tk()
    studio = Studio(root,args.camera,args.confidence)
    if args.weights:
        root.after(100,lambda:studio.start(args.weights))
    root.mainloop()
