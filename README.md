# ORBIT — Wikipedia Research Explorer

**Search a topic. Discover articles. Read the knowledge.**

ORBIT is a local Python application that uses the `wikipedia` package to search Wikipedia, display article summaries, and open a focused article reader with section headings, categories, and a link to the original page. The app runs on your computer; Wikipedia searches require an internet connection.

## What ORBIT does

- Searches Wikipedia for a topic and returns up to seven relevant articles.
- Shows a short summary for each result.
- Opens a clean in-app reader for the article content.
- Breaks article content into readable sections.
- Displays page categories and links to the original Wikipedia source.
- Handles ambiguous titles by offering possible article choices.
- Includes a terminal interface as well as a local web dashboard.
- Keeps the previous local document index available as an optional feature.

> **Important:** Wikipedia is collaboratively edited. ORBIT is a discovery and learning tool, not a scholarly database. For assignments or important claims, open the article, review its references, and verify information with authoritative sources.

## Requirements

- Python 3.10 or newer
- Internet connection for Wikipedia search and article retrieval
- The `wikipedia` Python package (installed automatically with the project)

## Windows setup (PowerShell)

1. Extract the ZIP into a folder named `ORBIT`. Open that folder in VS Code. Make sure `pyproject.toml` is directly inside the folder you opened.

2. Open the VS Code terminal and create a virtual environment:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt and run `.venv\Scripts\activate.bat` instead.

3. Install ORBIT and its Wikipedia dependency:

```powershell
python -m pip install --upgrade pip
python -m pip install -e .
```

4. Start the dashboard:

```powershell
python -m orbit serve
```

5. Open **http://127.0.0.1:8765** in your browser. Keep the terminal running while you use ORBIT.


## Deploy on Vercel

ORBIT includes a Vercel-compatible FastAPI entrypoint in the repository-root `app.py`. Import the GitHub repository into Vercel and deploy from the repository root; do not configure a persistent start command. See [VERCEL_DEPLOY.md](VERCEL_DEPLOY.md) for the complete setup and verification steps. The original local server (`python -m orbit serve`) still works independently.

## Search from the terminal

```powershell
python -m orbit search "quantum computing"
python -m orbit search "robotics" --limit 5
python -m orbit article "Artificial intelligence"
```

## Optional: search your own local files

The original local search engine is still included. It is separate from Wikipedia search.

```powershell
python -m orbit index .\examples\notes
python -m orbit local-search "python programming"
python -m orbit stats
```

Local files are stored in the ORBIT SQLite index, not uploaded to Wikipedia. Supported formats remain `.txt`, `.md`, `.py`, and `.json`.

## How the application is structured

```text
ORBIT/
├── orbit/
│   ├── research.py       # Wikipedia search, summaries, article reader data
│   ├── web.py            # Local HTTP server and JSON API
│   ├── cli.py            # Terminal commands
│   ├── static/           # HTML, CSS, JavaScript dashboard
│   ├── core/             # Local-search tokenizer and TF-IDF
│   ├── indexer/          # Local document discovery
│   └── storage/          # SQLite persistence for local documents
├── examples/notes/       # Sample documents for optional local search
├── tests/                # Automated tests
├── pyproject.toml
└── requirements.txt
```

### Wikipedia integration

`orbit/research.py` wraps the `wikipedia` library. It calls `wikipedia.search()` to find titles, `wikipedia.summary()` to retrieve short descriptions, and `wikipedia.page()` to load article content and categories. Requests are rate-limited by the library.

### API endpoints

- `GET /api/health` — service status
- `GET /api/search?q=robotics&limit=7` — Wikipedia article search
- `GET /api/article?title=Robotics` — full article reader data

## Run tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

The automated test suite uses a fake Wikipedia client, so tests do not require a network connection or make requests to Wikipedia.

## Troubleshooting

**`does not appear to be a Python project`** — The terminal is in the wrong folder. Run `dir` and check that `pyproject.toml` is listed. Then run `python -m pip install -e .` from that folder.

**`The Wikipedia package is not installed`** — Activate the virtual environment and run `python -m pip install -e .` again.

**`Wikipedia could not be reached`** — Check your internet connection, VPN/proxy settings, and try again later. The web dashboard itself runs locally, but Wikipedia data is fetched online.

**Port 8765 is already in use** — Start ORBIT with `python -m orbit serve --port 8766` and visit `http://127.0.0.1:8766`.

## Credits and content attribution

ORBIT uses the `wikipedia` Python package, which wraps the MediaWiki API. Article text is retrieved from Wikipedia and remains subject to the licensing and attribution requirements shown on the source article. The app links back to each original page.

## License

ORBIT's original code is provided under the MIT License. See [LICENSE](LICENSE). This does not change the license or attribution requirements for Wikipedia content.
