"""Train on train/val or evaluate a chosen checkpoint on the final test split."""
import argparse
from pathlib import Path
from ultralytics import YOLO
from core import ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT/"dataset/data.yaml")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--weights", default="yolo26n.pt")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    model = YOLO(args.weights)
    if args.test:
        metrics = model.val(data=str(args.data), split="test", plots=True, workers=0)
        print("Test mAP50:", metrics.box.map50)
        print("Per-class summary:", metrics.summary())
    else:
        model.train(data=str(args.data), epochs=args.epochs, imgsz=640, batch=4,
                    seed=42, patience=10, workers=0, project=str(ROOT/"runs"),
                    name="sortwise", plots=True)
        print("Scanner weights:", model.trainer.best)


if __name__ == "__main__":
    main()
