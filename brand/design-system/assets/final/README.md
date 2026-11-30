# Final art goes here

1. Name each file after its slot ID from `../manifest.json`, for example `A01.webp`, `B02.png`, `C01.webp`.
2. Run `python3 ../sync.py`. Every page and app screen that uses that slot switches from the placeholder to your file.
3. Keep web copies small: under 150 KB per asset, under 400 KB per scene (slot group C). `sync.py` warns when a file is over.

Preferred formats: WebP for painted art, SVG for marks and icons (D group), PNG only when transparency needs it.
Keep the large master files (PSD, Procreate, 4K PNG) outside the repo and link to them in the PR.
