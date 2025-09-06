from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import os, io, re, tempfile, json
from collections import Counter

# Set OpenAI API key
os.environ["OPENAI_API_KEY"] = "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"

# Resume parsing
try:
    from pdfminer.high_level import extract_text as pdf_extract_text
    from docx import Document
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

# HTTP
import httpx

app = FastAPI(title="Mock Interview Assistant")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Enhanced skills database
SKILLS = {
    "python","java","javascript","typescript","react","vue","angular","node","express","django","flask","fastapi",
    "aws","azure","gcp","docker","kubernetes","git","sql","mongodb","postgresql","mysql","redis",
    "html","css","tailwind","bootstrap","webpack","vite","rest","graphql","microservices","api",
    "machine learning","ml","ai","tensorflow","pytorch","pandas","numpy","scikit-learn","spark","hadoop",
    "c++","c#","go","rust","kotlin","swift","php","ruby","scala","r","matlab","jenkins","terraform",
    "ansible","prometheus","grafana","elasticsearch","kafka","rabbitmq","nginx","apache","linux","windows"
}

QUESTIONS = {
    "backend": [
        "Design a REST API for a library management system with proper endpoints and error handling",
        "Explain database indexing strategies and when to use composite indexes",
        "How would you handle authentication and authorization in a multi-tenant application?",
        "Describe your approach to scaling a write-heavy microservice"
    ],
    "frontend": [
        "Explain React's reconciliation process and how virtual DOM works",
        "How do you optimize web application performance and bundle size?",
        "Design an accessible modal component with proper ARIA attributes",
        "Describe state management patterns for complex React applications"
    ],
    "data": [
        "Walk through building a machine learning pipeline for customer churn prediction",
        "Explain bias-variance tradeoff with practical examples",
        "How would you design a real-time analytics system using streaming data?",
        "Describe feature engineering techniques for improving model performance"
    ],
    "general": [
        "Tell me about a challenging project you worked on and your role in it",
        "How do you handle tight deadlines and competing priorities?",
        "Describe a time you had to learn a new technology quickly",
        "How do you approach debugging a complex technical issue?"
    ]
}

FILLER_WORDS = {"um", "uh", "like", "you know", "sort of", "kind of", "basically", "actually"}

class GenerateReq(BaseModel):
    role: Optional[str] = "general"
    skills: List[str] = []

class EvaluateReq(BaseModel):
    question: str
    transcript: str

def extract_text_from_pdf(file_bytes: bytes) -> str:
    if not PDF_SUPPORT:
        return "PDF parsing not available. Install pdfminer.six"
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        text = pdf_extract_text(tmp.name)
    try: os.remove(tmp.name)
    except: pass
    return text or ""

def extract_text_from_docx(file_bytes: bytes) -> str:
    if not PDF_SUPPORT:
        return "DOCX parsing not available. Install python-docx"
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        doc = Document(tmp.name)
        text = "\n".join([p.text for p in doc.paragraphs])
    try: os.remove(tmp.name)
    except: pass
    return text or ""

def extract_skills(text: str) -> List[str]:
    text_lower = text.lower()
    found = []
    
    # Direct skill matching
    for skill in SKILLS:
        if skill in text_lower:
            found.append(skill)
    
    # Pattern-based extraction for additional skills
    patterns = [
        r'\b(\w+)\s+years?\s+(?:of\s+)?experience',
        r'experienced\s+(?:in|with)\s+(\w+)',
        r'proficient\s+(?:in|with)\s+(\w+)',
        r'skilled\s+(?:in|with)\s+(\w+)',
        r'expertise\s+(?:in|with)\s+(\w+)'
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            if match.lower() in SKILLS:
                found.append(match.lower())
    
    return sorted(set(found))

def calculate_ats_score(skills: List[str], text: str) -> int:
    text_lower = text.lower()
    score = 30  # Base score
    
    # Skills bonus (40 points max)
    score += min(40, len(skills) * 4)
    
    # Experience bonus (20 points max)
    years_matches = re.findall(r'(\d+)\s*\+?\s*years?', text_lower)
    if years_matches:
        max_years = max(int(y) for y in years_matches)
        score += min(20, max_years * 2)
    
    # Keywords bonus (15 points max)
    keywords = ['project', 'experience', 'developed', 'built', 'designed', 'implemented', 'managed', 'led']
    keyword_count = sum(1 for kw in keywords if kw in text_lower)
    score += min(15, keyword_count * 2)
    
    # Education bonus (10 points max)
    education_terms = ['degree', 'bachelor', 'master', 'phd', 'university', 'college', 'certification']
    if any(term in text_lower for term in education_terms):
        score += 10
    
    # Length bonus (5 points max)
    word_count = len(text.split())
    if word_count > 200:
        score += 5
    
    return min(100, max(30, score))

def best_fit_domain(skills: List[str]) -> str:
    domains = {
        "Backend Engineering": {"python", "java", "node", "django", "flask", "fastapi", "sql", "api", "microservices", "rest", "express", "spring"},
        "Frontend Engineering": {"javascript", "react", "vue", "angular", "html", "css", "typescript", "webpack", "vite", "tailwind", "bootstrap"},
        "Data Science": {"python", "sql", "machine learning", "ml", "ai", "tensorflow", "pytorch", "pandas", "numpy", "scikit-learn", "spark", "r"},
        "DevOps": {"aws", "azure", "gcp", "docker", "kubernetes", "git", "jenkins", "terraform", "ansible", "linux"},
        "Mobile Development": {"kotlin", "swift", "react native", "flutter", "android", "ios"},
        "Full Stack": {"javascript", "python", "react", "node", "sql", "git", "html", "css"}
    }
    
    skill_set = set(s.lower() for s in skills)
    domain_scores = {}
    
    for domain, keywords in domains.items():
        score = len(skill_set & keywords)
        if score > 0:
            domain_scores[domain] = score
    
    if not domain_scores:
        return "General"
    
    # Return domain with highest score
    best_domain = max(domain_scores, key=domain_scores.get)
    return best_domain

@app.get("/", response_class=HTMLResponse)
def root():
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mock Interview Assistant</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        @keyframes bounce { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
        @keyframes recording { 0% { transform: scale(1); } 50% { transform: scale(1.1); } 100% { transform: scale(1); } }
        .recording { animation: recording 1s infinite; }
        .gradient-bg { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
        .card-hover { transition: all 0.3s ease; }
        .card-hover:hover { transform: translateY(-5px); box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1); }
    </style>
</head>
<body class="bg-gradient-to-br from-blue-50 via-white to-purple-50 min-h-screen">
    <div class="max-w-5xl mx-auto p-6 space-y-8">
        <header class="text-center py-8">
            <div class="gradient-bg text-white rounded-2xl p-8 shadow-2xl">
                <h1 class="text-4xl font-bold mb-2">🎯 Mock Interview Assistant</h1>
                <p class="text-blue-100 text-lg">AI-powered interview practice with real-time feedback</p>
            </div>
        </header>

        <div class="bg-white rounded-2xl shadow-xl p-8 card-hover border border-blue-100">
            <div class="flex items-center mb-6">
                <div class="w-10 h-10 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center text-white font-bold text-lg mr-4">1</div>
                <h2 class="text-2xl font-bold text-gray-800">Upload Resume</h2>
            </div>
            <form id="resumeForm" class="space-y-6">
                <div class="grid md:grid-cols-3 gap-4">
                    <div class="md:col-span-2">
                        <input type="file" id="resumeFile" accept=".pdf,.docx,.txt" class="w-full border-2 border-dashed border-blue-300 rounded-xl p-4 hover:border-blue-500 transition-colors focus:outline-none focus:border-blue-500">
                    </div>
                    <select id="role" class="border-2 border-gray-300 rounded-xl p-4 focus:border-blue-500 focus:outline-none">
                        <option value="general">🎯 General</option>
                        <option value="backend">⚙️ Backend</option>
                        <option value="frontend">🎨 Frontend</option>
                        <option value="data">📊 Data Science</option>
                    </select>
                </div>
                <button type="submit" class="w-full bg-gradient-to-r from-blue-600 to-purple-600 text-white px-8 py-4 rounded-xl hover:from-blue-700 hover:to-purple-700 transform hover:scale-105 transition-all duration-200 font-semibold text-lg shadow-lg">✨ Analyze Resume</button>
            </form>
            <div id="resumeResult" class="mt-6 p-6 bg-gradient-to-r from-green-50 to-blue-50 rounded-xl hidden border border-green-200"></div>
        </div>

        <div class="bg-white rounded-2xl shadow-xl p-8 card-hover border border-green-100">
            <div class="flex items-center mb-6">
                <div class="w-10 h-10 bg-gradient-to-r from-green-500 to-teal-600 rounded-full flex items-center justify-center text-white font-bold text-lg mr-4">2</div>
                <h2 class="text-2xl font-bold text-gray-800">Interview Questions</h2>
            </div>
            <button id="generateBtn" class="bg-gradient-to-r from-green-600 to-teal-600 text-white px-8 py-4 rounded-xl hover:from-green-700 hover:to-teal-700 disabled:opacity-50 disabled:cursor-not-allowed transform hover:scale-105 transition-all duration-200 font-semibold shadow-lg" disabled>🚀 Generate Questions</button>
            <div id="questions" class="mt-6 space-y-3"></div>
        </div>

        <div class="bg-white rounded-2xl shadow-xl p-8 card-hover border border-red-100">
            <div class="flex items-center mb-6">
                <div class="w-10 h-10 bg-gradient-to-r from-red-500 to-pink-600 rounded-full flex items-center justify-center text-white font-bold text-lg mr-4">3</div>
                <h2 class="text-2xl font-bold text-gray-800">Record Answer</h2>
            </div>
            <div class="space-y-6">
                <div class="flex gap-4 justify-center">
                    <button id="startRec" class="bg-gradient-to-r from-red-600 to-pink-600 text-white px-8 py-4 rounded-full hover:from-red-700 hover:to-pink-700 transform hover:scale-110 transition-all duration-200 font-semibold shadow-lg flex items-center gap-2">
                        <span class="text-2xl">🎤</span> Start Recording
                    </button>
                    <button id="stopRec" class="bg-gradient-to-r from-gray-600 to-gray-700 text-white px-8 py-4 rounded-full hover:from-gray-700 hover:to-gray-800 transform hover:scale-110 transition-all duration-200 font-semibold shadow-lg flex items-center gap-2" disabled>
                        <span class="text-2xl">⏹️</span> Stop
                    </button>
                </div>
                <div id="recordingStatus" class="text-center text-gray-500 hidden">
                    <div class="inline-flex items-center gap-2">
                        <div class="w-3 h-3 bg-red-500 rounded-full recording"></div>
                        <span>Recording in progress...</span>
                    </div>
                </div>
                <textarea id="transcript" class="w-full border-2 border-gray-300 rounded-xl p-4 h-40 focus:border-blue-500 focus:outline-none resize-none" placeholder="🎯 Your answer will appear here automatically, or type manually..."></textarea>
                <button id="evaluateBtn" class="w-full bg-gradient-to-r from-purple-600 to-indigo-600 text-white px-8 py-4 rounded-xl hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transform hover:scale-105 transition-all duration-200 font-semibold text-lg shadow-lg" disabled>🔍 Evaluate Answer</button>
            </div>
        </div>

        <div class="bg-white rounded-2xl shadow-xl p-8 card-hover border border-indigo-100">
            <div class="flex items-center mb-6">
                <div class="w-10 h-10 bg-gradient-to-r from-indigo-500 to-purple-600 rounded-full flex items-center justify-center text-white font-bold text-lg mr-4">4</div>
                <h2 class="text-2xl font-bold text-gray-800">Results & Jobs</h2>
            </div>
            <div id="evaluation" class="mb-6"></div>
            <button id="jobsBtn" class="bg-gradient-to-r from-indigo-600 to-purple-600 text-white px-8 py-4 rounded-xl hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transform hover:scale-105 transition-all duration-200 font-semibold shadow-lg" disabled>💼 Find Matching Jobs</button>
            <div id="jobs" class="mt-6"></div>
        </div>
    </div>
    
    <footer class="text-center py-8 text-gray-500">
        <p>🚀 Built with AI • Secure & Private • Demo Purpose Only</p>
    </footer>

    <script>
        let state = {
            analyzed: null,
            currentQuestion: "",
            mediaRecorder: null,
            chunks: []
        };

        const $ = id => document.getElementById(id);

        // Resume upload
        $('resumeForm').onsubmit = async (e) => {
            e.preventDefault();
            const file = $('resumeFile').files[0];
            if (!file) return alert('Please select a file');

            const formData = new FormData();
            formData.append('file', file);
            formData.append('role', $('role').value);

            try {
                const res = await fetch('/api/upload_resume', { method: 'POST', body: formData });
                const data = await res.json();
                
                if (res.ok) {
                    state.analyzed = data;
                    $('resumeResult').innerHTML = `
                        <div class="grid md:grid-cols-2 gap-4">
                            <div><strong>Skills:</strong> ${data.skills.join(', ') || 'None detected'}</div>
                            <div><strong>ATS Score:</strong> <span class="font-bold text-green-600">${data.ats_score}/100</span></div>
                            <div><strong>Experience:</strong> ${data.experience_years} years</div>
                            <div><strong>Best Fit:</strong> ${data.best_fit_domain}</div>
                        </div>`;
                    $('resumeResult').classList.remove('hidden');
                    $('generateBtn').disabled = false;
                    $('jobsBtn').disabled = false;
                } else {
                    alert(data.detail || 'Upload failed');
                }
            } catch (err) {
                alert('Upload error: ' + err.message);
            }
        };

        // Generate questions
        $('generateBtn').onclick = async () => {
            const role = $('role').value;
            const res = await fetch('/api/generate_questions', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ role, skills: state.analyzed?.skills || [] })
            });
            const data = await res.json();
            
            $('questions').innerHTML = data.questions.map((q, i) => 
                `<div class="p-3 border rounded cursor-pointer hover:bg-blue-50" onclick="selectQuestion('${q}')">
                    <strong>Q${i+1}:</strong> ${q}
                </div>`
            ).join('');
        };

        function selectQuestion(question) {
            state.currentQuestion = question;
            $('evaluateBtn').disabled = false;
            document.querySelectorAll('#questions > div').forEach(div => {
                div.classList.remove('bg-blue-100', 'border-blue-300');
            });
            event.target.closest('div').classList.add('bg-blue-100', 'border-blue-300');
        }

        // Recording
        $('startRec').onclick = async () => {
            try {
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                state.mediaRecorder = new MediaRecorder(stream);
                state.chunks = [];
                
                state.mediaRecorder.ondataavailable = e => {
                    if (e.data.size > 0) state.chunks.push(e.data);
                };
                
                state.mediaRecorder.onstop = async () => {
                    const blob = new Blob(state.chunks, { type: 'audio/webm' });
                    
                    $('recordingStatus').innerHTML = `
                        <div class="inline-flex items-center gap-2 text-blue-600">
                            <div class="w-3 h-3 bg-blue-500 rounded-full animate-pulse"></div>
                            <span>Transcribing audio...</span>
                        </div>`;
                    
                    try {
                        const formData = new FormData();
                        formData.append('file', blob, 'recording.webm');
                        
                        const response = await fetch('/api/transcribe_audio', {
                            method: 'POST',
                            body: formData
                        });
                        
                        const data = await response.json();
                        $('transcript').value = data.transcript || 'Please type your answer here.';
                        
                    } catch (error) {
                        $('transcript').value = 'Audio recorded! Please type your answer here.';
                    }
                    
                    $('transcript').focus();
                    $('recordingStatus').classList.add('hidden');
                    $('evaluateBtn').disabled = !state.currentQuestion;
                };
                
                state.mediaRecorder.start();
                $('startRec').disabled = true;
                $('stopRec').disabled = false;
                $('startRec').innerHTML = '<span class="text-2xl">🔴</span> Recording...';
                $('recordingStatus').classList.remove('hidden');
            } catch (err) {
                alert('Microphone access denied. Please type your answer.');
            }
        };

        $('stopRec').onclick = () => {
            if (state.mediaRecorder && state.mediaRecorder.state !== 'inactive') {
                state.mediaRecorder.stop();
            }
            $('startRec').disabled = false;
            $('stopRec').disabled = true;
            $('startRec').innerHTML = '<span class="text-2xl">🎤</span> Start Recording';
        };

        // Evaluation
        $('evaluateBtn').onclick = async () => {
            if (!state.currentQuestion || !$('transcript').value.trim()) {
                return alert('Please select a question and provide an answer');
            }

            const res = await fetch('/api/evaluate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    question: state.currentQuestion,
                    transcript: $('transcript').value
                })
            });
            const data = await res.json();
            
            const scoreColor = data.score >= 80 ? 'text-green-600' : data.score >= 60 ? 'text-yellow-600' : 'text-red-600';
            $('evaluation').innerHTML = `
                <div class="p-4 bg-gray-50 rounded">
                    <div class="text-2xl font-bold ${scoreColor} mb-2">Score: ${data.score}/100</div>
                    <div class="grid md:grid-cols-3 gap-4 text-sm mb-3">
                        <div>Coverage: ${data.coverage_pct}%</div>
                        <div>Words: ${data.word_count}</div>
                        <div>Fillers: ${data.fillers}</div>
                    </div>
                    <div><strong>Feedback:</strong>
                        <ul class="list-disc ml-5 mt-1">
                            ${data.feedback.map(f => `<li>${f}</li>`).join('')}
                        </ul>
                    </div>
                </div>`;
        };

        // Jobs
        $('jobsBtn').onclick = async () => {
            const skills = state.analyzed?.skills?.join(',') || '';
            const domain = state.analyzed?.best_fit_domain || '';
            
            try {
                const res = await fetch(`/api/jobs?skills=${encodeURIComponent(skills)}&domain=${encodeURIComponent(domain)}`);
                const data = await res.json();
                
                $('jobs').innerHTML = data.jobs?.length ? 
                    data.jobs.slice(0, 5).map(job => `
                        <div class="p-3 border rounded mb-2">
                            <div class="font-semibold">${job.title}</div>
                            <div class="text-sm text-gray-600">${job.company_name || 'Company'}</div>
                            <a href="${job.url}" target="_blank" class="text-blue-600 text-sm">View Job →</a>
                        </div>
                    `).join('') : '<p class="text-gray-500">No jobs found</p>';
            } catch (err) {
                $('jobs').innerHTML = '<p class="text-red-500">Error fetching jobs</p>';
            }
        };

        // Auto-update transcript
        $('transcript').oninput = () => {
            $('evaluateBtn').disabled = !state.currentQuestion || !$('transcript').value.trim();
        };
    </script>
</body>
</html>"""

@app.post("/api/upload_resume")
async def upload_resume(file: UploadFile = File(...), role: Optional[str] = Form("general")):
    content = await file.read()
    
    if file.filename.lower().endswith('.pdf'):
        text = extract_text_from_pdf(content)
    elif file.filename.lower().endswith('.docx'):
        text = extract_text_from_docx(content)
    else:
        text = content.decode('utf-8', errors='ignore')
    
    skills = extract_skills(text)
    ats_score = calculate_ats_score(skills, text)
    domain = best_fit_domain(skills)
    experience = len(re.findall(r'\d+\s*years?', text.lower()))
    
    return {
        "skills": skills,
        "ats_score": ats_score,
        "best_fit_domain": domain,
        "experience_years": experience,
        "text_preview": text[:500]
    }

@app.post("/api/generate_questions")
async def generate_questions(req: GenerateReq):
    # Try to generate dynamic questions using OpenAI
    try:
        import openai
        openai.api_key = os.getenv("OPENAI_API_KEY")
        
        skills_text = ", ".join(req.skills[:8]) if req.skills else "general programming"
        role_text = req.role if req.role != "general" else "software engineering"
        
        prompt = f"""Generate 4 technical interview questions for a {role_text} role. 
Candidate skills: {skills_text}

Requirements:
- Questions should be specific to the role and skills
- Mix of technical depth and practical application
- Include scenario-based questions
- Return as a JSON array of strings

Example format: ["Question 1", "Question 2", "Question 3", "Question 4"]"""
        
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.7
        )
        
        content = response.choices[0].message.content.strip()
        # Try to parse JSON response
        if content.startswith('[') and content.endswith(']'):
            questions = json.loads(content)
            if isinstance(questions, list) and len(questions) >= 4:
                return {"questions": questions[:4]}
    
    except Exception as e:
        print(f"OpenAI generation failed: {e}")
    
    # Fallback to template questions
    questions = QUESTIONS.get(req.role, QUESTIONS["general"])
    return {"questions": questions}

@app.post("/api/evaluate")
async def evaluate(req: EvaluateReq):
    transcript = req.transcript.strip()
    question = req.question
    
    # Try AI-powered evaluation first
    try:
        import openai
        openai.api_key = os.getenv("OPENAI_API_KEY")
        
        prompt = f"""Evaluate this interview answer on a scale of 0-100:

Question: {question}
Answer: {transcript}

Evaluate based on:
1. Technical accuracy and depth
2. Clarity and structure
3. Completeness of answer
4. Communication skills

Return JSON format:
{{
  "score": <number 0-100>,
  "feedback": ["feedback point 1", "feedback point 2", "feedback point 3"],
  "strengths": ["strength 1", "strength 2"],
  "improvements": ["improvement 1", "improvement 2"]
}}"""
        
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=400,
            temperature=0.3
        )
        
        content = response.choices[0].message.content.strip()
        if content.startswith('{') and content.endswith('}'):
            ai_result = json.loads(content)
            
            # Add basic metrics
            words = transcript.split()
            word_count = len(words)
            fillers = sum(transcript.lower().count(filler) for filler in FILLER_WORDS)
            
            return {
                "score": ai_result.get("score", 70),
                "word_count": word_count,
                "fillers": fillers,
                "feedback": ai_result.get("feedback", []),
                "strengths": ai_result.get("strengths", []),
                "improvements": ai_result.get("improvements", []),
                "ai_powered": True
            }
    
    except Exception as e:
        print(f"AI evaluation failed: {e}")
    
    # Fallback to rule-based evaluation
    transcript_lower = transcript.lower()
    question_lower = question.lower()
    
    words = transcript.split()
    word_count = len(words)
    
    # Coverage analysis
    question_words = set(re.findall(r'\w+', question_lower))
    transcript_words = set(re.findall(r'\w+', transcript_lower))
    coverage = len(question_words & transcript_words) / max(len(question_words), 1) * 100
    
    # Technical terms
    tech_terms = sum(1 for skill in SKILLS if skill in transcript_lower)
    
    # Structure indicators
    structure_words = ['first', 'then', 'finally', 'because', 'however', 'therefore', 'additionally']
    has_structure = sum(1 for word in structure_words if word in transcript_lower)
    
    # Fillers
    fillers = sum(transcript_lower.count(filler) for filler in FILLER_WORDS)
    
    # Calculate score
    base_score = 40
    coverage_bonus = coverage * 0.4
    length_bonus = min(25, word_count / 8) if word_count >= 30 else word_count / 3
    structure_bonus = min(15, has_structure * 5)
    tech_bonus = min(10, tech_terms * 2)
    filler_penalty = min(20, fillers * 4)
    
    score = int(max(10, min(100, base_score + coverage_bonus + length_bonus + structure_bonus + tech_bonus - filler_penalty)))
    
    # Generate feedback
    feedback = []
    if coverage < 40:
        feedback.append("Address more key concepts from the question")
    if word_count < 30:
        feedback.append("Provide more detailed explanations with examples")
    if fillers > 3:
        feedback.append("Reduce filler words to sound more confident")
    if has_structure == 0:
        feedback.append("Use transition words to improve answer structure")
    if tech_terms == 0:
        feedback.append("Include more technical terminology relevant to the question")
    if not feedback:
        feedback.append("Excellent answer! Clear, comprehensive, and well-structured")
    
    return {
        "score": score,
        "coverage_pct": round(coverage, 1),
        "word_count": word_count,
        "fillers": fillers,
        "tech_terms": tech_terms,
        "feedback": feedback[:3],
        "ai_powered": False
    }

@app.post("/api/transcribe_audio")
async def transcribe_audio(file: UploadFile = File(...)):
    """Transcribe audio using OpenAI Whisper API"""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {"transcript": "Audio recorded! Please type your answer here.", "success": False}
    
    try:
        import requests
        content = await file.read()
        
        # Ensure we have audio content
        if len(content) < 1000:  # Less than 1KB probably not valid audio
            return {"transcript": "Recording too short. Please record a longer answer.", "success": False}
        
        files = {
            "file": ("audio.webm", content, "audio/webm"),
            "model": (None, "whisper-1"),
            "language": (None, "en"),
            "response_format": (None, "json")
        }
        headers = {"Authorization": f"Bearer {api_key}"}
        
        response = requests.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers=headers,
            files=files,
            timeout=60
        )
        
        if response.status_code == 200:
            data = response.json()
            transcript = data.get("text", "").strip()
            if transcript:
                return {"transcript": transcript, "success": True}
        else:
            print(f"Whisper API error: {response.status_code} - {response.text}")
    
    except Exception as e:
        print(f"Transcription error: {e}")
    
    return {"transcript": "Audio recorded! Please type your answer here.", "success": False}

@app.get("/api/jobs")
async def get_jobs(skills: str = "", domain: str = "", ats_score: int = 0):
    skill_list = [s.strip().lower() for s in skills.split(',') if s.strip()]
    
    # Try multiple job APIs
    jobs = []
    
    # Remotive API
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            search_query = ' '.join(skill_list[:3])  # Use top 3 skills
            response = await client.get(
                "https://remotive.com/api/remote-jobs",
                params={"search": search_query, "limit": 20}
            )
            if response.status_code == 200:
                data = response.json()
                remote_jobs = data.get("jobs", [])
                
                # Filter and score jobs based on skills match
                for job in remote_jobs:
                    title_lower = job.get('title', '').lower()
                    description_lower = job.get('description', '').lower()
                    
                    # Calculate match score
                    match_score = 0
                    for skill in skill_list:
                        if skill in title_lower:
                            match_score += 3
                        elif skill in description_lower:
                            match_score += 1
                    
                    if match_score > 0:
                        job['match_score'] = match_score
                        jobs.append(job)
    except Exception as e:
        print(f"Remotive API error: {e}")
    
    # Generate AI-powered job recommendations if no results
    if not jobs:
        try:
            import openai
            openai.api_key = os.getenv("OPENAI_API_KEY")
            
            prompt = f"""Generate 5 realistic job recommendations for someone with:
Skills: {skills}
Domain: {domain}
ATS Score: {ats_score}/100

Return as JSON array with format:
[{{
  "title": "Job Title",
  "company_name": "Company Name",
  "salary": "Salary Range",
  "location": "Location",
  "match_reason": "Why this job matches",
  "url": "https://example.com/job"
}}]"""
            
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=800,
                temperature=0.7
            )
            
            content = response.choices[0].message.content.strip()
            if content.startswith('[') and content.endswith(']'):
                ai_jobs = json.loads(content)
                for job in ai_jobs:
                    job['ai_generated'] = True
                    job['match_score'] = 5  # High match for AI recommendations
                jobs.extend(ai_jobs)
        
        except Exception as e:
            print(f"AI job generation failed: {e}")
    
    # Fallback mock jobs if still no results
    if not jobs:
        primary_skill = skill_list[0] if skill_list else "Software"
        jobs = [
            {
                "title": f"Senior {primary_skill.title()} Developer",
                "company_name": "TechCorp Inc",
                "salary": "$80,000 - $120,000",
                "location": "Remote",
                "match_reason": f"Strong {primary_skill} skills required",
                "url": "https://example.com/job1",
                "match_score": 4
            },
            {
                "title": f"{domain} Engineer",
                "company_name": "Innovation Labs",
                "salary": "$90,000 - $130,000",
                "location": "Hybrid",
                "match_reason": f"Perfect fit for {domain} role",
                "url": "https://example.com/job2",
                "match_score": 5
            },
            {
                "title": f"Frontend Engineer",
                "company_name": "Innovation Labs",
                "salary": "$90,000 - $130,000",
                "location": "Hybrid",
                "match_reason": f"Perfect fit for {domain} role",
                "url": "https://example.com/job2",
                "match_score": 5
            }
        
        ]
    
    # Sort by match score and return top results
    jobs.sort(key=lambda x: x.get('match_score', 0), reverse=True)
    return {"jobs": jobs[:8]}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)