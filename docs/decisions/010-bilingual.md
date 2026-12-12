# ADR-010: Arabic and English everywhere

## Status
Accepted

## Context
Users may record in Arabic or English, ask in either language, and prefer
either language for the interface. These are three independent choices.

## Decision
| Choice | Who decides | How |
|---|---|---|
| Recording language | Uploader: `auto`, `ar` or `en` | `auto` lets Whisper detect it; the job stores the detected language |
| Answer language | The question | `detect_language()` counts Arabic vs Latin letters; answers and fallback messages follow it |
| Summary language | The recording | Prompts ask for the summary in the recording's language |
| Interface language | The user, with a switch | One dictionary per language in `frontend/src/lib/i18n.tsx`; `<html lang dir>` flips between rtl and ltr |

- Prompts to the language model are written in English (models follow
  English instructions most reliably) and request the output language.
- "Not found" is signalled by a fixed token (`NOT_FOUND`) that the backend
  replaces with a message in the question's language, instead of asking the
  model to reproduce a sentence word for word.
- Search uses Arabic and English stopwords; light stemming strips Arabic
  prefixes and English plural "s".
- Mixed text (an English transcript in the Arabic interface) uses `dir="auto"`
  so each paragraph reads in its own direction.
- The TypeScript build fails if the English dictionary misses a key.

## Consequences
- Adding a third language means one more dictionary, stopword list and
  message set; the structure does not change.
