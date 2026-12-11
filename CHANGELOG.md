# Changelog

ClearBridge uses [Semantic Versioning](https://semver.org/). The `0.x` series covers initial public development.

## 0.1.4

- Highlight and follow the newest caption in the main transcript and the expanded floating captions. Use the navigation arrows to review earlier lines and resume live scrolling.
- Preserve names after speech recognition, retain brief quiet speech, filter repetitive decoder output, and improve English-to-Vietnamese wording for software meetings.
- Show complete English reply suggestions before copying and provide direct choices for status questions.
- Add alternate wording and a clear button to the written translator, and use the same icon in app windows and on the Windows taskbar.

## 0.1.1

- Added an opt-in switch to remember the OpenAI API key in the current Windows user's Credential Manager. Reopening the app loads the saved key locally without calling OpenAI. Unchecking the switch removes the saved key.

## 0.1.0

- First public Windows x64 release with offline English-to-Vietnamese meeting captions and Vietnamese-to-English text translation.
- Added a separate settings window, Vietnamese and English interface, window pinning, and floating captions.
- Included name preservation, contextual reply suggestions, UTF-8 and Word export, and periodic transcript drafts.
- Added optional OpenAI translation for text explicitly submitted by the user with a session-only API key.
