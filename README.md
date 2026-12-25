# Recipe from Image

Free, CPU-based OCR for finding English-language recipes in mixed photo collections. Uses RapidOCR and ONNX Runtime instead of a large language model. No Cline, LM Studio, API key, paid service or dedicated GPU required.

## Windows setup

Keep the public Git repository in a separate child folder of the main picture directory. Your personal pictures and generated recipes remain outside Git.

Example:

```text
Pictures/
  venv/
  recipe-from-image/
  Camera/
  Facebook/
  Screenshots/
  Any other picture folders/
  Extracted Recipes/       (created automatically)
```

Open PowerShell in the main picture folder (the parent of Camera, Facebook, etc.). Use 64-bit Python 3.10–3.13. If you already created the new venv there, skip the first command.

```powershell
py -m venv venv
git clone https://github.com/YrD715/recipe-from-image.git
.\recipe-from-image\run.cmd --limit 20
```

The launcher uses the existing venv without activating it, installs dependencies if needed, and starts the scanner. Internet access is needed for initial dependency and OCR model setup. Close LM Studio to free memory.

Check the output from the first 20 images, then scan the whole collection:

```powershell
.\recipe-from-image\run.cmd
```

All nested picture folders are scanned automatically. Add more folders later and run the same command; unchanged files that were successfully processed will not be OCR'd again. Virtual environments, the repository itself, hidden directories and the output directory are excluded.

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
