# ClearBridge

Offline English → Vietnamese meeting captions for Windows, with a Vietnamese → English text translator alongside the transcript.

**[Download for Windows](https://github.com/vietduy16072004/ClearBridge/releases/latest)** · **[Hướng dẫn tiếng Việt](HUONG-DAN.md)** · **[Changelog](CHANGELOG.md)**

## Get started

1. Download `ClearBridge-0.1.5-windows-x64.zip` from Releases. The automatically generated source archives and `SHA256SUMS.txt` are optional.
2. Extract the whole archive and launch `ClearBridge.exe`. Keep `_internal` and `models` next to the executable. The models are included.
3. Open Settings with the gear icon, select the output device your meeting app uses, and click **Start translation**. ClearBridge receives all audio played through that Windows device.

Use Windows 10 or 11, x64, with the [Microsoft Visual C++ x64 Redistributable](https://aka.ms/vc14/vc_redist.x64.exe) installed. The executable is unsigned. GitHub Releases includes `SHA256SUMS.txt` so you can verify the download.

```powershell
Get-FileHash .\ClearBridge-0.1.5-windows-x64.zip -Algorithm SHA256
```

## What it does

- Live captions with an English transcript and Vietnamese translation. The newest caption is highlighted and follows live speech. Use the arrows to review earlier captions or return to the latest. Use Fast for interim captions or More accurate to translate at pauses.
- Type Vietnamese and get English alongside the meeting. Select words in the result to see alternative phrasing, clear both text boxes, copy the English result, or hide the text pane to give the transcript more room.
- Pin the main window above regular Windows apps, or use the separate floating captions window. Switch the interface between Vietnamese and English in Settings.
- Preserve configured names, suggest English replies for some questions using recent caption context, and boost quiet voices.
- Save TXT or Markdown in UTF-8, export Word, and convert an existing TXT or Markdown file to DOCX. Periodic draft saves preserve earlier final captions during longer sessions. You can keep the draft or move it to the Recycle Bin when you stop.

Captions are machine generated. Check names, numbers, and important details against the original. The app was tested with synthetic speech and Windows loopback; accuracy and timing depend on the meeting audio and your CPU.

## Privacy and optional OpenAI API

Meeting audio, caption translation, reply suggestions, and ordinary text translation run locally. No API key or account is needed for these features. The app does not save recordings. Caption drafts and settings are stored under `%LOCALAPPDATA%\ClearBridge`; exports can be saved wherever you choose.

To opt in to online text translation, open **Settings → Connect OpenAI API**, enter an [OpenAI Platform API key](https://platform.openai.com/api-keys) from your own project, and select **Test and connect**. By default the masked key lives only in memory. Select **Remember API key on this PC** to save it in the current user's Windows Credential Manager. Uncheck the switch to remove the saved key. When you select **Translate with OpenAI**, the app sends the text in the Vietnamese input box to OpenAI over HTTPS using `gpt-4.1-mini`. The app does not send meeting audio, meeting transcripts, or drafts through this integration. API usage is billed to the project that owns the key, and the feature requires internet access. See [OpenAI API pricing](https://openai.com/api/pricing/) and [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data).

## Build from source

Use 64-bit Python 3.12 on Windows. For development you can copy the included models from the portable release into the repository’s `models` folder. To reproduce the model conversion from source, see [the build guide](BUILD.md).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe app.py
```

See [BUILD.md](BUILD.md) for packaging, [THIRD-PARTY.txt](THIRD-PARTY.txt) for dependency and model notices, and [LICENSE](LICENSE) for the GPL-3.0 terms for ClearBridge source code.
