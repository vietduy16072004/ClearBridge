# Build ClearBridge for Windows

Build with Python 3.12 x64 on Windows and install the official Microsoft Visual C++ x64 Redistributable. From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

Make the models available in `models`. The preconverted versions in the portable release match `models/models.json`. For a build from upstream weights, use a separate environment:

```powershell
py -3.12 -m venv .venv-models
.\.venv-models\Scripts\python.exe -m pip install -r requirements-models.txt
.\.venv-models\Scripts\python.exe scripts\prepare_models.py
```

This downloads the pinned public model revisions. Whisper weights are copied; Helsinki-NLP translation weights are converted locally to CTranslate2 INT8. The app loads the resulting model directories and requires no model download at runtime.

```powershell
.\.venv\Scripts\python.exe scripts\build_windows.py
.\.venv\Scripts\python.exe scripts\package_windows.py
```

The release archive and SHA-256 checksum are assembled in `release`. Keep `VERSION` in `version.py` at `0.1.5` for future updates so the app, Windows file metadata, and archive name all use the same version. Record each updated build's source commit and changes in the release notes, and regenerate the SHA-256 checksum whenever the Windows ZIP changes.

The frozen build omits the PyAV/FFmpeg file decoder because live capture supplies local PCM sample arrays. The build script makes that optional-import patch in a temporary copy of Faster Whisper and includes the exact modification here. The installed Python dependency is left intact. The portable package uses Windows system libraries and the official Microsoft redistributable installed on the user's computer.

To run the local self-test, generate a synthetic fixture with the installed US English Windows speech voice, then run `app.py --self-test`. For a test of the frozen executable, extract the portable release and place the generated fixture in `samples/english-test.wav` next to `ClearBridge.exe`. Then run `ClearBridge.exe --self-test`. The test writes results to `Diagnostics` inside the configured app data folder. A live OpenAI API key is not required by the self-test.
