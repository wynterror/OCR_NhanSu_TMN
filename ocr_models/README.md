# OCR model profiles

These are copies of the already-installed Tesseract models, not a new engine.
No personnel images or OCR outputs belong here. The adjacent LICENSE is from
https://github.com/tesseract-ocr/tessdata/blob/main/LICENSE (Apache-2.0).

- `employee/vie.traineddata`: copied from the verified Windows installation;
  7,763,728 bytes, SHA-256 `164d9bed7e5a6444586d39434cc1adf4df976cfe23cffd6468e444c94703640a`.
- `employee/eng.traineddata`: 4,113,088 bytes, SHA-256
  `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`;
  the Windows and existing Docker copies match exactly.
- `fast/vie.traineddata`: copied from the existing Debian production image;
  531,275 bytes, SHA-256 `79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1`.

Only NEW_EMPLOYEE ROI OCR selects these explicit directories. General OCR and
Transfer Decision OCR keep the installed Debian models and previous settings.
The fast Vietnamese profile is a bounded cross-check when candidates conflict.
The same files are used for ROI comparisons on Windows and Linux.

`app/ocr_runtime_manifest.json` certifies Docker engine/library/model versions.
Build and startup fail on unreviewed drift; a new image alone is not an OCR
accuracy guarantee. Rebenchmark and review before changing the manifest/model
hashes. Windows native uses a different engine and is not Docker-certified.
Private scripts, .cache, Data and storage are excluded from image packaging.
