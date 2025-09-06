# Intelligent Mock Interview Assistant

🚀 **AI-powered recruitment platform** that streamlines the interview process using Amazon Q CLI, MCP, and advanced NLP.

## 🎯 Features

### Core Capabilities
- **📄 Resume Analysis**: Parse PDF/DOCX files to extract skills, experience, and ATS-relevant keywords
- **🤖 AI Question Generation**: Role-specific questions via Amazon Q CLI/MCP or intelligent templates
- **🎤 Voice Recording**: Browser-based audio capture with OpenAI Whisper transcription
- **📊 Automated Scoring**: Comprehensive evaluation with detailed feedback
- **🎯 Domain Matching**: Determine best-fit job categories based on skills
- **💼 Live Job Fetching**: Real-time job postings from Remotive API

### Technical Stack
- **Backend**: FastAPI with async support
- **Frontend**: Vanilla HTML/JS with Tailwind CSS
- **AI Integration**: Amazon Q CLI via MCP protocol
- **Speech-to-Text**: OpenAI Whisper API
- **NLP**: spaCy for text processing
- **Resume Parsing**: pdfminer.six + python-docx

## 🚀 Quick Start

### Option 1: Automated Setup
```bash
python setup.py
```

### Option 2: Manual Setup
```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate
# Activate (Linux/Mac)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Start server
uvicorn app.main:app --reload
```

**Open**: http://127.0.0.1:8000

## ⚙️ Configuration

Create `.env` file (optional):
```env
# Enable OpenAI Whisper transcription
OPENAI_API_KEY=sk-your-key-here

# Enable Amazon Q CLI integration
USE_AMAZON_Q=1
AMAZON_Q_CMD=amazonq
```

## 🧪 Testing

Run system tests:
```bash
python test_system.py
```

## 🐳 Docker Deployment

```bash
# Build image
docker build -t mock-interview-assistant .

# Run container
docker run -p 8000:8000 \
  --env OPENAI_API_KEY=sk-... \
  --env USE_AMAZON_Q=1 \
  mock-interview-assistant
```

## 📋 Usage Workflow

1. **Upload Resume** → System extracts skills, calculates ATS score
2. **Generate Questions** → AI creates role-specific interview questions
3. **Record Answers** → Voice capture with automatic transcription
4. **Get Evaluation** → Detailed scoring with improvement feedback
5. **Find Jobs** → Live job recommendations based on performance

## 🔧 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/upload_resume` | POST | Parse resume and extract data |
| `/api/generate_questions` | POST | Generate interview questions |
| `/api/transcribe_audio` | POST | Convert speech to text |
| `/api/evaluate` | POST | Score and provide feedback |
| `/api/best_fit` | GET | Determine job domain fit |
| `/api/jobs` | GET | Fetch live job postings |

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Frontend      │    │   FastAPI        │    │  Integrations   │
│   (HTML/JS)     │◄──►│   Backend        │◄──►│  Amazon Q CLI   │
│                 │    │                  │    │  OpenAI Whisper │
└─────────────────┘    └──────────────────┘    │  Remotive API   │
                                                └─────────────────┘
```

## 🔒 Security & Privacy

- **No PII Storage**: Resume data processed in memory only
- **Optional Integrations**: All external APIs are optional
- **Local Processing**: Core functionality works offline
- **Demo Purpose**: Not intended for production use with sensitive data

## 🛠️ Development

### Project Structure
```
amazonq/
├── app/
│   └── main.py              # FastAPI application
├── frontend/
│   └── index.html           # Web interface
├── integrations/
│   └── amazon_q_mcp.py      # Amazon Q CLI wrapper
├── requirements.txt         # Python dependencies
├── setup.py                 # Automated setup script
├── test_system.py           # System tests
└── Dockerfile               # Container configuration
```

### Adding New Features
1. **New Evaluation Metrics**: Extend `evaluate()` function
2. **Additional Job Sources**: Add new API integrations
3. **Enhanced NLP**: Improve skill extraction algorithms
4. **UI Improvements**: Modify `frontend/index.html`

## 📊 Evaluation Criteria

- **Coverage**: How well answer addresses question keywords
- **Structure**: Presence of intro, body, conclusion
- **Conciseness**: Optimal word count (90-180 words)
- **Clarity**: Minimal filler words and clear expression
- **Technical Depth**: Domain-specific knowledge demonstration

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Run tests: `python test_system.py`
4. Submit pull request

## 📄 License

MIT License - Educational and demonstration purposes.

---

**⚠️ Disclaimer**: This is a demonstration system. Do not upload sensitive personal information. Ensure compliance with data privacy regulations in production use.
