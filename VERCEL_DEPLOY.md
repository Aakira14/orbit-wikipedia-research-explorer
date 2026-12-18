# Deploy ORBIT on Vercel

ORBIT's original `python -m orbit serve` command starts a local `http.server` process. Vercel does not run that command as a persistent server. This repository now includes a separate FastAPI ASGI entrypoint in the root `app.py`, which Vercel can load as a Python Function.

## Deploy from GitHub

1. Commit and push the Vercel adapter files: `app.py`, `.python-version`, the updated `pyproject.toml`, and `requirements.txt`.
2. In Vercel, import the GitHub repository `Aakira14/orbit-wikipedia-research-explorer` (or open the existing Vercel project and redeploy after the push).
3. Set the project Root Directory to the repository root.
4. Use the Python framework/runtime if Vercel asks for a framework preset. Do not enter a custom start command; Vercel imports the `app` object from `app.py`.
5. Deploy. Vercel installs the dependencies from `pyproject.toml` / `requirements.txt` and routes requests through the FastAPI app.

## Verify the deployment

- `/` should display the ORBIT interface.
- `/api/health` should return `{"status":"ready","source":"Wikipedia","language":"English"}`.
- `/api/search?q=robotics` should return Wikipedia search results. This endpoint requires outbound internet access at runtime.

The local development server remains unchanged:

```bash
python -m orbit serve
```

The Vercel adapter is `app.py`; it does not replace the existing local server or CLI.
