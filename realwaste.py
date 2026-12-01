"""Prepare RealWaste, train the classifier, or score the held-out test set."""
import argparse
import hashlib
import json
import random
import re
import shutil
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "realwaste_data"
RULES = json.loads((ROOT / "realwaste_rules.json").read_text(encoding="utf-8"))
CLASSES = tuple(RULES["items"])


def prepare(source):
    source = source.resolve()
    if not source.is_dir():
        raise ValueError(f"Extract the downloaded archive into {source} first.")
    if DATA.exists():
        raise ValueError(f"{DATA} already exists. Move it aside before preparing another version.")
    groups = defaultdict(list)
    hashes = {}
    duplicates = 0
    splits = {"train":"train", "training":"train", "test":"test", "testing":"test",
              "val":"val", "valid":"val", "validation":"val"}
    for photo in sorted(source.rglob("*")):
        if photo.suffix.lower() not in {".jpg",".jpeg",".png"} or photo.name.startswith(".") or "__MACOSX" in photo.parts:
            continue
        parts = photo.relative_to(source).parts[:-1]
        names = [re.sub(r"[^a-z]+","_",p.lower()).strip("_") for p in parts]
        classes = [name for name in names if name in CLASSES]
        if not classes:
            continue
        key = classes[-1]
        split = next((splits[name] for name in names if name in splits), None)
        digest = hashlib.sha256(photo.read_bytes()).digest()
        if digest in hashes:
            if hashes[digest] != (key, split):
                raise ValueError(f"Duplicate photo with conflicting class or split: {photo}")
            duplicates += 1
            continue
        hashes[digest] = (key,split)
        with Image.open(photo) as im:
            im.verify()
        groups[key].append((photo,split))
    missing = set(CLASSES)-groups.keys()
    if missing:
        raise ValueError(f"Missing class folders: {', '.join(sorted(missing))}. Check your extracted folder.")
    supplied = {split for group in groups.values() for _,split in group}
    if None in supplied and len(supplied)>1:
        raise ValueError("Mixed split and unsplit folders. Select only the original dataset tree.")
    rng = random.Random(447)
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)/"data"
        for key in CLASSES:
            bins = defaultdict(list)
            for path,split in groups[key]:
                bins[split].append(path)
            if supplied == {None}:
                photos = bins.pop(None)
                rng.shuffle(photos)
                holdout = max(1, round(len(photos)*.15))
                bins = {"train":photos[2*holdout:], "val":photos[:holdout], "test":photos[holdout:2*holdout]}
            else:
                for absent in ("val","test"):
                    if absent not in supplied:
                        rng.shuffle(bins["train"])
                        n = max(1,round(.15*len(bins["train"])))
                        bins[absent],bins["train"] = bins["train"][:n],bins["train"][n:]
            for split in ("train","val","test"):
                if not bins.get(split):
                    raise ValueError(f"Need images of {key} in {split}.")
                folder = stage/split/key
                folder.mkdir(parents=True)
                for i,path in enumerate(bins[split]):
                    shutil.copyfile(path,folder/f"{i:05}{path.suffix.lower()}")
            print(key, {s:len(bins[s]) for s in ("train","val","test")})
        stage.rename(DATA)
    print("Prepared:",DATA,"| exact duplicates skipped:",duplicates)


def main():
    parser = argparse.ArgumentParser()
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("prepare").add_argument("source",type=Path)
    train = cmds.add_parser("train")
    train.add_argument("--epochs",type=int,default=20)
    test = cmds.add_parser("test")
    test.add_argument("weights",type=Path)
    args = parser.parse_args()
    if args.action=="prepare":
        prepare(args.source)
        return
    from ultralytics import YOLO
    if args.action=="train":
        model = YOLO("yolo26n-cls.pt")
        model.train(data=str(DATA),epochs=args.epochs,imgsz=224,batch=8,workers=0,
                    seed=447,project=str(ROOT/"realwaste_runs"),name="materials",plots=True)
        print("Use this classifier:",model.trainer.best)
    else:
        model = YOLO(str(args.weights))
        if model.task!="classify" or set(model.names.values())!=set(CLASSES):
            raise ValueError("Choose the trained nine-class RealWaste classifier.")
        results = model.val(data=str(DATA),split="test",imgsz=224,workers=0,plots=True)
        print("Held-out top-1 accuracy:",results.top1)

if __name__ == "__main__":
    main()
