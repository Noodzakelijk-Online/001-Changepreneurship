"""Development runner for Changepreneurship backend"""
import os

try:
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    load_dotenv(env_path)
except ImportError:
    print("[run_dev] python-dotenv not installed, using existing environment")

print(f"[run_dev] DATABASE_URL configured: {'yes' if os.getenv('DATABASE_URL') else 'no'}")

from src.main import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
