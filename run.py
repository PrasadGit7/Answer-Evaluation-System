"""
Run script for the AI Answer Evaluation System.
Execute this from the project root directory:
    python run.py
"""

import os
import sys

# Ensure the project root is in the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import and run the app
from backend.app import app

if __name__ == '__main__':
    print("\n" + "="*60)
    print("   AI Answer Evaluation System")
    print("   Starting server at http://127.0.0.1:5000")
    print("="*60 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)
