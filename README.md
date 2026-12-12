# Furry Friend — AI Pet Care, Symptom Triage & Wellness App

**Furry Friend** is a Light Liquid Glass web application and installable Progressive Web App (PWA) for personalized pet care across **7 species** (**Dogs, Cats, Rabbits, Birds, Reptiles, Fish, and Small Mammals**) and **60 breed/subspecies** with custom vector SVG icons.

## Quick Start

1. Run the app:
   ```bash
   python launch_app.py
   ```
   Or start just the server:
   ```bash
   python server.py
   ```
2. Open `http://127.0.0.1:8080` in your browser (you can also click **Install Furry Friend** in Chrome/Edge's address bar to install it as a standalone desktop/mobile app).

## Connecting an LLM

Furry Friend works out of the box with its **Built-in Vet-Reviewed Clinical Engine**, and can also connect to:
- **Google Gemini** (`gemini-2.5-flash` / `gemini-2.5-pro` — multimodal text + photo checks)
- **OpenAI** (`gpt-4o-mini` / `gpt-4o` — multimodal text + photo checks)
- **Anthropic Claude** (`claude-3-5-sonnet-latest` — multimodal text + photo checks)
- **Local Ollama** (`http://localhost:11434/api/chat`)

Click **LLM: Built-in Vet Engine** in the top bar (or set `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` in your environment).
