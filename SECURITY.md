# Credentials and data boundaries

- Real API keys are read on the server from environment variables or an ignored `.env` file. `.env` is plaintext, not encryption.
- Only HTTPS API base URLs should be used with real credentials. The default is OpenAI's HTTPS endpoint.
- Offline demo mode has deterministic example replies and must stay clearly labelled.
- No private source corpus or conversation data is included. `data/`, `.env*`, PDF files and ZIP exports are ignored.
- The application listens on localhost. It does not implement public hosting rate limits, accounts or a spending hard cap.
- Do not add private PDFs or copyrighted books to a public repository. The source resolver accepts only documents registered in the local sample index.
- Do not publish keys in issues or reports. If a key is exposed, revoke it and review repository history; deleting a file is insufficient.
