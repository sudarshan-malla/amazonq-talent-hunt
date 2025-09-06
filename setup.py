#!/usr/bin/env python3
"""
Setup script for Intelligent Mock Interview Assistant
"""
import os
import subprocess
import sys

def run_cmd(cmd):
    """Run command and return success status"""
    try:
        subprocess.run(cmd, shell=True, check=True)
        return True
    except subprocess.CalledProcessError:
        return False

def main():
    print("🚀 Setting up Intelligent Mock Interview Assistant...")
    
    # Create virtual environment
    print("📦 Creating virtual environment...")
    if not run_cmd("python -m venv .venv"):
        print("❌ Failed to create virtual environment")
        return False
    
    # Activate and install dependencies
    print("📥 Installing dependencies...")
    activate_cmd = ".venv\\Scripts\\activate" if os.name == 'nt' else "source .venv/bin/activate"
    pip_cmd = ".venv\\Scripts\\pip" if os.name == 'nt' else ".venv/bin/pip"
    
    if not run_cmd(f"{pip_cmd} install -r requirements.txt"):
        print("❌ Failed to install dependencies")
        return False
    
    # Download spaCy model
    print("🧠 Downloading spaCy model...")
    python_cmd = ".venv\\Scripts\\python" if os.name == 'nt' else ".venv/bin/python"
    run_cmd(f"{python_cmd} -m spacy download en_core_web_sm")
    
    # Create .env file if it doesn't exist
    if not os.path.exists(".env"):
        print("⚙️ Creating .env file...")
        with open(".env", "w") as f:
            f.write("# Optional: Set your OpenAI API key for transcription\n")
            f.write("# OPENAI_API_KEY=sk-your-key-here\n\n")
            f.write("# Optional: Enable Amazon Q CLI integration\n")
            f.write("# USE_AMAZON_Q=1\n")
            f.write("# AMAZON_Q_CMD=amazonq\n")
    
    print("✅ Setup complete!")
    print("\n🎯 Next steps:")
    print("1. Activate virtual environment:")
    if os.name == 'nt':
        print("   .venv\\Scripts\\activate")
    else:
        print("   source .venv/bin/activate")
    print("2. (Optional) Edit .env file with your API keys")
    print("3. Start the server:")
    print("   uvicorn app.main:app --reload")
    print("4. Open http://127.0.0.1:8000")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)