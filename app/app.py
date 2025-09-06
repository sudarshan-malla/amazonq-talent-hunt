from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import os, re, tempfile, json, httpx
from docx import Document
import openai

# --- Check for PDF parsing library ---
try:
    from pdfminer.high_level import extract_text as pdf_extract_text
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False
    print("Warning: pdfminer.six not found. PDF parsing will be disabled.")
    print("Run `pip install pdfminer.six` to enable.")

# --- Initialize FastAPI app ---
app = FastAPI(title="Dynamic Mock Interview Assistant")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# --- Models and Data ---
class GenerateQuestionsRequest(BaseModel):
    skills: List[str] = []
    role: Optional[str] = "general"

class EvaluateRequest(BaseModel):
    question: str
    transcript: str

# Pre-defined skill and domain keywords for fallbacks and basic analysis
SKILLS = {
    "python", "java", "javascript", "react", "vue", "angular", "node", "express", "django", "flask", "fastapi",
    "aws", "azure", "gcp", "docker", "kubernetes", "git", "sql", "mongodb", "postgresql", "mysql", "redis",
    "machine learning", "ai", "tensorflow", "pytorch", "pandas", "numpy", "scikit-learn", "spark"
}

# --- Utility Functions for Resume Parsing ---
def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extracts text from PDF bytes using pdfminer.six."""
    if not PDF_SUPPORT:
        return ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name
        text = pdf_extract_text(tmp_path)
    except Exception as e:
        print(f"Error parsing PDF: {e}")
        text = ""
    finally:
        if 'tmp_path' in locals() and os.path.exists(tmp_path):
            os.remove(tmp_path)
    return text or ""

def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extracts text from DOCX bytes using python-docx."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name
        doc = Document(tmp_path)
        text = "\n".join([p.text for p in doc.paragraphs])
    except Exception as e:
        print(f"Error parsing DOCX: {e}")
        text = ""
    finally:
        if 'tmp_path' in locals() and os.path.exists(tmp_path):
            os.remove(tmp_path)
    return text or ""

# --- API Endpoints ---
@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serves the main HTML, CSS, and JavaScript frontend."""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Mock Interview Assistant</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        body { font-family: 'Inter', sans-serif; }
        .recording-pulse { animation: pulse 1.5s cubic-bezier(0.4, 0, 0.6, 1) infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        .gradient-bg { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
    </style>
</head>
<body class="bg-gray-100 p-8">
    <div class="max-w-4xl mx-auto space-y-8">
        <header class="text-center py-8">
            <div class="gradient-bg text-white rounded-2xl p-8 shadow-xl">
                <h1 class="text-4xl font-bold mb-2">🚀 AI Mock Interview Assistant</h1>
                <p class="text-blue-100 text-lg">Your smart partner for job interview preparation</p>
            </div>
        </header>

        <!-- Section 1: Resume Upload & Analysis -->
        <div class="bg-white rounded-2xl shadow-lg p-6 space-y-4">
            <div class="flex items-center space-x-4">
                <div class="bg-blue-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">1</div>
                <h2 class="text-2xl font-semibold text-gray-800">Analyze Your Resume</h2>
            </div>
            <form id="resumeForm" class="space-y-4">
                <input type="file" id="resumeFile" accept=".pdf,.docx" class="w-full text-gray-700 bg-gray-50 border border-gray-300 rounded-lg p-3 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 cursor-pointer">
                <button type="submit" class="w-full bg-blue-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-blue-700 transition-colors duration-200">
                    Parse and Analyze
                </button>
            </form>
            <div id="resumeResult" class="hidden mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg"></div>
        </div>

        <!-- Section 2: Dynamic Questions -->
        <div class="bg-white rounded-2xl shadow-lg p-6 space-y-4" id="questionsSection" style="display: none;">
            <div class="flex items-center space-x-4">
                <div class="bg-green-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">2</div>
                <h2 class="text-2xl font-semibold text-gray-800">Generate Personalized Questions</h2>
            </div>
            <button id="generateQuestionsBtn" class="w-full bg-green-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-green-700 transition-colors duration-200">
                Generate Questions
            </button>
            <div id="questionsList" class="space-y-3 mt-4"></div>
        </div>

        <!-- Section 3: Record and Evaluate -->
        <div class="bg-white rounded-2xl shadow-lg p-6 space-y-4" id="interviewSection" style="display: none;">
            <div class="flex items-center space-x-4">
                <div class="bg-red-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">3</div>
                <h2 class="text-2xl font-semibold text-gray-800">Record Your Answer</h2>
            </div>
            <div id="currentQuestion" class="p-4 bg-gray-50 border border-gray-200 rounded-lg text-lg font-medium text-gray-700">
                Select a question above to begin.
            </div>
            <div class="flex items-center justify-center space-x-4">
                <button id="startRecordingBtn" class="bg-red-600 text-white font-bold py-3 px-6 rounded-full hover:bg-red-700 transition-colors duration-200 flex items-center space-x-2 disabled:opacity-50" disabled>
                    <span class="text-2xl">🎤</span>
                    <span>Start Recording</span>
                </button>
                <button id="stopRecordingBtn" class="bg-gray-600 text-white font-bold py-3 px-6 rounded-full hover:bg-gray-700 transition-colors duration-200 flex items-center space-x-2 disabled:opacity-50" disabled>
                    <span class="text-xl">⏹</span>
                    <span>Stop Recording</span>
                </button>
            </div>
            <div id="recordingStatus" class="text-center text-gray-600 hidden">
                <span class="inline-block w-3 h-3 bg-red-500 rounded-full recording-pulse mr-2"></span>Recording...
            </div>
            <textarea id="transcript" class="w-full h-32 border border-gray-300 rounded-lg p-3 mt-4 focus:border-blue-500 focus:outline-none" placeholder="Your transcribed answer will appear here..."></textarea>
            <button id="evaluateBtn" class="w-full bg-purple-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-purple-700 transition-colors duration-200 disabled:opacity-50" disabled>
                Evaluate Answer
            </button>
            <div id="evaluationResult" class="hidden mt-4 p-4 bg-purple-50 border border-purple-200 rounded-lg"></div>
        </div>

        <!-- Section 4: Job Opportunities -->
        <div class="bg-white rounded-2xl shadow-lg p-6 space-y-4" id="jobsSection" style="display: none;">
            <div class="flex items-center space-x-4">
                <div class="bg-indigo-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">4</div>
                <h2 class="text-2xl font-semibold text-gray-800">Find Live Job Postings</h2>
            </div>
            <button id="findJobsBtn" class="w-full bg-indigo-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-indigo-700 transition-colors duration-200 disabled:opacity-50" disabled>
                Find Jobs
            </button>
            <div id="jobsList" class="mt-4 space-y-4"></div>
        </div>
    </div>
    
    <script>
        const API_BASE_URL = "/api";
        let resumeData = null;
        let recognition = null;
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

        const elements = {
            resumeForm: document.getElementById('resumeForm'),
            resumeFile: document.getElementById('resumeFile'),
            resumeResult: document.getElementById('resumeResult'),
            questionsSection: document.getElementById('questionsSection'),
            questionsList: document.getElementById('questionsList'),
            generateQuestionsBtn: document.getElementById('generateQuestionsBtn'),
            interviewSection: document.getElementById('interviewSection'),
            currentQuestion: document.getElementById('currentQuestion'),
            startRecordingBtn: document.getElementById('startRecordingBtn'),
            stopRecordingBtn: document.getElementById('stopRecordingBtn'),
            recordingStatus: document.getElementById('recordingStatus'),
            transcript: document.getElementById('transcript'),
            evaluateBtn: document.getElementById('evaluateBtn'),
            evaluationResult: document.getElementById('evaluationResult'),
            jobsSection: document.getElementById('jobsSection'),
            findJobsBtn: document.getElementById('findJobsBtn'),
            jobsList: document.getElementById('jobsList')
        };
        
        // Check for Web Speech API support
        if (SpeechRecognition) {
            recognition = new SpeechRecognition();
            recognition.continuous = true;
            recognition.interimResults = true;
            
            recognition.onresult = (event) => {
                let interimTranscript = '';
                for (let i = event.resultIndex; i < event.results.length; ++i) {
                    const transcript = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        elements.transcript.value += transcript + '. ';
                    } else {
                        interimTranscript += transcript;
                    }
                }
                // Optional: show interim results
                // elements.transcript.value = elements.transcript.value + interimTranscript;
            };

            recognition.onend = () => {
                elements.startRecordingBtn.disabled = false;
                elements.stopRecordingBtn.disabled = true;
                elements.recordingStatus.style.display = 'none';
                if (elements.transcript.value.trim()) {
                    elements.evaluateBtn.disabled = false;
                }
            };

            recognition.onerror = (event) => {
                console.error('Speech recognition error:', event.error);
                elements.startRecordingBtn.disabled = false;
                elements.stopRecordingBtn.disabled = true;
                elements.recordingStatus.style.display = 'none';
                alert(`Speech recognition failed: ${event.error}`);
            };
        } else {
            alert("Your browser does not support the Web Speech API. Please type your answers manually.");
            elements.startRecordingBtn.style.display = 'none';
            elements.stopRecordingBtn.style.display = 'none';
        }

        // Handle resume form submission
        elements.resumeForm.onsubmit = async (e) => {
            e.preventDefault();
            const file = elements.resumeFile.files[0];
            if (!file) {
                alert("Please select a file to upload.");
                return;
            }

            const formData = new FormData();
            formData.append("file", file);

            try {
                const res = await fetch(`${API_BASE_URL}/upload_resume`, { method: "POST", body: formData });
                const data = await res.json();
                
                if (res.ok) {
                    resumeData = data;
                    displayResumeAnalysis(data);
                    elements.questionsSection.style.display = 'block';
                    elements.findJobsBtn.disabled = false;
                    elements.jobsSection.style.display = 'block';
                } else {
                    alert(data.detail || "Error analyzing resume.");
                }
            } catch (error) {
                alert("An error occurred during resume analysis: " + error.message);
            }
        };

        function displayResumeAnalysis(data) {
            elements.resumeResult.innerHTML = `
                <h3 class="font-bold text-lg mb-2">Analysis Results</h3>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                    <div><strong>Detected Skills:</strong> ${data.skills.join(', ') || 'N/A'}</div>
                    <div><strong>Best-fit Domain:</strong> ${data.best_fit_domain}</div>
                    <div><strong>Experience (Years):</strong> ${data.experience_years}</div>
                    <div><strong>ATS Score:</strong> <span class="font-semibold text-blue-700">${data.ats_score}</span>/100</div>
                </div>
            `;
            elements.resumeResult.style.display = 'block';
        }
        
        // Handle question generation
        elements.generateQuestionsBtn.onclick = async () => {
            if (!resumeData) return;
            
            elements.questionsList.innerHTML = `<div class="text-center text-gray-500">Generating questions...</div>`;
            
            try {
                const res = await fetch(`${API_BASE_URL}/generate_questions`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        skills: resumeData.skills,
                        role: resumeData.best_fit_domain
                    })
                });
                const data = await res.json();
                
                if (res.ok && data.questions) {
                    elements.questionsList.innerHTML = data.questions.map(q => `
                        <div class="p-3 border border-gray-300 rounded-lg cursor-pointer hover:bg-gray-100 transition-colors" onclick="selectQuestion(this, '${q.replace(/'/g, "\\'")}')">
                            ${q}
                        </div>
                    `).join('');
                } else {
                    elements.questionsList.innerHTML = `<div class="text-red-500">Failed to generate questions.</div>`;
                }
            } catch (error) {
                elements.questionsList.innerHTML = `<div class="text-red-500">Error generating questions.</div>`;
            }
        };

        let selectedQuestion = "";
        window.selectQuestion = (element, question) => {
            document.querySelectorAll('#questionsList > div').forEach(div => div.classList.remove('bg-blue-200'));
            element.classList.add('bg-blue-200');
            elements.currentQuestion.textContent = question;
            selectedQuestion = question;
            elements.interviewSection.style.display = 'block';
            elements.transcript.value = ''; // Clear previous answer
            elements.evaluateBtn.disabled = true; // Disable evaluate until there's an answer
            
            if (SpeechRecognition) {
                elements.startRecordingBtn.disabled = false;
            }
        };

        // Handle recording
        elements.startRecordingBtn.onclick = async () => {
            if (recognition) {
                elements.transcript.value = ''; // Clear previous transcript
                elements.transcript.placeholder = "Listening...";
                recognition.start();
                elements.startRecordingBtn.disabled = true;
                elements.stopRecordingBtn.disabled = false;
                elements.recordingStatus.style.display = 'block';
                elements.evaluateBtn.disabled = true;
            }
        };

        elements.stopRecordingBtn.onclick = () => {
            if (recognition) {
                recognition.stop();
            }
        };

        // Handle evaluation
        elements.evaluateBtn.onclick = async () => {
            const transcript = elements.transcript.value;
            if (!selectedQuestion || !transcript.trim()) {
                alert("Please select a question and provide an answer first.");
                return;
            }

            elements.evaluateBtn.disabled = true;
            elements.evaluationResult.innerHTML = `<div class="text-center text-gray-500">Evaluating your answer...</div>`;
            elements.evaluationResult.style.display = 'block';

            try {
                const res = await fetch(`${API_BASE_URL}/evaluate`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ question: selectedQuestion, transcript: transcript })
                });
                const data = await res.json();

                if (res.ok) {
                    displayEvaluation(data);
                } else {
                    elements.evaluationResult.innerHTML = `<div class="text-red-500">Evaluation failed.</div>`;
                }
            } catch (error) {
                elements.evaluationResult.innerHTML = `<div class="text-red-500">An error occurred during evaluation.</div>`;
            } finally {
                elements.evaluateBtn.disabled = false;
            }
        };

        function displayEvaluation(data) {
            const scoreColor = data.score >= 80 ? 'text-green-600' : data.score >= 60 ? 'text-orange-600' : 'text-red-600';
            elements.evaluationResult.innerHTML = `
                <div class="space-y-4">
                    <div class="text-center">
                        <div class="text-4xl font-bold ${scoreColor}">${data.score}/100</div>
                        <p class="text-sm text-gray-500">AI-Powered Score</p>
                    </div>
                    <div>
                        <h4 class="font-semibold text-gray-700">Feedback:</h4>
                        <ul class="list-disc list-inside text-sm text-gray-600">
                            ${data.feedback.map(f => `<li>${f}</li>`).join('')}
                        </ul>
                    </div>
                    <div>
                        <h4 class="font-semibold text-gray-700">Metrics:</h4>
                        <div class="grid grid-cols-2 gap-2 text-sm text-gray-600">
                            <div><strong>Word Count:</strong> ${data.word_count}</div>
                            <div><strong>Filler Words:</strong> ${data.fillers}</div>
                        </div>
                    </div>
                </div>
            `;
        }

        // Handle job search
        elements.findJobsBtn.onclick = async () => {
            if (!resumeData) return;
            
            elements.jobsList.innerHTML = `<div class="text-center text-gray-500">Searching for jobs...</div>`;
            
            try {
                const res = await fetch(`${API_BASE_URL}/jobs?skills=${encodeURIComponent(resumeData.skills.join(','))}&domain=${encodeURIComponent(resumeData.best_fit_domain)}`);
                const data = await res.json();
                
                if (res.ok && data.jobs) {
                    if (data.jobs.length === 0) {
                        elements.jobsList.innerHTML = `<div class="text-center text-gray-500">No jobs found matching your profile.</div>`;
                    } else {
                        elements.jobsList.innerHTML = data.jobs.map(job => `
                            <div class="bg-gray-50 p-4 rounded-lg border border-gray-200">
                                <h4 class="font-bold text-lg">${job.title}</h4>
                                <p class="text-sm text-gray-600 mb-2">${job.company_name} - ${job.location || 'N/A'}</p>
                                <p class="text-sm text-gray-500 mb-2">${job.match_reason}</p>
                                <a href="${job.url}" target="_blank" class="text-blue-600 text-sm font-medium hover:underline">View Job →</a>
                            </div>
                        `).join('');
                    }
                } else {
                    elements.jobsList.innerHTML = `<div class="text-red-500">Failed to fetch jobs.</div>`;
                }
            } catch (error) {
                elements.jobsList.innerHTML = `<div class="text-red-500">An error occurred while fetching jobs.</div>`;
            }
        };
    </script>
</body>
</html>
"""

@app.post("/api/upload_resume")
async def upload_resume(file: UploadFile = File(...)):
    """Parses a resume file and extracts key information."""
    content = await file.read()
    
    if file.filename.lower().endswith('.pdf'):
        text = extract_text_from_pdf(content)
    elif file.filename.lower().endswith('.docx'):
        text = extract_text_from_docx(content)
    else:
        text = content.decode('utf-8', errors='ignore')
    
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from file.")

    # Basic analysis functions
    def extract_skills(text_lower: str) -> List[str]:
        found_skills = {skill for skill in SKILLS if skill in text_lower}
        return sorted(list(found_skills))

    def calculate_ats_score(text_lower: str, skills: List[str]) -> int:
        score = 30  # Base score
        score += min(40, len(skills) * 4)  # Skills bonus
        years_matches = re.findall(r'(\d+)\s*years?', text_lower)
        if years_matches:
            score += min(20, int(max(years_matches)) * 2) # Experience bonus
        keywords = ['developed', 'built', 'designed', 'implemented', 'managed', 'led']
        score += min(10, sum(text_lower.count(kw) for kw in keywords))
        return min(100, max(0, score))

    def best_fit_domain(skills: List[str]) -> str:
        domains = {
            "Backend Engineering": {"python", "java", "node", "django", "flask", "fastapi", "sql", "api", "microservices"},
            "Frontend Engineering": {"javascript", "react", "vue", "angular", "html", "css", "typescript"},
            "Data Science": {"python", "sql", "machine learning", "ml", "tensorflow", "pytorch", "pandas"},
            "DevOps": {"aws", "azure", "gcp", "docker", "kubernetes", "git", "jenkins"},
        }
        
        skill_set = set(s.lower() for s in skills)
        domain_scores = {domain: len(skill_set & keywords) for domain, keywords in domains.items()}
        
        if not any(domain_scores.values()):
            return "General"
        
        return max(domain_scores, key=domain_scores.get)

    text_lower = text.lower()
    skills = extract_skills(text_lower)
    ats_score = calculate_ats_score(text_lower, skills)
    domain = best_fit_domain(skills)
    experience_years = int(max(re.findall(r'(\d+)\s*years?', text_lower), default="0"))

    return JSONResponse(content={
        "skills": skills,
        "ats_score": ats_score,
        "best_fit_domain": domain,
        "experience_years": experience_years,
        "text_preview": text[:200]
    })

@app.post("/api/generate_questions")
async def generate_questions(req: GenerateQuestionsRequest):
    """Generates personalized interview questions using the OpenAI API."""
    try:
        openai.api_key = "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"
    except Exception as e:
        print(f"API key not configured: {e}")
        return JSONResponse(content={"questions": ["Tell me about your experience.", "What are your career goals?"]}, status_code=500)

    try:
        skills_text = ", ".join(req.skills) or "general software development"
        prompt = f"Generate 3 technical and 1 behavioral interview question for a candidate with skills in: {skills_text} for a {req.role} role. Return as a JSON array of strings."
        
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            response_format={"type": "json_object"}
        )
        questions_dict = json.loads(response.choices[0].message.content)
        questions = questions_dict.get("questions", [])[:4]

        if questions:
            return JSONResponse(content={"questions": questions})
        else:
            raise ValueError("No questions found in AI response.")

    except Exception as e:
        print(f"OpenAI question generation failed: {e}")
        # Fallback to predefined questions if AI generation fails
        return JSONResponse(content={"questions": [
            f"Tell me about a project where you used {req.skills[0] if req.skills else 'a key skill'}.",
            f"How do you approach problem-solving in {req.role}?",
            "Describe a time you handled a difficult technical challenge.",
            "What are your long-term career goals?"
        ]}, status_code=200)

@app.post("/api/evaluate")
async def evaluate_answer(req: EvaluateRequest):
    """Evaluates an answer using the OpenAI API."""
    try:
        openai.api_key = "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"
        
        prompt = f"""Evaluate the following interview answer to the question.
Question: {req.question}
Answer: {req.transcript}

Provide a score from 0-100 and concise feedback. Focus on technical accuracy, clarity, and completeness.
Return a JSON object with 'score' (integer), 'feedback' (array of strings), 'word_count' (integer), and 'fillers' (integer, for words like 'um', 'uh', 'you know')."""

        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return JSONResponse(content=result)
    except Exception as e:
        print(f"OpenAI evaluation failed: {e}")
        # Fallback to rule-based evaluation if AI fails
        transcript_lower = req.transcript.lower()
        word_count = len(transcript_lower.split())
        fillers = sum(transcript_lower.count(fw) for fw in ["um", "uh", "like", "you know"])
        score = max(30, 80 - fillers * 5)
        feedback = ["AI evaluation failed. This is basic feedback.", "Focus on being concise and avoiding filler words."]
        return JSONResponse(content={"score": score, "feedback": feedback, "word_count": word_count, "fillers": fillers})

@app.get("/api/jobs")
async def find_jobs(skills: str, domain: str):
    """Fetches job postings from a public API, with a static fallback if fetching fails."""
    jobs_list = []
    
    # Try fetching jobs from the Remotive API
    try:
        skill_list = [s.strip() for s in skills.split(',')]
        query = ' '.join(skill_list[:3] + [domain])
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"https://remotive.com/api/remote-jobs?search={query}", timeout=10)
            if response.status_code == 200:
                jobs_data = response.json().get("jobs", [])
                for job in jobs_data[:5]: # Take top 5 results
                    title = job.get("title", "")
                    match_reason = f"This job requires skills in {', '.join(skill_list[:2])} and has a similar title to your best-fit domain."
                    jobs_list.append({
                        "title": title,
                        "company_name": job.get("company_name", "N/A"),
                        "location": job.get("job_type", "Remote"),
                        "url": job.get("url", "#"),
                        "match_reason": match_reason
                    })
    except Exception as e:
        print(f"Job API fetch failed: {e}")

    # Fallback to a static list if no jobs were found
    if not jobs_list:
        jobs_list = [
            {
                "title": f"Senior {domain.replace('Engineering', 'Engineer').replace('Science', 'Scientist')} at Tech Solutions",
                "company_name": "Tech Solutions Inc.",
                "location": "Remote",
                "url": "#",
                "match_reason": f"Perfect fit for a candidate with a strong background in {domain} and {skills.split(',')[0]} skills."
            },
            {
                "title": f"{skills.split(',')[0]} Developer at Innovate Labs",
                "company_name": "Innovate Labs",
                "location": "New York, NY",
                "url": "#",
                "match_reason": f"A great match for your expertise in {skills.split(',')[0]}."
            },
            {
                "title": f"Lead {domain.replace('Engineering', 'Engineer').replace('Science', 'Scientist')} at GlobalTech",
                "company_name": "GlobalTech Corp",
                "location": "San Francisco, CA",
                "url": "#",
                "match_reason": f"Leadership opportunity for a professional with experience in {domain}."
            },
            {
                "title": f"Full Stack Engineer at WebDev Co.",
                "company_name": "WebDev Co.",
                "location": "Hybrid",
                "url": "#",
                "match_reason": "A well-rounded role that matches your diverse skill set."
            },
            {
                "title": "Data Analyst at Data Minds",
                "company_name": "Data Minds LLC",
                "location": "Remote",
                "url": "#",
                "match_reason": "Ideal for a candidate with skills in data analysis and machine learning."
            }
        ]

    return JSONResponse(content={"jobs": jobs_list[:5]})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
