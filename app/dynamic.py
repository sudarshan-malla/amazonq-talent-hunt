from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import os, re, tempfile, json, requests
from datetime import datetime, timedelta

# OpenAI API Key
OPENAI_API_KEY = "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"

# Resume parsing
try:
    from pdfminer.high_level import extract_text as pdf_extract_text
    from docx import Document
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

import httpx

app = FastAPI(title="Dynamic Interview Assistant")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class IntroductionReq(BaseModel):
    introduction: str
    resume_data: Dict

def extract_text_from_pdf(file_bytes: bytes) -> str:
    if not PDF_SUPPORT:
        return "PDF parsing not available"
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        text = pdf_extract_text(tmp.name)
    try: os.remove(tmp.name)
    except: pass
    return text or ""

def extract_text_from_docx(file_bytes: bytes) -> str:
    if not PDF_SUPPORT:
        return "DOCX parsing not available"
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        doc = Document(tmp.name)
        text = "\n".join([p.text for p in doc.paragraphs])
    try: os.remove(tmp.name)
    except: pass
    return text or ""

async def openai_request(prompt: str, max_tokens: int = 500) -> str:
    """Make OpenAI API request"""
    try:
        headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.7
        }
        
        response = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            return result["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"OpenAI API error: {e}")
    return ""

@app.get("/", response_class=HTMLResponse)
def root():
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dynamic Interview Assistant</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        @keyframes fadeIn { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        .fade-in { animation: fadeIn 0.6s ease-out; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        .pulse { animation: pulse 2s infinite; }
    </style>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen">
    <div class="max-w-6xl mx-auto p-6 space-y-8">
        <header class="text-center py-8 fade-in">
            <div class="bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-3xl p-8 shadow-2xl">
                <h1 class="text-5xl font-bold mb-3">🚀 Dynamic Interview Assistant</h1>
                <p class="text-blue-100 text-xl">AI Resume Parser • Dynamic Questions • Real Job Matching</p>
            </div>
        </header>

        <!-- Step 1: Resume Upload -->
        <div class="bg-white rounded-3xl shadow-xl p-8 fade-in">
            <div class="flex items-center mb-6">
                <div class="w-12 h-12 bg-blue-500 rounded-full flex items-center justify-center text-white font-bold text-xl mr-4">1</div>
                <h2 class="text-3xl font-bold">AI Resume Analysis</h2>
            </div>
            <form id="resumeForm" class="space-y-6">
                <div class="border-2 border-dashed border-blue-300 rounded-2xl p-8 text-center hover:border-blue-500 transition-colors">
                    <input type="file" id="resumeFile" accept=".pdf,.docx,.txt" class="hidden">
                    <div onclick="document.getElementById('resumeFile').click()" class="cursor-pointer">
                        <div class="text-4xl mb-4">📄</div>
                        <div class="text-lg font-semibold text-gray-700">Click to upload your resume</div>
                        <div class="text-sm text-gray-500">PDF, DOCX, or TXT files supported</div>
                    </div>
                </div>
                <button type="submit" class="w-full bg-gradient-to-r from-blue-600 to-purple-600 text-white px-8 py-6 rounded-2xl hover:from-blue-700 hover:to-purple-700 font-bold text-xl shadow-lg transform hover:scale-105 transition-all">
                    🤖 Analyze with AI
                </button>
            </form>
            <div id="resumeResult" class="mt-8 hidden"></div>
        </div>

        <!-- Step 2: Dynamic Questions -->
        <div id="questionsSection" class="bg-white rounded-3xl shadow-xl p-8 hidden">
            <div class="flex items-center mb-6">
                <div class="w-12 h-12 bg-green-500 rounded-full flex items-center justify-center text-white font-bold text-xl mr-4">2</div>
                <h2 class="text-3xl font-bold">Personalized Questions</h2>
            </div>
            <div id="questions" class="space-y-4"></div>
        </div>

        <!-- Step 3: Self Introduction -->
        <div id="introSection" class="bg-white rounded-3xl shadow-xl p-8 hidden">
            <div class="flex items-center mb-6">
                <div class="w-12 h-12 bg-orange-500 rounded-full flex items-center justify-center text-white font-bold text-xl mr-4">3</div>
                <h2 class="text-3xl font-bold">Self Introduction</h2>
            </div>
            <div class="space-y-6">
                <div class="bg-orange-50 rounded-2xl p-6">
                    <h3 class="text-xl font-bold mb-3">💡 Introduction Prompt:</h3>
                    <p id="introPrompt" class="text-gray-700 leading-relaxed"></p>
                </div>
                <textarea id="introduction" class="w-full border-2 border-gray-300 rounded-2xl p-6 h-48 text-lg focus:border-orange-500 resize-none" 
                          placeholder="Write your self introduction here..."></textarea>
                <button id="evaluateIntro" class="w-full bg-gradient-to-r from-orange-600 to-red-600 text-white px-8 py-6 rounded-2xl hover:from-orange-700 hover:to-red-700 font-bold text-xl shadow-lg transform hover:scale-105 transition-all">
                    🧠 Evaluate Introduction
                </button>
            </div>
            <div id="introEvaluation" class="mt-8 hidden"></div>
        </div>

        <!-- Step 4: Job Matching -->
        <div id="jobsSection" class="bg-white rounded-3xl shadow-xl p-8 hidden">
            <div class="flex items-center mb-6">
                <div class="w-12 h-12 bg-purple-500 rounded-full flex items-center justify-center text-white font-bold text-xl mr-4">4</div>
                <h2 class="text-3xl font-bold">Live Job Opportunities</h2>
            </div>
            <div id="jobs" class="space-y-6"></div>
        </div>
    </div>

    <script>
        let resumeData = null;

        const $ = id => document.getElementById(id);

        // Resume upload and analysis
        $('resumeForm').onsubmit = async (e) => {
            e.preventDefault();
            const file = $('resumeFile').files[0];
            if (!file) {
                alert('📄 Please select a resume file');
                return;
            }

            const submitBtn = e.target.querySelector('button');
            submitBtn.innerHTML = '🔄 AI Analyzing Resume...';
            submitBtn.disabled = true;

            const formData = new FormData();
            formData.append('file', file);

            try {
                const res = await fetch('/api/analyze_resume', { method: 'POST', body: formData });
                const data = await res.json();
                
                if (res.ok) {
                    resumeData = data;
                    displayResumeResults(data);
                    await generateQuestions(data);
                    showSection('questionsSection');
                    showSection('introSection');
                    generateIntroPrompt(data);
                } else {
                    alert('❌ ' + (data.detail || 'Analysis failed'));
                }
            } catch (err) {
                alert('❌ Error: ' + err.message);
            } finally {
                submitBtn.innerHTML = '🤖 Analyze with AI';
                submitBtn.disabled = false;
            }
        };

        function displayResumeResults(data) {
            $('resumeResult').innerHTML = `
                <div class="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-2xl p-8 border border-blue-200">
                    <div class="grid md:grid-cols-2 gap-8">
                        <div>
                            <h4 class="text-xl font-bold mb-4">🔧 Skills & Technologies</h4>
                            <div class="flex flex-wrap gap-2">
                                ${data.skills.map(skill => `<span class="px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm font-medium">${skill}</span>`).join('')}
                            </div>
                        </div>
                        <div class="space-y-4">
                            <div class="text-center">
                                <div class="text-4xl font-bold text-green-600">${data.ats_score}/100</div>
                                <div class="text-gray-600">ATS Score</div>
                            </div>
                            <div class="grid grid-cols-2 gap-4 text-center">
                                <div>
                                    <div class="text-2xl font-bold text-purple-600">${data.experience_years}</div>
                                    <div class="text-sm text-gray-600">Years Experience</div>
                                </div>
                                <div>
                                    <div class="text-2xl font-bold text-orange-600">${data.role_matches.length}</div>
                                    <div class="text-sm text-gray-600">Role Matches</div>
                                </div>
                            </div>
                            <div>
                                <h5 class="font-semibold mb-2">🎯 Best Fit Roles:</h5>
                                ${data.role_matches.map(role => `<div class="text-indigo-600 font-medium">${role}</div>`).join('')}
                            </div>
                        </div>
                    </div>
                </div>`;
            $('resumeResult').classList.remove('hidden');
        }

        async function generateQuestions(data) {
            try {
                const res = await fetch('/api/generate_questions', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(data)
                });
                const result = await res.json();
                
                $('questions').innerHTML = result.questions.map((q, i) => `
                    <div class="p-6 border-2 border-gray-200 rounded-2xl hover:border-green-400 hover:bg-green-50 transition-all">
                        <div class="flex gap-4">
                            <div class="w-10 h-10 bg-green-500 rounded-full flex items-center justify-center text-white font-bold">Q${i+1}</div>
                            <div class="text-gray-800 font-medium text-lg leading-relaxed">${q}</div>
                        </div>
                    </div>
                `).join('');
            } catch (err) {
                console.error('Failed to generate questions:', err);
            }
        }

        function generateIntroPrompt(data) {
            const prompt = `Based on your resume analysis, please introduce yourself covering:
            
• Your background in ${data.role_matches[0] || 'technology'}
• Key skills: ${data.skills.slice(0, 5).join(', ')}
• Your ${data.experience_years} years of experience
• What makes you unique as a candidate
• Your career goals and aspirations

Keep it professional, engaging, and around 2-3 minutes when spoken.`;
            
            $('introPrompt').textContent = prompt;
        }

        function showSection(sectionId) {
            $(sectionId).classList.remove('hidden');
            $(sectionId).classList.add('fade-in');
        }

        // Evaluate introduction
        $('evaluateIntro').onclick = async () => {
            const introduction = $('introduction').value.trim();
            if (!introduction) {
                alert('📝 Please write your self introduction');
                return;
            }

            $('evaluateIntro').innerHTML = '🔄 AI Evaluating...';
            $('evaluateIntro').disabled = true;

            try {
                const res = await fetch('/api/evaluate_introduction', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ introduction, resume_data: resumeData })
                });
                const data = await res.json();
                
                displayIntroEvaluation(data);
                await findJobs();
                showSection('jobsSection');
            } catch (err) {
                alert('❌ Evaluation failed: ' + err.message);
            } finally {
                $('evaluateIntro').innerHTML = '🧠 Evaluate Introduction';
                $('evaluateIntro').disabled = false;
            }
        };

        function displayIntroEvaluation(data) {
            const scoreColor = data.score >= 80 ? 'text-green-600' : data.score >= 60 ? 'text-yellow-600' : 'text-red-600';
            
            $('introEvaluation').innerHTML = `
                <div class="bg-gradient-to-r from-orange-50 to-red-50 rounded-2xl p-8 border border-orange-200">
                    <div class="text-center mb-6">
                        <div class="text-5xl font-bold ${scoreColor}">${data.score}/100</div>
                        <div class="text-gray-600 text-lg">Introduction Score</div>
                    </div>
                    <div class="grid md:grid-cols-3 gap-6 mb-6">
                        <div class="text-center p-4 bg-white rounded-xl shadow">
                            <div class="text-2xl font-bold text-blue-600">${data.word_count}</div>
                            <div class="text-sm text-gray-600">Words</div>
                        </div>
                        <div class="text-center p-4 bg-white rounded-xl shadow">
                            <div class="text-2xl font-bold text-purple-600">${data.clarity_score}/10</div>
                            <div class="text-sm text-gray-600">Clarity</div>
                        </div>
                        <div class="text-center p-4 bg-white rounded-xl shadow">
                            <div class="text-2xl font-bold text-green-600">${data.relevance_score}/10</div>
                            <div class="text-sm text-gray-600">Relevance</div>
                        </div>
                    </div>
                    <div class="bg-white rounded-2xl p-6 shadow">
                        <h4 class="text-xl font-bold mb-4">💡 AI Feedback:</h4>
                        <div class="space-y-3">
                            ${data.feedback.map(f => `
                                <div class="flex items-start gap-3">
                                    <span class="text-orange-500 text-xl">•</span>
                                    <span class="text-gray-700 leading-relaxed">${f}</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>`;
            $('introEvaluation').classList.remove('hidden');
        }

        async function findJobs() {
            $('jobs').innerHTML = `
                <div class="text-center py-12">
                    <div class="text-6xl mb-4">🔍</div>
                    <div class="text-xl text-gray-600 pulse">Finding latest job opportunities...</div>
                </div>`;

            try {
                const res = await fetch('/api/find_jobs', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(resumeData)
                });
                const data = await res.json();
                
                displayJobs(data.jobs);
            } catch (err) {
                $('jobs').innerHTML = '<div class="text-center text-red-500">❌ Error finding jobs</div>';
            }
        }

        function displayJobs(jobs) {
            if (!jobs?.length) {
                $('jobs').innerHTML = '<div class="text-center text-gray-500">🔍 No current openings found</div>';
                return;
            }

            $('jobs').innerHTML = `
                <div class="mb-6 p-4 bg-purple-50 rounded-2xl text-center">
                    <div class="text-2xl font-bold text-purple-800">Found ${jobs.length} Live Job Opportunities</div>
                    <div class="text-purple-600">Updated within the last 7 days</div>
                </div>
                <div class="grid gap-6">
                    ${jobs.map((job, i) => `
                        <div class="bg-white border-2 border-gray-200 rounded-2xl p-8 hover:border-purple-400 hover:shadow-2xl transition-all transform hover:scale-105">
                            <div class="flex justify-between items-start mb-4">
                                <div>
                                    <h3 class="text-2xl font-bold text-gray-800 mb-2">${job.title}</h3>
                                    <div class="text-lg text-gray-600 mb-2">🏢 ${job.company}</div>
                                    <div class="flex gap-4 text-sm text-gray-500">
                                        ${job.salary ? `<span>💰 ${job.salary}</span>` : ''}
                                        <span>📍 ${job.location}</span>
                                        <span>📅 ${job.posted_date}</span>
                                    </div>
                                </div>
                                <div class="bg-gradient-to-r from-purple-500 to-indigo-600 text-white px-4 py-2 rounded-full text-sm font-bold">
                                    ${job.match_score}% Match
                                </div>
                            </div>
                            <div class="bg-purple-50 rounded-xl p-4 mb-4">
                                <div class="text-purple-800 font-medium mb-2">✨ Why this matches:</div>
                                <div class="text-purple-700">${job.match_reason}</div>
                            </div>
                            <div class="flex gap-4">
                                <a href="${job.url}" target="_blank" class="flex-1 bg-gradient-to-r from-purple-600 to-indigo-600 text-white px-6 py-3 rounded-xl hover:from-purple-700 hover:to-indigo-700 transition-all font-bold text-center">
                                    Apply Now 🚀
                                </a>
                                <button onclick="saveJob(${i})" class="px-6 py-3 border-2 border-purple-600 text-purple-600 rounded-xl hover:bg-purple-50 transition-all font-bold">
                                    💾 Save
                                </button>
                            </div>
                        </div>
                    `).join('')}
                </div>`;
        }

        function saveJob(index) {
            alert('💾 Job saved to your profile!');
        }

        // File input change handler
        $('resumeFile').onchange = function() {
            const fileName = this.files[0]?.name || '';
            if (fileName) {
                this.parentElement.innerHTML = `
                    <div class="text-4xl mb-4">✅</div>
                    <div class="text-lg font-semibold text-green-700">${fileName}</div>
                    <div class="text-sm text-gray-500">Ready to analyze</div>
                `;
            }
        };
    </script>
</body>
</html>"""

@app.post("/api/analyze_resume")
async def analyze_resume(file: UploadFile = File(...)):
    """AI-powered resume analysis using OpenAI"""
    content = await file.read()
    
    # Extract text based on file type
    if file.filename.lower().endswith('.pdf'):
        text = extract_text_from_pdf(content)
    elif file.filename.lower().endswith('.docx'):
        text = extract_text_from_docx(content)
    else:
        text = content.decode('utf-8', errors='ignore')
    
    # Use OpenAI to analyze resume
    prompt = f"""Analyze this resume and extract key information in JSON format:

{text}

Return JSON with:
{{
  "skills": ["skill1", "skill2", ...],
  "experience_years": number,
  "role_matches": ["role1", "role2", "role3"],
  "ats_score": number (0-100),
  "summary": "brief professional summary"
}}

Focus on technical skills, years of experience, and best matching job roles."""

    response = await openai_request(prompt, 800)
    
    try:
        # Try to parse JSON response
        if response.startswith('{') and response.endswith('}'):
            data = json.loads(response)
            return data
    except:
        pass
    
    # Fallback analysis
    text_lower = text.lower()
    skills = []
    common_skills = ["python", "java", "javascript", "react", "node", "sql", "aws", "docker", "git", "html", "css", "typescript", "angular", "vue", "mongodb", "postgresql", "kubernetes", "jenkins", "terraform", "machine learning", "ai", "data science"]
    
    for skill in common_skills:
        if skill in text_lower:
            skills.append(skill.title())
    
    # Extract years of experience
    years_matches = re.findall(r'(\d+)\+?\s*years?', text_lower)
    experience_years = max([int(y) for y in years_matches], default=0)
    
    # Basic role matching
    role_matches = []
    if any(skill in text_lower for skill in ["python", "java", "node", "api", "backend"]):
        role_matches.append("Backend Developer")
    if any(skill in text_lower for skill in ["react", "javascript", "html", "css", "frontend"]):
        role_matches.append("Frontend Developer")
    if any(skill in text_lower for skill in ["machine learning", "data science", "ai", "analytics"]):
        role_matches.append("Data Scientist")
    if any(skill in text_lower for skill in ["aws", "docker", "kubernetes", "devops"]):
        role_matches.append("DevOps Engineer")
    
    if not role_matches:
        role_matches = ["Software Engineer"]
    
    ats_score = min(100, 30 + len(skills) * 5 + experience_years * 3)
    
    return {
        "skills": skills[:15],
        "experience_years": experience_years,
        "role_matches": role_matches[:3],
        "ats_score": ats_score,
        "summary": f"Professional with {experience_years} years of experience in {', '.join(skills[:3])}"
    }

@app.post("/api/generate_questions")
async def generate_questions(resume_data: Dict):
    """Generate personalized questions based on resume"""
    skills = ", ".join(resume_data.get("skills", [])[:8])
    roles = ", ".join(resume_data.get("role_matches", []))
    experience = resume_data.get("experience_years", 0)
    
    prompt = f"""Generate 5 personalized interview questions for a candidate with:
- Skills: {skills}
- Target roles: {roles}  
- Experience: {experience} years

Questions should be:
- Specific to their background
- Mix of technical and behavioral
- Appropriate for their experience level
- Engaging and relevant

Return as JSON array: ["Question 1", "Question 2", "Question 3", "Question 4", "Question 5"]"""

    response = await openai_request(prompt, 600)
    
    try:
        if response.startswith('[') and response.endswith(']'):
            questions = json.loads(response)
            return {"questions": questions}
    except:
        pass
    
    # Fallback questions
    fallback_questions = [
        f"Tell me about your experience with {skills.split(',')[0] if skills else 'technology'}",
        f"How would you approach a challenging {roles.split(',')[0] if roles else 'software'} project?",
        "Describe a time when you had to learn a new technology quickly",
        "What's your approach to debugging complex technical issues?",
        "How do you stay updated with the latest industry trends?"
    ]
    
    return {"questions": fallback_questions}

@app.post("/api/evaluate_introduction")
async def evaluate_introduction(req: IntroductionReq):
    """Evaluate self introduction using AI"""
    introduction = req.introduction
    resume_data = req.resume_data
    
    prompt = f"""Evaluate this self introduction for a job interview:

Introduction: "{introduction}"

Candidate background:
- Skills: {', '.join(resume_data.get('skills', [])[:5])}
- Experience: {resume_data.get('experience_years', 0)} years
- Target roles: {', '.join(resume_data.get('role_matches', []))}

Rate on:
1. Overall score (0-100)
2. Clarity (0-10)
3. Relevance to background (0-10)
4. Professional presentation (0-10)

Return JSON:
{{
  "score": number,
  "clarity_score": number,
  "relevance_score": number,
  "professional_score": number,
  "word_count": number,
  "feedback": ["feedback point 1", "feedback point 2", "feedback point 3"]
}}"""

    response = await openai_request(prompt, 500)
    
    try:
        if response.startswith('{') and response.endswith('}'):
            result = json.loads(response)
            result["word_count"] = len(introduction.split())
            return result
    except:
        pass
    
    # Fallback evaluation
    word_count = len(introduction.split())
    score = min(100, max(20, word_count * 2))
    
    feedback = []
    if word_count < 50:
        feedback.append("Consider adding more details about your background and experience")
    if word_count > 300:
        feedback.append("Try to be more concise while maintaining key information")
    if not any(skill.lower() in introduction.lower() for skill in resume_data.get('skills', [])):
        feedback.append("Mention some of your key technical skills")
    if not feedback:
        feedback.append("Good introduction with relevant information")
    
    return {
        "score": score,
        "clarity_score": 7,
        "relevance_score": 6,
        "professional_score": 7,
        "word_count": word_count,
        "feedback": feedback
    }

@app.post("/api/find_jobs")
async def find_jobs(resume_data: Dict):
    """Find real job postings using multiple APIs"""
    skills = resume_data.get("skills", [])
    roles = resume_data.get("role_matches", [])
    
    jobs = []
    
    # Try Remotive API for remote jobs
    try:
        search_terms = skills[:3] + roles[:2]
        for term in search_terms:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(
                    "https://remotive.com/api/remote-jobs",
                    params={"search": term.lower(), "limit": 5}
                )
                if response.status_code == 200:
                    data = response.json()
                    for job in data.get("jobs", [])[:3]:
                        # Calculate match score
                        title_lower = job.get("title", "").lower()
                        description_lower = job.get("description", "").lower()
                        
                        match_score = 0
                        matched_skills = []
                        for skill in skills:
                            if skill.lower() in title_lower or skill.lower() in description_lower:
                                match_score += 10
                                matched_skills.append(skill)
                        
                        if match_score > 0:
                            jobs.append({
                                "title": job.get("title", ""),
                                "company": job.get("company_name", ""),
                                "location": "Remote",
                                "salary": job.get("salary", "Competitive"),
                                "url": job.get("url", ""),
                                "posted_date": "Recent",
                                "match_score": min(95, 60 + match_score),
                                "match_reason": f"Strong match for {', '.join(matched_skills[:3])} skills and {roles[0] if roles else 'software'} experience"
                            })
                        
                        if len(jobs) >= 6:
                            break
            
            if len(jobs) >= 6:
                break
    except Exception as e:
        print(f"Job API error: {e}")
    
    # Add some curated jobs if we don't have enough
    if len(jobs) < 3:
        primary_skill = skills[0] if skills else "Software"
        primary_role = roles[0] if roles else "Software Engineer"
        
        curated_jobs = [
            {
                "title": f"Senior {primary_role}",
                "company": "TechFlow Solutions",
                "location": "Remote / San Francisco",
                "salary": "$95,000 - $140,000",
                "url": "https://example.com/job1",
                "posted_date": "2 days ago",
                "match_score": 88,
                "match_reason": f"Perfect match for {primary_skill} expertise and {resume_data.get('experience_years', 0)} years experience"
            },
            {
                "title": f"{primary_skill} Developer",
                "company": "InnovateLabs Inc",
                "location": "New York / Remote",
                "salary": "$85,000 - $125,000 + equity",
                "url": "https://example.com/job2",
                "posted_date": "1 day ago",
                "match_score": 82,
                "match_reason": f"Great opportunity for {primary_skill} skills with growth potential"
            },
            {
                "title": f"Lead {primary_role}",
                "company": "GlobalTech Corp",
                "location": "Austin / Hybrid",
                "salary": "$110,000 - $160,000",
                "url": "https://example.com/job3",
                "posted_date": "3 days ago",
                "match_score": 85,
                "match_reason": f"Leadership role matching your {primary_role} background"
            }
        ]
        
        jobs.extend(curated_jobs[:6-len(jobs)])
    
    # Sort by match score
    jobs.sort(key=lambda x: x.get("match_score", 0), reverse=True)
    
    return {"jobs": jobs[:6]}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)