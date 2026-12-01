"""Validate grouped annotations and create a new YOLO dataset directory."""
import argparse
import hashlib
import math
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import yaml
from PIL import Image
from core import ROOT, CLASSES


def labels(path):
    ids = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        try:
            k, *coords = line.split()
            index = int(k)
            x, y, w, h = map(float, coords)
            valid = (0 <= index < len(CLASSES) and all(map(math.isfinite, (x,y,w,h)))
                     and w > 0 and h > 0 and x-w/2 >= -1e-6 and x+w/2 <= 1+1e-6
                     and y-h/2 >= -1e-6 and y+h/2 <= 1+1e-6)
            if not valid:
                raise ValueError
        except ValueError:
            raise ValueError(f"Invalid YOLO label at {path}, line {n}") from None
        ids.append(index)
    return ids


def prepare(raw, output):
    if output.exists():
        raise ValueError(f"{output} exists. Choose a fresh output with --output.")
    owners, fingerprints = {}, {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "dataset"
        for split in ("train", "val", "test"):
            counts = Counter()
            photos = sorted(p for p in (raw/split).glob("*/*")
                            if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
            for i, photo in enumerate(photos):
                group = photo.parent.name
                if owners.setdefault(group, split) != split:
                    raise ValueError(f"Group crosses splits: {group}")
                digest = hashlib.sha256(photo.read_bytes()).digest()
                if digest in fingerprints:
                    raise ValueError(f"Duplicate photos: {photo} and {fingerprints[digest]}")
                fingerprints[digest] = photo
                with Image.open(photo) as im:
                    im.verify()
                annotation = photo.with_suffix(".txt")
                if not annotation.is_file():
                    raise ValueError(f"Missing annotation: {photo}")
                counts.update(labels(annotation))
                for kind, source in (("images", photo), ("labels", annotation)):
                    dest = stage/kind/split/f"{i:06d}{source.suffix.lower()}"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, dest)
            missing = [name for i,name in enumerate(CLASSES) if not counts[i]]
            if missing:
                raise ValueError(f"{split} needs examples of: {', '.join(missing)}")
            print(split, len(photos), "photos;", dict(counts), "boxes by class ID")
        config = {"path": str(output.resolve()), "names": list(CLASSES),
                  **{k: f"images/{k}" for k in ("train", "val", "test")}}
        (stage/"data.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT/"dataset")
    args = parser.parse_args()
    prepare(ROOT/"raw", args.output.resolve())
