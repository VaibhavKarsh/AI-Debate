# 🏆 AI Tournament Debate Arena

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)

An AI-powered debate tournament system where multiple language models compete in structured 2-round tournaments with professional judges scoring arguments in real-time.

**[Quick Start](#quick-start)** • **[Features](#features)** • **[API](#api-reference)**

---

## Features

- ✅ **5 AI Debaters** - Logical, Emotional, Skeptical, Idealistic, Pragmatic personalities
- ✅ **3 Professional Judges** - Specialized in Logic, Persuasiveness, Evidence
- ✅ **2-Round Tournament** - Elimination after Round 1, Finals in Round 2
- ✅ **Real-time Visualization** - Animated status, live score charts, winner celebration
- ✅ **Dynamic Topic Generation** - Round 2 topics based on Round 1 discussion
- ✅ **Multi-Model Support** - Works with any Ollama model (qwen3, gemma3, llama3, etc.)

---

## Quick Start

### Prerequisites
- **Python 3.8+** and **Ollama** - [Download Ollama](https://ollama.ai)

### Installation (5 minutes)

**1. Install dependencies**
```bash
pip install -r backend/requirements.txt
```

**2. Setup ollama and download a model.**


**3. Run the application (2 terminals)**

Terminal 1 - Backend:
```bash
cd backend && python main.py
# API: http://localhost:8000
```

Terminal 2 - Frontend:
```bash
cd frontend && streamlit run app.py
# UI: http://localhost:8501
```

---

## How to start a Tournament

1. Open Streamlit app at `http://localhost:8501`
2. Enter debate topic (or use default)
3. Select difficulty: Easy/Normal/Hard
4. Click "🚀 Start Tournament"
5. Watch real-time progress (~3.5 minutes)


## Technology Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Streamlit |
| Backend | FastAPI |
| AI/LLM | Ollama |
| Database | SQLite |
| Async | AsyncIO |

---

## Project Structure

```
📁 backend/
   ├── main.py                 # FastAPI app
   ├── requirements.txt        # Dependencies
   ├── agents/                 # AI agent definitions
   ├── api/                    # REST endpoints
   ├── services/               # Business logic
   └── database/               # Models & ORM

📁 frontend/
   └── app.py                  # Streamlit UI

📁 tests/                      # Test suite
📁 docs/                       # Documentation
```

---

## API Reference

**Start Tournament**
```bash
POST /api/tournament/start
{
  "topic": "Should AI be regulated?",
  "difficulty": "normal",
  "agent_model": "gemma3:4b"
}
```

**Get Status**
```bash
GET /api/tournament/{debate_id}/status
```

Full API docs: `http://localhost:8000/docs`

---

## Tournament Rules

### Round 1
- **Format**: 5 agents, 1 turn each
- **Scoring**: 0-25 points per judge
- **Result**: Top 3 advance, lowest 2 eliminated

### Round 2 (Finals)
- **Format**: 3 agents, 1 turn each
- **Topic**: AI-generated based on Round 1
- **Scoring**: 0-25 points per judge
- **Winner**: Highest total score

### Judges
- **Aria (Logic)** 🧠 - Rewards reasoning and logical flow
- **Marcus (Persuasiveness)** 💬 - Rewards compelling arguments
- **Sophia (Evidence)** 📚 - Rewards data-backed claims

---

## Performance

- **Duration**: 3-4 minutes per tournament
- **System Requirements**: 4+ CPU cores, 8GB+ RAM, 10GB disk
- **Animation**: 60 FPS smooth updates
- **Response Time**: <500ms average

---

## Configuration

Set Ollama models in `backend/.env`:
```env
OLLAMA_BASE_URL=http://localhost:11434
JUDGE_MODEL=qwen3:8b
AGENT_DEFAULT_MODEL=gemma3:4b
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Cannot connect to Ollama | Run `ollama serve` |
| Model not found | Run `ollama pull model-name` |
| Port already in use | Change port in config |
| Database locked | Delete `debate.db` and restart |

---

## License

MIT License - See LICENSE file

---

## Status

**Version**: 1  
**Status**: Completed (More features to be added)  
**Last Updated**: November 9, 2025

---

<div align="center">

⭐ Star if you find this useful!

Built as a portfolio project demonstrating full-stack AI application development.

</div>
