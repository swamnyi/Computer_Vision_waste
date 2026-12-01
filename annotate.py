"""Draw one box per supported item. Usage: python annotate.py"""
import cv2
from core import CLASSES, ROOT

folder = ROOT / "raw"
images = sorted(p for p in folder.glob("*/*/*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
print("Class IDs:", dict(enumerate(CLASSES)))
print("Drag around an item, then ENTER. ESC ends the image. Empty annotations are negatives.")
if not images:
    raise SystemExit("Add photos in raw/train/group_name, raw/val/group_name and raw/test/group_name.")
for path in images:
    label = path.with_suffix(".txt")
    if label.exists():
        continue
    frame = cv2.imread(str(path))
    if frame is None:
        raise SystemExit(f"Cannot read {path}")
    scale = min(1, 960 / frame.shape[1], 700 / frame.shape[0])
    preview = cv2.resize(frame, None, fx=scale, fy=scale)
    height, width = preview.shape[:2]
    rows = []
    print(path)
    while True:
        x, y, w, h = cv2.selectROI("Draw box", preview, fromCenter=False)
        if not w or not h:
            break
        key = input(f"Class ID 0–{len(CLASSES)-1}, or ENTER to redraw: ").strip()
        if key not in {str(i) for i in range(len(CLASSES))}:
            continue
        rows.append(f"{key} {(x+w/2)/width:.8f} {(y+h/2)/height:.8f} {w/width:.8f} {h/height:.8f}")
        cv2.rectangle(preview, (x,y), (x+w,y+h), (0,200,0), 2)
    if input(f"Save {len(rows)} box(es)? [y/N] ").lower() == "y":
        label.write_text("\n".join(rows), encoding="utf-8")
cv2.destroyAllWindows()
