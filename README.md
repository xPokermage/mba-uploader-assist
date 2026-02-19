# MBA Uploader Assist (Python v1)

Cross-platform (Windows/macOS/Linux) Upload-Assistent für Merch by Amazon.

## Dev Setup

```bash
cd mba-uploader-py
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install
python -m app.main
```

## Notes
- Login/Uploads bleiben **human-in-the-loop** (du loggst dich ein, Tool hilft beim Ausfüllen/Upload).
- Credentials werden via OS Keychain (keyring) gespeichert.
