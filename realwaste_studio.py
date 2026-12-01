"""RealWaste camera mode using the existing SortWise Studio interface."""
import argparse
import tkinter as tk
from PIL import Image
from sortwise_studio import Studio, button, MINT
from realwaste import RULES, CLASSES


class MaterialsStudio(Studio):
    def __init__(self, root, camera=0, confidence=.75):
        super().__init__(root,camera,confidence)
        original_station = self.rules["station"]
        self.rules = RULES
        self.root.title("SortWise Studio · RealWaste")
        # Replace the station caption that the shared interface created on startup.
        for frame in root.winfo_children():
            for widget in frame.winfo_children():
                if isinstance(widget, tk.Label) and widget.cget("text")==original_station:
                    widget.configure(text=self.rules["station"])
        self.scan_button = button(self.next_button.master,"Classify center",self.arm,MINT)
        self.scan_button.pack(side="left",padx=6)
        self.scan_button.configure(state="disabled")
        self.armed = False
        self.show("REALWASTE","Set up your scanner","Open your trained nine-material best.pt file.")

    def start(self,path):
        self.stop()
        self.show("OPENING","Starting camera…","Loading the material classifier.")
        self.root.update_idletasks()
        try:
            import cv2
            from ultralytics import YOLO
            self.cv = cv2
            self.model = YOLO(str(path))
            if self.model.task!="classify" or set(self.model.names.values())!=set(CLASSES):
                raise ValueError("Select best.pt from realwaste_runs, trained on nine materials.")
            self.camera=cv2.VideoCapture(self.index)
            if not self.camera.isOpened():
                raise RuntimeError("Camera unavailable. Try --camera 1.")
            self.reset()
        except Exception as error:
            self.fail(error)

    def reset(self):
        super().reset()
        self.armed=False
        if self.camera is not None:
            self.scan_button.configure(state="normal")
            self.show("READY","Center one item","Fill the square with one material, then click Classify center.")

    def arm(self):
        self.gate.reset()
        self.armed=True
        self.scan_button.configure(state="disabled")
        self.next_button.configure(state="normal")

    def stop(self):
        super().stop()
        self.scan_button.configure(state="disabled")

    def tick(self):
        self.timer=None
        try:
            ok,frame=self.camera.read()
            if not ok:
                raise RuntimeError("Camera feed stopped. Reopen the camera.")
            h,w=frame.shape[:2]
            side=max(1,int(min(h,w)*.74))
            x,y=(w-side)//2,(h-side)//2
            confirmed=None
            if self.armed:
                result=self.model.predict(frame[y:y+side,x:x+side],imgsz=224,verbose=False)[0]
                probs=result.probs
                key=result.names[probs.top1]
                score=float(probs.top1conf)
                hits=[(key,.5,.5)] if score>=self.threshold else []
                confirmed=self.gate.observe(hits)
                count=self.gate.window.count(key) if hits else 0
                self.meter(min(1,count/5))
                self.score.configure(text=f"Model score {score:.0%}  ·  agreeing frames {count}/5")
                self.show("SCANNING","Hold steady" if hits else "Try a clearer view",
                          "Fill the guide with one item and reduce screen glare.")
            self.cv.rectangle(frame,(x,y),(x+side,y+side),(155,242,186),2)
            self.last_image=Image.fromarray(self.cv.cvtColor(frame,self.cv.COLOR_BGR2RGB))
            self.resize()
            if confirmed:
                self.confirm(confirmed)
            else:
                self.timer=self.root.after(35,self.tick)
        except Exception as error:
            self.fail(error)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--camera",type=int,default=0)
    parser.add_argument("--confidence",type=float,default=.75)
    args=parser.parse_args()
    if not 0<args.confidence<1:
        parser.error("Confidence must be between 0 and 1.")
    root=tk.Tk()
    MaterialsStudio(root,args.camera,args.confidence)
    root.mainloop()
