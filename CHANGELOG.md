# Changelog

ClearBridge uses [Semantic Versioning](https://semver.org/). The `0.x` series covers initial public development.

## 0.1.1

- Added an opt-in switch to remember the OpenAI API key in the current Windows user's Credential Manager. Reopening the app loads the saved key locally without calling OpenAI. Unchecking the switch removes the saved key.

## 0.1.0

- First public Windows x64 release with offline English-to-Vietnamese meeting captions and Vietnamese-to-English text translation.
- Added a separate settings window, Vietnamese and English interface, window pinning, and floating captions.
- Included name preservation, contextual reply suggestions, UTF-8 and Word export, and periodic transcript drafts.
- Added optional OpenAI translation for text explicitly submitted by the user with a session-only API key.
