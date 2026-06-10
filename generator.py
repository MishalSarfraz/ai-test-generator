import os
import json
import time
from openai import OpenAI
from dotenv import load_dotenv

# Load credentials from .env
load_dotenv()

# Initialize the client pointing to Google's OpenAI-compatible endpoint
client = OpenAI(
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=os.getenv("GEMINI_API_KEY"),
)

# Use the Gemini model defined in .env as the primary target
PRIMARY_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def generate_questions(source_data: dict, question_counts: dict) -> dict:
    """
    Generates questions. Automatically formats either a text payload or a 
    multimodal vision payload depending on whether the source document was scanned.
    
    Includes exponential backoff retries to handle temporary server overloads.
    """
    requested_types = {k: v for k, v in question_counts.items() if v > 0}
    if not requested_types:
        raise ValueError("At least one question type must have a count greater than 0.")

    requirements = "\n".join([f"- {count} {q_type} questions" for q_type, count in requested_types.items()])

    system_instruction = (
        "You are an expert academic assessment creator. Your job is to create highly accurate "
        "and challenging test questions based strictly on the provided source material. "
        "You must respond ONLY with a raw JSON object matching the defined schema. No markdown wrapping, "
        "no conversational text, and no backticks."
    )

    user_prompt_text = f"""
Based strictly on the provided Source Material, generate a test matching the exact specifications below:

Questions to generate:
{requirements}

JSON Output Schema:
Provide a JSON object containing a list named "questions". Each item in "questions" must have:
1. "type": String (Must match exactly one of: "MCQ", "Short Answer", "Fill-in-the-Blanks", "Long Answer", "Numerical")
2. "question": String (The text of the question. For Fill-in-the-Blanks, use "________" to denote the blank space)
3. "options": Array of Strings (Provide exactly 4 logical options ONLY if the type is "MCQ". Keep this list empty [] for all other question types)
4. "answer": String (The correct answer. For MCQs, provide the full correct option text, not just the letter. For others, provide a concise but complete sample answer or correct numerical value)

Source Material is provided below.
"""

    # Construct Content Payload (Text or Multimodal Vision)
    content_list = []
    
    if source_data["type"] == "scanned_pdf":
        content_list.append({
            "type": "text", 
            "text": f"{user_prompt_text}\n[Source Material: You are provided with images of the document pages. Transcribe the handwriting/text from these images and use that context to generate the assessment questions.]"
        })
        for base64_image in source_data["images"]:
            content_list.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            })
    else:
        content_list.append({
            "type": "text",
            "text": f"{user_prompt_text}\nSource Material Text:\n\"\"\"\n{source_data['content']}\n\"\"\""
        })

    last_error = None
    max_attempts = 5  # Increased attempts to handle overloads reliably

    # Try generating with exponential backoff on the primary model
    for attempt in range(max_attempts):
        try:
            response = client.chat.completions.create(
                model=PRIMARY_MODEL,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": content_list}
                ],
                response_format={"type": "json_object"},
                temperature=0.3
            )

            response_text = response.choices[0].message.content.strip()
            parsed_data = json.loads(response_text)
            return parsed_data

        except Exception as e:
            last_error = e
            error_msg = str(e)
            
            # Check for temporary overload or rate limit errors (503 or 429)
            is_temporary_error = any(code in error_msg for code in ["503", "429"]) or "temporarily" in error_msg.lower()
            
            if is_temporary_error and attempt < max_attempts - 1:
                # Exponential backoff: waits 2s, then 4s, then 8s, then 16s
                wait_time = 2 ** (attempt + 1)
                time.sleep(wait_time)
                continue
            else:
                # If it's a structural error (like bad API keys), stop retrying immediately
                break

    # If all attempts fail, raise a clear error message
    raise RuntimeError(
        f"Google Gemini servers are currently experiencing unusually high demand. "
        f"We attempted multiple automatic retries with exponential backoff, but the servers remain "
        f"temporarily unavailable. Please try again in a few moments. Details: {last_error}"
    )