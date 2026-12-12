# GhousiaWomenPower-GPT

A beginner-friendly Streamlit chat application styled with ChatGPT-like presentation.

## Features

- ChatGPT-style chat layout with right-aligned user bubbles
- New chats and selectable, deletable recent conversations
- Delete confirmation
- Editable system prompt
- Streaming and non-streaming responses
- OpenRouter credentials from Streamlit secrets or `OPENROUTER_API_KEY`
- Model choices: `openai/gpt-4o-mini` and `anthropic/claude-3.5-haiku`
- Local JSON chat history in `chats/`
- Chat history restored across page refreshes

## Local setup

Create and activate an environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy the example secrets file:

```powershell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
```

Set `OPENROUTER_API_KEY` in `.streamlit/secrets.toml`, or set it as an environment variable. The starter repository never includes a real key.

Start the app:

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`.

## Deployment

1. Push this project to GitHub.
2. Create an app in Streamlit Community Cloud.
3. Add `OPENROUTER_API_KEY` under the app's Secrets settings.
4. Set the entry point to `app.py`.

The `chats/` directory is intentionally excluded from Git. Deployments may lose chats when the server restarts or redeploys. All visitors share the same local chat files on the deployed server.


