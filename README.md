# Recipe from Image

Free, CPU-based OCR for finding English-language recipes in mixed photo collections. Uses RapidOCR and ONNX Runtime instead of a large language model. No Cline, LM Studio, API key, paid service or dedicated GPU required.

## Windows setup

Keep the public Git repository in a separate child folder of the main picture directory. Your personal pictures and generated recipes remain outside Git.

Example:

```text
Photos/
  venv/
  recipe-from-image/
  Camera/
  Facebook/
  Google Photos/
  Screenshots/
  Any other picture folders/
  Extracted Recipes/       (created automatically)
```

Open PowerShell in the main Photos folder (the parent of Camera, Facebook, Google Photos, etc.). Use 64-bit Python 3.10–3.13. If the venv already exists, skip the first command.

```powershell
py -m venv venv
git clone https://github.com/YrD715/recipe-from-image.git
.\recipe-from-image\start-ui.cmd
```

If you already cloned the repository, update it instead:

```powershell
git -C recipe-from-image pull
.\recipe-from-image\start-ui.cmd
```

The launcher uses Photos/venv/Scripts/python.exe (or .venv), installs OCR and PyQt6 dependencies if needed, and opens the desktop application. No activation or additional venv is required. You can also double-click start-ui.cmd inside the repository in File Explorer.

1. Confirm the main Photos folder is selected. All nested picture folders are included by default.
2. Click Test 20 images to process up to 20 new pictures.
3. Review the output, then click Scan / Resume to process the rest.
4. Click Stop after current image to safely interrupt a scan; then resume whenever ready.
5. Click Open recipes, Needs review or All results to view the output in File Explorer.

The progress bar counts pictures checked during this run, including cached pictures. Recipe and review counts include cached results; Reused is a subset of the status counts. The test button limits new OCR attempts, not cached pictures checked.

Initial dependency and OCR model setup needs internet. Close LM Studio to free memory. The window remains responsive while OCR runs on a worker thread. Stopping may take until an active OCR operation or model initialization finishes.

Add additional picture folders later and click Scan / Resume again; unchanged files that were successfully processed will not be OCR'd again. Virtual environments, the repository itself, hidden directories and the output directory are excluded.

The original command-line launcher, run.cmd, is still available for automation.

## Results

The program creates an Extracted Recipes folder in the main picture directory:

- Recipes: likely recipes, each saved as a separate UTF-8 text file.
- Needs Review: possible recipes, including low-confidence recipe matches.
- scan.sqlite3: local index with OCR text and scan status for all processed pictures.
- errors.txt: files that failed to open or process.

Names are based on the source photo filename and a unique suffix. Each text file includes the original relative source path, mean OCR confidence, and recognized text. Originals are never moved, modified or deleted. Existing output text files are never overwritten, so personal edits are preserved. Changed images can produce new output files.

Press Ctrl+C to stop; rerun the same command to resume. Failed images are retried. Run only one scanner at a time.

## Additional commands

```powershell
# Only scan the top-level folder
.\recipe-from-image\run.cmd --top-level-only

# Also export other recognized text for manual review
.\recipe-from-image\run.cmd --review-all

# Re-run OCR (does not overwrite previously exported files)
.\recipe-from-image\run.cmd --rescan

# Scan a different root folder
.\recipe-from-image\run.cmd --source "D:\Pictures"

# Run the automated logic tests
.\venv\Scripts\python.exe -m unittest discover -s recipe-from-image -p test_recipes.py -v
```

## Limitations

The first pass uses OCR and recipe-specific text patterns, not a conversational AI. It does not invent missing quantities, reformat or combine multiple images into a single recipe. Unusual recipes, handwriting, rotated pictures, complex layouts and blurry or tiny print can be misread or missed. The review folder and --review-all option help recover borderline cases. Always verify ingredients, quantities and temperatures against the source.

JPEG, PNG, WebP, BMP, TIFF, GIF, HEIC/HEIF and AVIF are recognized by extension; successful decoding depends on the installed image libraries. Animated and multipage files are processed using the first frame/page only.

Do not upload the parent folder, personal images, outputs or scan database to GitHub. The scanner does not send photos or OCR text to a remote service.
