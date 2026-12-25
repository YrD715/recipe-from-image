"""Find likely recipes in local images using CPU OCR, without an LLM."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
from collections import Counter

APP = Path(__file__).resolve().parent
OUTPUT = "Extracted Recipes"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff",
        ".gif", ".heic", ".heif", ".avif"}
SKIP_DIRS = {"venv", ".venv", "env", ".git", "__pycache__", "node_modules",
             OUTPUT.casefold()}
UNITS = re.compile(
    r"\b(?:\d+(?:[.,/]\d+)?(?:\s+\d+/\d+)?|[¼½¾⅓⅔⅛⅜⅝⅞])\s*"
    r"(?:cups?|c\.|tablespoons?|tbsp\.?|teaspoons?|tsp\.?|"
    r"ounces?|oz\.?|pounds?|lbs?\.?|grams?|kg|g|ml|liters?|"
    r"cloves?|cans?|sticks?|pinch(?:es)?|packages?)\b", re.I)
FOOD = re.compile(
    r"\b(?:flour|sugar|butter|eggs?|milk|cream|salt|pepper|"
    r"oil|garlic|onions?|chicken|beef|pork|cheese|rice|"
    r"vanilla|cinnamon|yeast|water|chocolate|tomatoes?|"
    r"potatoes?|broth|baking powder|baking soda|honey|"
    r"vinegar|lemon|beans?|oats?|pasta|sauce|carrots?|"
    r"celery|bacon|bread|yogurt|mushrooms?|spices?|nuts?|"
    r"salmon|fish|shrimp|turkey|apples?|bananas?|berries|"
    r"cocoa|cornstarch|mayonnaise|mustard|cumin|paprika)\b", re.I)
ACTIONS = re.compile(
    r"\b(?:preheat|bake|boil|simmer|whisk|stir|mix|combine|"
    r"chop|slice|dice|knead|fold|pour|cook|fry|roast|grill|"
    r"saute|sauté|drain|grease|season|blend|beat|melt|"
    r"refrigerate|spread|add|serve|heat|cool)\b", re.I)
TIME_TEMP = re.compile(
    r"\b\d+\s*(?:minutes?|mins?|hours?|hrs?|seconds?|degrees?)\b"
    r"|\b\d{2,3}\s*°\s*[fc]?\b|\b\d{3}\s*[fF]\b", re.I)


def classify(text, confidence):
    """Conservative, English-language recipe heuristics, not a guarantee."""
    if not text.strip():
        return "no_text"
    t = unicodedata.normalize("NFKC", text).casefold().replace("⁄", "/")
    units = len(UNITS.findall(t))
    foods = len(set(FOOD.findall(t)))
    actions = len(set(ACTIONS.findall(t)))
    quantity_lines = sum(bool(re.search(r"^\s*[-•]?\s*(?:\d|[¼½¾⅓⅔])", line)
                              and FOOD.search(line)) for line in t.splitlines())
    ingredients = bool(re.search(r"\bingredients?\b|\byou(?:'|’)ll need\b", t))
    directions = bool(re.search(r"\b(?:directions|instructions|method|preparation)\b", t))
    timed = bool(TIME_TEMP.search(t))
    recipe = bool(re.search(r"\brecipes?\b", t))
    strong = (
        (ingredients and (units >= 1 or foods >= 2 or (directions and actions >= 1)))
        or (units >= 2 and (foods >= 2 or actions >= 1))
        or (quantity_lines >= 3)
        or (foods >= 3 and actions >= 2)
        or (foods >= 2 and actions >= 2 and timed)
    )
    if strong and confidence >= 0.72:
        return "recipe"
    if strong or ingredients or recipe or units >= 1 or quantity_lines >= 1 or (
        foods >= 2 or (foods >= 1 and actions >= 1) or (directions and timed)
    ):
        return "review"
    return "other_text"


def images(root, recursive):
    for folder, dirs, files in os.walk(root, followlinks=False):
        here = Path(folder)
        if recursive:
            dirs[:] = sorted(
                d for d in dirs if d.casefold() not in SKIP_DIRS
                and not d.startswith(".")
                and not (here / d).is_symlink()
                and (here / d).resolve() != APP
                and not (here / d / "pyvenv.cfg").is_file()
            )
        else:
            dirs[:] = []
        for name in sorted(files, key=str.casefold):
            path = here / name
            if path.suffix.casefold() in EXTS and not path.is_symlink():
                yield path


def make_ocr():
    from PIL import Image, ImageOps
    from rapidocr import RapidOCR
    from pillow_heif import register_heif_opener
    register_heif_opener()
    engine = RapidOCR(params={
        "Global.log_level": "warning",
        "Global.max_side_len": 2000,
        "EngineConfig.onnxruntime.intra_op_num_threads": 4,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
    })

    def read(path):
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            w, h = image.size
            # Long screenshots: avoid shrinking the entire page to a tiny image.
            # Overlap tiles, then discard lines whose center belongs to the next tile.
            if h > 2000 and h > w * 2.3:
                step = max(900, min(1800, w * 2))
                overlap = 160
                regions = [(max(0, y - overlap), y, min(h, y + step))
                           for y in range(0, h, step)]
            else:
                regions = [(0, 0, h)]
            lines, scores = [], []
            for top, core_top, bottom in regions:
                # The previous tile ends at core_top; include overlapping lines
                # only if their center lies inside this tile's core.
                tile_bottom = min(h, bottom + 160) if len(regions) > 1 else bottom
                tile = image.crop((0, top, w, tile_bottom))
                result = engine(tile)
                if result.txts is None:
                    continue
                for box, line, score in zip(result.boxes, result.txts, result.scores):
                    center = float(sum(point[1] for point in box) / 4) + top
                    if core_top <= center < bottom and line.strip():
                        lines.append(line.strip())
                        scores.append(float(score))
            return "\n".join(lines), (sum(scores) / len(scores) if scores else 0.0)
    return read


def open_index(output):
    db = sqlite3.connect(output / "scan.sqlite3")
    db.execute("""CREATE TABLE IF NOT EXISTS scans (
        source TEXT PRIMARY KEY, size INTEGER, modified INTEGER,
        status TEXT, text TEXT, confidence REAL, error TEXT)""")
    return db


def save_result(db, key, size, modified, status, text="", confidence=0.0, error=""):
    db.execute("""INSERT OR REPLACE INTO scans VALUES (?, ?, ?, ?, ?, ?, ?)""",
               (key, size, modified, status, text, confidence, error))
    db.commit()


def export(output, key, size, modified, status, text, confidence, review_all):
    group = {"recipe": "Recipes", "review": "Needs Review"}.get(status)
    if group is None and review_all and status == "other_text":
        group = "Other Text"
    if group is None:
        return
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(key).stem).strip(" .")[:70]
    digest = hashlib.sha256(f"{key}\0{size}\0{modified}".encode("utf-8")).hexdigest()[:12]
    dest = output / group / f"{stem or 'image'}-{digest}.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite a recipe the user may already have edited.
    try:
        with dest.open("x", encoding="utf-8") as f:
            f.write(f"Source: {key}\nOCR confidence (average): {confidence:.0%}\n"
                    "Check all quantities and temperatures against the original.\n\n"
                    + text + "\n")
    except FileExistsError:
        pass


def main(argv=None, progress=None, should_stop=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=APP.parent,
                        help="Image folder (default: parent of cloned repository)")
    parser.add_argument("--recursive", dest="recursive", action="store_true", default=True,
                        help="Include subfolders (default)")
    parser.add_argument("--top-level-only", dest="recursive", action="store_false",
                        help="Only scan images directly in the source folder")
    parser.add_argument("--limit", type=int, help="Maximum new images to OCR this run")
    parser.add_argument("--rescan", action="store_true", help="Ignore cached OCR results")
    parser.add_argument("--review-all", action="store_true",
                        help="Also export all other recognized text, including cached results")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    root = args.source.expanduser().resolve()
    if not root.is_dir():
        parser.error(f"Image folder does not exist: {root}")
    output = root / OUTPUT
    output.mkdir(exist_ok=True)
    if progress:
        progress({"phase": "discovering"})
    paths = []
    for path in images(root, args.recursive):
        if should_stop and should_stop():
            return 130
        paths.append(path)
    print(f"Source: {root}\nOutput: {output}\nFound {len(paths)} images.", flush=True)
    if progress:
        progress({"phase": "ready", "total": len(paths), "done": 0, "counts": {}})
    if not paths:
        return 0
    db = open_index(output)
    read = None
    counts = Counter()
    new = 0
    interrupted = False
    done = 0

    def report(phase, key=""):
        if progress:
            progress({"phase": phase, "total": len(paths), "done": done,
                      "current": key, "counts": dict(counts), "new": new})

    try:
        for i, path in enumerate(paths, 1):
            if should_stop and should_stop():
                interrupted = True
                break
            key = path.relative_to(root).as_posix()
            try:
                stat = path.stat()
            except OSError as exc:
                print(f"[{i}/{len(paths)}] ERROR {key}: {exc}", flush=True)
                counts["error"] += 1
                done += 1
                report("processed", key)
                continue
            size, modified = stat.st_size, stat.st_mtime_ns
            cached = db.execute(
                "SELECT status,text,confidence FROM scans WHERE source=? AND size=? AND modified=?",
                (key, size, modified)).fetchone()
            if cached and cached[0] != "error" and not args.rescan:
                status, text, confidence = cached
                export(output, key, size, modified, status, text, confidence, args.review_all)
                counts[status] += 1
                counts["cached"] += 1
                done += 1
                report("processed", key)
                continue
            if args.limit is not None and new >= args.limit:
                break
            if read is None:
                report("loading", key)
                print("Loading CPU OCR engine (first use may need internet for model setup)...", flush=True)
                read = make_ocr()
            if should_stop and should_stop():
                interrupted = True
                break
            report("reading", key)
            print(f"[{i}/{len(paths)}] {key}", flush=True)
            new += 1
            try:
                text, confidence = read(path)
                status = classify(text, confidence)
                export(output, key, size, modified, status, text, confidence, args.review_all)
                save_result(db, key, size, modified, status, text, confidence)
                counts[status] += 1
                print(f"    {status} ({confidence:.0%})", flush=True)
            except Exception as exc:
                save_result(db, key, size, modified, "error", error=str(exc))
                counts["error"] += 1
                print(f"    ERROR: {exc}", flush=True)
            done += 1
            report("processed", key)
    except KeyboardInterrupt:
        interrupted = True
        print("\nStopped. Completed images are saved; rerun to resume.", flush=True)
    finally:
        # Human-readable error report for every failed file in the current index.
        errors = db.execute("SELECT source,error FROM scans WHERE status='error' ORDER BY source").fetchall()
        (output / "errors.txt").write_text(
            "\n".join(f"{source}: {error}" for source, error in errors), encoding="utf-8")
        db.close()
    print(f"\nNew OCR attempts: {new}; reused cached: {counts['cached']}")
    print(f"Recipes: {counts['recipe']}; needs review: {counts['review']}; "
          f"other text: {counts['other_text']}; no text: {counts['no_text']}; errors: {counts['error']}")
    print(f"Results: {output}")
    report("stopped" if interrupted else "finished")
    return 130 if interrupted else (1 if counts["error"] else 0)


if __name__ == "__main__":
    sys.exit(main())
