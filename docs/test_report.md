# Test Report — SevaSarthi

**Author: Praveen Kumar Jayswal**

## Honest status

This project was restored after a hard disk failure. The old test report
was part of the restored files, but its results were not re-verified
after the restore, so those old pass claims have been removed from this
file. Nothing in this report should be read as a fresh test result
unless it is listed under "Verified after restore" with a date.

## Verified after restore

- 26 December 2026: repository structure cleaned to India-first layout.
  Indian English is the first language and Hindi is the second.
- 26 December 2026: all Python files compile-checked with `py_compile`.
- Test suite run after restore: see the commit notes for the exact
  command and result. Live voice tests need ElevenLabs and OpenAI keys,
  so they are not part of an offline run.

## How to run the tests

```bash
python -m pytest tests/ -v
```

Some tests call live services and need API keys in `.env`. Offline tests
cover the government API, authentication, Aadhaar validation, date
parsing, logging redaction, and language handling.

## Manual voice testing

`tests/voice_e2e_test_roadmap.md` lists manual voice scenarios using the
seed citizens in `api/seed_data.py`, for example Rajesh Sharma and
Arjun Joshi. Run these only with a real ElevenLabs agent connected to
the local server.

## Known limits

- Seed data is fictional. It is not connected to any real government
  system.
- Voice quality depends on the ElevenLabs voice and network quality.
- Very long calls may hit model context limits.
