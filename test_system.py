#!/usr/bin/env python3
"""
Test script for Mock Interview Assistant
"""
import asyncio
import json
from app.main import extract_skills_and_keywords, ats_score, best_fit_domain, llm_generate_questions

async def test_resume_analysis():
    """Test resume parsing and analysis"""
    print("🧪 Testing resume analysis...")
    
    sample_resume = """
    John Doe
    Senior Software Engineer
    
    Experience:
    - 5 years developing Python web applications using Django and FastAPI
    - Built REST APIs and microservices on AWS
    - Experience with React, JavaScript, and PostgreSQL
    - Led team of 3 developers on e-commerce platform
    
    Skills: Python, JavaScript, React, Django, FastAPI, AWS, Docker, PostgreSQL, Git
    """
    
    # Test skill extraction
    result = extract_skills_and_keywords(sample_resume)
    print(f"✅ Skills found: {result['skills'][:5]}...")
    print(f"✅ Keywords found: {result['keywords'][:5]}...")
    
    # Test ATS scoring
    score = ats_score(result['skills'], result['keywords'], "backend")
    print(f"✅ ATS Score: {score}/100")
    
    # Test domain detection
    domain = best_fit_domain(result['skills'])
    print(f"✅ Best fit domain: {domain}")
    
    return result['skills']

async def test_question_generation(skills):
    """Test question generation"""
    print("\n🧪 Testing question generation...")
    
    questions = await llm_generate_questions("backend", skills)
    print(f"✅ Generated {len(questions)} questions:")
    for i, q in enumerate(questions[:2], 1):
        print(f"   {i}. {q[:80]}...")

async def test_evaluation():
    """Test answer evaluation"""
    print("\n🧪 Testing answer evaluation...")
    
    from app.main import EvaluateReq
    from app.main import evaluate
    
    # Mock evaluation request
    req = EvaluateReq(
        question="Explain how you would design a REST API for a library system",
        transcript="I would start by identifying the main resources like books, users, and loans. Then I would design endpoints for CRUD operations, use proper HTTP methods, implement authentication with JWT tokens, and add error handling with appropriate status codes."
    )
    
    result = await evaluate(req)
    print(f"✅ Evaluation score: {result['score']}/100")
    print(f"✅ Coverage: {result['coverage_pct']}%")
    print(f"✅ Word count: {result['word_count']}")

async def main():
    """Run all tests"""
    print("🚀 Testing Mock Interview Assistant System\n")
    
    try:
        # Test resume analysis
        skills = await test_resume_analysis()
        
        # Test question generation
        await test_question_generation(skills)
        
        # Test evaluation
        await test_evaluation()
        
        print("\n✅ All tests passed! System is working correctly.")
        print("\n🎯 Ready to start the server with:")
        print("   uvicorn app.main:app --reload")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)