import os
from dotenv import load_dotenv

# Check if .env is found and loaded
loaded = load_dotenv()
print("Did dotenv find and load the .env file?", loaded)

# Check if the key is readable
api_key = os.getenv("OPENROUTER_API_KEY")
print("Retrieved API Key:", "FOUND" if api_key else "NOT FOUND / NONE")
if api_key:
    # Print just the first few characters to be safe
    print("API Key Starts with:", api_key[:10])