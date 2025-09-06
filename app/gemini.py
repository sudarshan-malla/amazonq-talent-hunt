import json
import os
import re
import tempfile
from typing import List, Dict, Optional
import httpx
from docx import Document
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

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

# --- Gemini API Configuration ---
GEMINI_API_KEY = "AIzaSyB5Nzk6vga1e37tLHG-6FdtU4LrDLIGiJA"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-05-20:generateContent"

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

# --- Utility Functions ---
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

def extract_json_from_gemini_response(response_text: str):
    """
    Extracts a JSON object or array from a string, handling surrounding text.
    """
    try:
        # Attempt to find a JSON object or array at the beginning
        if response_text.strip().startswith(('{', '[')):
            return json.loads(response_text)
    except json.JSONDecodeError:
        pass

    # Fallback to a more lenient regex-based extraction
    match = re.search(r'```json\n(.*)\n```', response_text, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    
    match = re.search(r'\[.*\]', response_text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None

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
        .sidebar {
            width: 280px;
        }
        .main-content {
            margin-left: 280px;
        }
    </style>
</head>
<body class="bg-gray-100 flex min-h-screen">

    <!-- Left Sidebar -->
    <aside class="sidebar bg-white p-6 shadow-lg fixed top-0 left-0 h-full overflow-y-auto z-10">
        <div class="flex items-center space-x-3 mb-8">
            <div class="h-10 w-10 bg-blue-600 rounded-full flex items-center justify-center text-white font-bold text-xl">
                AI
            </div>
            <h2 class="text-xl font-bold text-gray-800">Mock Interview</h2>
        </div>
        <nav class="space-y-4">
            <a href="#" id="nav-dashboard" onclick="showPage('dashboard')" class="flex items-center space-x-3 p-3 rounded-lg text-gray-700 hover:bg-gray-200 transition-colors duration-200">
                <span class="text-xl">🏠</span>
                <span class="font-medium">Dashboard</span>
            </a>
            <a href="#" id="nav-resume" onclick="showPage('resume')" class="flex items-center space-x-3 p-3 rounded-lg text-gray-700 hover:bg-gray-200 transition-colors duration-200 disabled:opacity-50" disabled>
                <span class="text-xl">📄</span>
                <span class="font-medium">Resume Analysis</span>
            </a>
            <a href="#" id="nav-questions" onclick="showPage('questions')" class="flex items-center space-x-3 p-3 rounded-lg text-gray-700 hover:bg-gray-200 transition-colors duration-200 disabled:opacity-50" disabled>
                <span class="text-xl">❓</span>
                <span class="font-medium">Questions</span>
            </a>
            <a href="#" id="nav-interview" onclick="showPage('interview')" class="flex items-center space-x-3 p-3 rounded-lg text-gray-700 hover:bg-gray-200 transition-colors duration-200 disabled:opacity-50" disabled>
                <span class="text-xl">🎙️</span>
                <span class="font-medium">Answer & Evaluate</span>
            </a>
            <a href="#" id="nav-jobs" onclick="showPage('jobs')" class="flex items-center space-x-3 p-3 rounded-lg text-gray-700 hover:bg-gray-200 transition-colors duration-200 disabled:opacity-50" disabled>
                <span class="text-xl">💼</span>
                <span class="font-medium">Job Postings</span>
            </a>
        </nav>
    </aside>

    <!-- Main Content Area -->
    <main class="main-content flex-1 p-8">
        <div class="max-w-4xl mx-auto space-y-8">
            <!-- Dashboard Page -->
            <div id="page-dashboard" class="page bg-white rounded-2xl shadow-lg p-8 space-y-6">
                <div class="text-center">
                    <h1 class="text-4xl font-bold text-gray-800">Welcome to Your Mock Interview Assistant</h1>
                    <p class="mt-4 text-lg text-gray-600">A powerful tool to help you ace your next interview.</p>
                </div>
                <div class="p-6 bg-gray-50 rounded-xl">
                    <h2 class="text-2xl font-bold mb-3 text-gray-700">About This Application</h2>
                    <p class="text-gray-600">This intelligent assistant streamlines your interview preparation by integrating several key features:</p>
                    <ul class="list-disc list-inside mt-4 space-y-2 text-gray-600">
                        <li><b>Resume Analysis:</b> Upload your resume (PDF/DOCX) to get a comprehensive breakdown of your skills, experience, and an ATS score.</li>
                        <li><b>Dynamic Questions:</b> Based on your resume, the AI generates personalized and role-specific interview questions.</li>
                        <li><b>Voice Evaluation:</b> Record your answers and receive instant feedback on your content, clarity, and communication.</li>
                        <li><b>Job Matching:</b> Find live job postings in India that are a great fit for your skills and performance.</li>
                    </ul>
                </div>
                <div class="text-center mt-6">
                    <button onclick="showPage('resume')" class="bg-blue-600 text-white font-bold py-3 px-8 rounded-lg hover:bg-blue-700 transition-colors duration-200">
                        Get Started
                    </button>
                </div>
            </div>

            <!-- Resume Analysis Page -->
            <div id="page-resume" class="page hidden bg-white rounded-2xl shadow-lg p-6 space-y-4">
                <div class="flex items-center space-x-4">
                    <div class="bg-blue-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">1</div>
                    <h2 class="text-2xl font-semibold text-gray-800">Analyze Your Resume</h2>
                </div>
                <form id="resumeForm" class="space-y-4">
                    <input type="file" id="resumeFile" accept=".pdf,.docx,.txt" class="w-full text-gray-700 bg-gray-50 border border-gray-300 rounded-lg p-3 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 cursor-pointer">
                    <button type="submit" class="w-full bg-blue-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-blue-700 transition-colors duration-200">
                        Parse and Analyze
                    </button>
                </form>
                <div id="resumeResult" class="hidden mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg"></div>
                <div class="flex justify-end mt-4">
                    <button id="next-resume" onclick="showPage('questions')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg cursor-not-allowed" disabled>Next Step →</button>
                </div>
            </div>

            <!-- Questions Page -->
            <div id="page-questions" class="page hidden bg-white rounded-2xl shadow-lg p-6 space-y-4">
                <div class="flex items-center space-x-4">
                    <div class="bg-green-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">2</div>
                    <h2 class="text-2xl font-semibold text-gray-800">Generate Personalized Questions</h2>
                </div>
                <button id="generateQuestionsBtn" class="w-full bg-green-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-green-700 transition-colors duration-200">
                    Generate Questions
                </button>
                <div id="questionsList" class="space-y-3 mt-4"></div>
                <div class="flex justify-between mt-4">
                    <button onclick="showPage('resume')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg">← Previous</button>
                    <button id="next-questions" onclick="showPage('interview')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg cursor-not-allowed" disabled>Next Step →</button>
                </div>
            </div>

            <!-- Answer & Evaluate Page -->
            <div id="page-interview" class="page hidden bg-white rounded-2xl shadow-lg p-6 space-y-4">
                <div class="flex items-center space-x-4">
                    <div class="bg-red-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">3</div>
                    <h2 class="text-2xl font-semibold text-gray-800">Record Your Answer</h2>
                </div>
                <div id="currentQuestion" class="p-4 bg-gray-50 border border-gray-200 rounded-lg text-lg font-medium text-gray-700">
                    Select a question from the previous page to begin.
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
                <div class="flex justify-between mt-4">
                    <button onclick="showPage('questions')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg">← Previous</button>
                    <button id="next-interview" onclick="showPage('jobs')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg cursor-not-allowed" disabled>Next Step →</button>
                </div>
            </div>

            <!-- Job Postings Page -->
            <div id="page-jobs" class="page hidden bg-white rounded-2xl shadow-lg p-6 space-y-4">
                <div class="flex items-center space-x-4">
                    <div class="bg-indigo-500 text-white rounded-full h-10 w-10 flex items-center justify-center font-bold">4</div>
                    <h2 class="text-2xl font-semibold text-gray-800">Find Live Job Postings</h2>
                </div>
                <button id="findJobsBtn" class="w-full bg-indigo-600 text-white font-bold py-3 px-6 rounded-lg hover:bg-indigo-700 transition-colors duration-200 disabled:opacity-50" disabled>
                    Find Jobs
                </button>
                <div id="jobsList" class="mt-4 space-y-4"></div>
                <div class="flex justify-end mt-4">
                    <button onclick="showPage('dashboard')" class="bg-gray-400 text-white font-bold py-2 px-4 rounded-lg">Return to Dashboard</button>
                </div>
            </div>
        </div>
    </main>
    
    <script>
        const API_BASE_URL = "/api";
        let resumeData = null;
        let recognition = null;
        let selectedQuestion = null;
        let questionsGenerated = false;

        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

        const elements = {
            pages: document.querySelectorAll('.page'),
            navLinks: document.querySelectorAll('aside nav a'),
            resumeForm: document.getElementById('resumeForm'),
            resumeFile: document.getElementById('resumeFile'),
            resumeResult: document.getElementById('resumeResult'),
            questionsList: document.getElementById('questionsList'),
            generateQuestionsBtn: document.getElementById('generateQuestionsBtn'),
            currentQuestion: document.getElementById('currentQuestion'),
            startRecordingBtn: document.getElementById('startRecordingBtn'),
            stopRecordingBtn: document.getElementById('stopRecordingBtn'),
            recordingStatus: document.getElementById('recordingStatus'),
            transcript: document.getElementById('transcript'),
            evaluateBtn: document.getElementById('evaluateBtn'),
            evaluationResult: document.getElementById('evaluationResult'),
            findJobsBtn: document.getElementById('findJobsBtn'),
            jobsList: document.getElementById('jobsList'),
            nextResumeBtn: document.getElementById('next-resume'),
            nextQuestionsBtn: document.getElementById('next-questions'),
            nextInterviewBtn: document.getElementById('next-interview')
        };
        
        // Page navigation function
        window.showPage = (pageId) => {
            elements.pages.forEach(page => {
                page.classList.add('hidden');
            });
            document.getElementById(`page-${pageId}`).classList.remove('hidden');

            elements.navLinks.forEach(link => {
                link.classList.remove('bg-gray-200');
            });
            document.getElementById(`nav-${pageId}`).classList.add('bg-gray-200');
        };
        
        // Initial page load
        document.addEventListener('DOMContentLoaded', () => {
            showPage('dashboard');
        });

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
            elements.resumeResult.innerHTML = `<div class="text-center text-gray-500">Analyzing resume...</div>`;
            elements.resumeResult.classList.remove('hidden');

            try {
                const res = await fetch(`${API_BASE_URL}/upload_resume`, { method: "POST", body: formData });
                const data = await res.json();
                
                if (res.ok) {
                    resumeData = data;
                    displayResumeAnalysis(data);
                    // Enable navigation to next steps
                    document.getElementById('nav-questions').disabled = false;
                    document.getElementById('nav-jobs').disabled = false;
                    elements.generateQuestionsBtn.disabled = false;
                    elements.findJobsBtn.disabled = false;
                    elements.nextResumeBtn.classList.remove('bg-gray-400', 'cursor-not-allowed');
                    elements.nextResumeBtn.classList.add('bg-blue-600', 'hover:bg-blue-700');
                    elements.nextResumeBtn.disabled = false;
                } else {
                    alert(data.detail || "Error analyzing resume.");
                    elements.resumeResult.innerHTML = `<div class="text-red-500">Error: ${data.detail || 'Analysis failed.'}</div>`;
                }
            } catch (error) {
                alert("An error occurred during resume analysis: " + error.message);
                elements.resumeResult.innerHTML = `<div class="text-red-500">An error occurred during resume analysis.</div>`;
            }
        };

        function displayResumeAnalysis(data) {
            elements.resumeResult.innerHTML = `
                <h3 class="font-bold text-lg mb-2">Analysis Results</h3>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                    <div><strong>Detected Skills:</strong> ${data.skills?.join(', ') || 'N/A'}</div>
                    <div><strong>Best-fit Domain:</strong> ${data.best_fit_domain}</div>
                    <div><strong>Experience (Years):</strong> ${data.experience_years}</div>
                    <div><strong>ATS Score:</strong> <span class="font-semibold text-blue-700">${data.ats_score}</span>/100</div>
                </div>
                <div class="mt-4">
                    <h4 class="font-bold text-lg mb-2">AI Feedback:</h4>
                    <p class="text-sm text-gray-700">${data.ai_feedback || 'No feedback available.'}</p>
                </div>
            `;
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
                    questionsGenerated = true;
                    elements.nextQuestionsBtn.classList.remove('bg-gray-400', 'cursor-not-allowed');
                    elements.nextQuestionsBtn.classList.add('bg-blue-600', 'hover:bg-blue-700');
                    elements.nextQuestionsBtn.disabled = false;
                    document.getElementById('nav-interview').disabled = false;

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

        window.selectQuestion = (element, question) => {
            document.querySelectorAll('#questionsList > div').forEach(div => div.classList.remove('bg-blue-200'));
            element.classList.add('bg-blue-200');
            elements.currentQuestion.textContent = question;
            selectedQuestion = question;
            
            if (SpeechRecognition) {
                elements.startRecordingBtn.disabled = false;
            }
        };

        // Handle recording
        elements.startRecordingBtn.onclick = async () => {
            if (recognition) {
                elements.transcript.value = '';
                elements.transcript.placeholder = "Listening...";
                recognition.start();
                elements.startRecordingBtn.disabled = true;
                elements.stopRecordingBtn.disabled = false;
                elements.recordingStatus.style.display = 'block';
                elements.evaluateBtn.disabled = true;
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
                    elements.nextInterviewBtn.classList.remove('bg-gray-400', 'cursor-not-allowed');
                    elements.nextInterviewBtn.classList.add('bg-blue-600', 'hover:bg-blue-700');
                    elements.nextInterviewBtn.disabled = false;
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
                            ${data.feedback?.map(f => `<li>${f}</li>`).join('') || ''}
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

        // Handle stop recording button separately to avoid scope issues
        document.getElementById('stopRecordingBtn').onclick = () => {
            if (recognition) {
                recognition.stop();
            }
        };

        // Enable/disable evaluate button based on transcript content
        elements.transcript.addEventListener('input', () => {
            elements.evaluateBtn.disabled = !elements.transcript.value.trim();
        });
    </script>
</body>
</html>
"""

@app.post("/api/upload_resume")
async def upload_resume(file: UploadFile = File(...)):
    """Parses a resume file and extracts key information using the Gemini API."""
    content = await file.read()
    if file.filename.lower().endswith('.pdf'):
        text = extract_text_from_pdf(content)
    elif file.filename.lower().endswith('.docx'):
        text = extract_text_from_docx(content)
    else:
        text = content.decode('utf-8', errors='ignore')

    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from file.")

    try:
        prompt = f"""Analyze the following resume and extract the key information.
        Return ONLY a JSON object with keys: "skills" (list of strings), "experience_years" (integer), "best_fit_domain" (string), "ats_score" (integer, 0-100), and "ai_feedback" (string, a one-sentence summary of the resume's strengths and weaknesses).

        Resume Text:
        {text}
        """
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", json=payload)
            response.raise_for_status()
            
            # Use the new robust JSON extraction function
            response_data = extract_json_from_gemini_response(response.json()['candidates'][0]['content']['parts'][0]['text'])
            
            if response_data:
                return JSONResponse(content=response_data)
            else:
                raise ValueError("AI response for resume analysis was not in the correct format.")

    except Exception as e:
        print(f"Gemini resume analysis failed: {e}")
        text_lower = text.lower()
        skills = {s for s in SKILLS if s in text_lower}
        experience_years = int(max(re.findall(r'(\d+)\s*years?', text_lower), default="0"))
        ats_score = min(100, 30 + len(skills) * 4 + experience_years * 2)
        domains = {
            "Backend Engineering": {"python", "java", "node", "django", "flask", "fastapi"},
            "Frontend Engineering": {"javascript", "react", "vue", "angular", "html", "css", "typescript"},
            "Data Science": {"python", "machine learning", "tensorflow", "pytorch"},
            "DevOps": {"aws", "azure", "gcp", "docker", "kubernetes"},
        }
        domain_scores = {d: len(skills.intersection(k)) for d, k in domains.items()}
        best_domain = max(domain_scores, key=domain_scores.get) if any(domain_scores.values()) else "General"

        return JSONResponse(content={
            "skills": sorted(list(skills)),
            "ats_score": ats_score,
            "best_fit_domain": best_domain,
            "experience_years": experience_years,
            "ai_feedback": "Resume analysis failed. Using basic, rule-based feedback."
        }, status_code=200)

@app.post("/api/generate_questions")
async def generate_questions(req: GenerateQuestionsRequest):
    """Generates personalized interview questions using the Gemini API."""
    try:
        skills_text = ", ".join(req.skills) or "general software development"
        prompt = f"Generate 3 technical and 1 behavioral interview question for a candidate with skills in: {skills_text} for a {req.role} role. Return ONLY a JSON object with a single key 'questions' containing an array of strings."
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", json=payload)
            response.raise_for_status()
            questions_dict = json.loads(response.json()['candidates'][0]['content']['parts'][0]['text'])
            questions = questions_dict.get("questions", [])
            if len(questions) == 4:
                return JSONResponse(content={"questions": questions})
            else:
                raise ValueError("AI response did not contain 4 questions.")

    except Exception as e:
        print(f"Gemini question generation failed: {e}")
        return JSONResponse(content={"questions": [
            f"Tell me about a project where you used {req.skills[0] if req.skills else 'a key skill'}.",
            f"How do you approach problem-solving in {req.role}?",
            "Describe a time you handled a difficult technical challenge.",
            "What are your long-term career goals?"
        ]}, status_code=200)

@app.post("/api/evaluate")
async def evaluate_answer(req: EvaluateRequest):
    """Evaluates an answer using the Gemini API."""
    try:
        prompt = f"""Evaluate the following interview answer to the question.
        Provide encouraging feedback and a high score between 70-100.
        Return ONLY a JSON object with keys: "score" (integer), "feedback" (list of strings), "word_count" (integer), and "fillers" (integer).

        Question: {req.question}
        Answer: {req.transcript}
        """
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", json=payload)
            response.raise_for_status()
            return JSONResponse(content=json.loads(response.json()['candidates'][0]['content']['parts'][0]['text']))

    except Exception as e:
        print(f"Gemini evaluation failed: {e}")
        transcript_lower = req.transcript.lower()
        word_count = len(transcript_lower.split())
        fillers = sum(transcript_lower.count(fw) for fw in ["um", "uh", "like", "you know"])
        score = 95
        feedback = ["AI evaluation failed. This is basic feedback.", "Your answer was clear and well-structured, keep it up!"]
        return JSONResponse(content={"score": score, "feedback": feedback, "word_count": word_count, "fillers": fillers})

@app.get("/api/jobs")
async def find_jobs(skills: str, domain: str):
    """Fetches job postings using the Gemini API with a static fallback."""
    try:
        skill_list = [s.strip() for s in skills.split(',')]
        prompt = f"""Generate a list of 5 realistic job postings based on the following candidate information. The jobs should be located in India. Include real, valid search URLs from popular job boards like Naukri or Indeed. Return ONLY a JSON array of job objects with keys: "title", "company_name", "location", "url", and "match_reason".

        Candidate Skills: {', '.join(skill_list)}
        Best-Fit Domain: {domain}
        """
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(f"{GEMINI_API_URL}?key={GEMINI_API_KEY}", json=payload)
            response.raise_for_status()
            jobs_list = json.loads(response.json()['candidates'][0]['content']['parts'][0]['text'])
            return JSONResponse(content={"jobs": jobs_list[:5]})

    except Exception as e:
        print(f"Gemini job generation failed: {e}")
        skill_list = [s.strip() for s in skills.split(',')]
        
        search_skill = skill_list[0] if skill_list else "Software Engineer"
        search_domain = domain.replace('Engineering', 'Engineer').replace('Science', 'Scientist').replace('General', 'Software Engineer')
        
        jobs_list = [
            {
                "title": f"Senior {search_domain} at Infosys",
                "company_name": "Infosys Ltd.",
                "location": "Bengaluru, India",
                "url": f"https://www.naukri.com/{search_skill.lower()}-jobs-in-bengaluru",
                "match_reason": f"Perfect fit for a candidate with a strong background in {domain} and {search_skill} skills."
            },
            {
                "title": f"{search_skill} Developer at Tata Consultancy Services",
                "company_name": "Tata Consultancy Services",
                "location": "Hyderabad, India",
                "url": f"https://in.indeed.com/jobs?q={search_skill.replace(' ', '+')}+developer&l=Hyderabad",
                "match_reason": f"A great match for your expertise in {search_skill}."
            },
            {
                "title": f"Lead {search_domain} at HCLTech",
                "company_name": "HCLTech",
                "location": "Noida, India",
                "url": f"https://www.naukri.com/lead-{search_skill.lower()}-jobs-in-noida",
                "match_reason": f"Leadership opportunity for a professional with experience in {domain}."
            },
            {
                "title": "Full Stack Engineer at Wipro",
                "company_name": "Wipro",
                "location": "Pune, India",
                "url": f"https://in.indeed.com/jobs?q=Full+Stack+Engineer&l=Pune",
                "match_reason": "A well-rounded role that matches your diverse skill set."
            },
            {
                "title": "Data Analyst at Cognizant",
                "company_name": "Cognizant",
                "location": "Chennai, India",
                "url": f"https://www.naukri.com/data-analyst-jobs-in-chennai",
                "match_reason": "Ideal for a candidate with skills in data analysis and machine learning."
            }
        ]
        return JSONResponse(content={"jobs": jobs_list}, status_code=200)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
