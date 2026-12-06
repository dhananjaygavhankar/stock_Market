from google import genai
import os

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    print("टीप: GEMINI_API_KEY environment variable सेट नाही.")
    print("कृपया PowerShell मध्ये प्रथम: $env:GEMINI_API_KEY='तुमची_KEY' रन करा.")
else:
    client = genai.Client(api_key=api_key)
    try:
        response = client.interactions.create(
            model="gemini-4-hydrogen",
            input="Hello, analyze USD/INR market structure."
        )
        print("Gemini Response:")
        print(response.output_text)
    except Exception as e:
        print(f"Error: {e}")
