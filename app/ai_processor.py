
import os
import json

from dotenv import load_dotenv
from groq import Groq

from app.database import (
    create_table,
    get_all_questions,
    update_question_ai_data
)


# ==========================================
# 1. LOAD GROQ API KEY
# ==========================================

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")

client = Groq(api_key=api_key)


# ==========================================
# 2. PARSE AI JSON RESPONSE
# ==========================================

def parse_ai_response(ai_response):

    if not ai_response or not ai_response.strip():
        raise ValueError("Groq returned an empty response.")

    cleaned_response = ai_response.strip()

    # Remove Markdown code fences if present
    if cleaned_response.startswith("```"):

        lines = cleaned_response.splitlines()

        if lines[-1].strip().startswith("```"):
            lines = lines[1:-1]
        else:
            lines = lines[1:]

        cleaned_response = "\n".join(lines).strip()

        if cleaned_response.lower().startswith("json"):
            cleaned_response = cleaned_response[4:].strip()

    try:
        result = json.loads(cleaned_response)

    except json.JSONDecodeError as error:

        print("\n========== INVALID GROQ RESPONSE ==========")
        print(repr(ai_response))

        raise ValueError(
            "Groq did not return valid JSON."
        ) from error

    if not isinstance(result, dict):
        raise ValueError("AI response must be a JSON object.")

    return result


# ==========================================
# 3. AI QUESTION PROCESSOR
# ==========================================

def process_question(question_data):

    question_id = question_data["id"]
    question_text = question_data["question"]
    source = question_data["source"]

    print("\nProcessing question ID:", question_id)
    print("Question:", question_text)

    prompt = f"""
You are an AI content research assistant for AI Atlas India.

Analyze the following collected content.

Content title:
{question_text}

Source:
{source}

Choose exactly one category from:
Pricing, Setup, Integrations, Customer Support, Features, Other.

Return a JSON object with exactly these three keys:

{{
    "category": "one category from the list",
    "summary": "A short and clear summary of the topic",
    "draft": "A helpful preliminary answer draft"
}}

Important rules:
- Do not invent facts, prices, policies, or technical details.
- If the title is an article or discussion rather than a question,
  describe its topic without pretending it is a customer question.
- Clearly mention when information needs verification.
- Keep the summary concise.
- The draft must be suitable for human expert review.
- Return valid JSON only.
"""

    # ======================================
    # CALL GROQ API
    # ======================================

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2,
        max_completion_tokens=1200,
        reasoning_effort="low"
    )

    ai_response = response.choices[0].message.content

    print("\n========== RAW GROQ RESPONSE ==========")
    print(repr(ai_response))

    print("\n========== FINISH REASON ==========")
    print(response.choices[0].finish_reason)

    # ======================================
    # PARSE AI RESPONSE
    # ======================================

    result = parse_ai_response(ai_response)

    # ======================================
    # VALIDATE AI DATA
    # ======================================

    allowed_categories = [
        "Pricing",
        "Setup",
        "Integrations",
        "Customer Support",
        "Features",
        "Other"
    ]

    category = result.get("category", "Other")

    if category not in allowed_categories:
        category = "Other"

    summary = result.get("summary", "")
    draft = result.get("draft", "")

    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("AI returned an empty or invalid summary.")

    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("AI returned an empty or invalid draft.")

    # ======================================
    # SAVE AI RESULTS INTO SQLITE
    # ======================================

    update_question_ai_data(
        question_id=question_id,
        category=category,
        ai_summary=summary.strip(),
        ai_draft=draft.strip()
    )

    print("\n========== AI PROCESSING COMPLETED ==========")
    print("Question ID:", question_id)
    print("Category:", category)
    print("Summary:", summary)
    print("Draft:", draft)


# ==========================================
# 4. MAIN FUNCTION - PROCESS ALL RECORDS
# ==========================================

def main():

    # Ensure database tables and columns exist
    create_table()

    # Fetch all database records
    questions = get_all_questions()

    if not questions:
        print("No questions found in database.")
        return

    # Find records not yet processed by AI
    pending_questions = [
        item for item in questions
        if not item.get("ai_processed_at")
    ]

    if not pending_questions:
        print("All records have already been processed.")
        return

    total = len(pending_questions)

    print("\n======================================")
    print(" VYOHM AI CONTENT ENGINE")
    print(" AI PROCESSING STARTED")
    print("======================================")

    print("Total unprocessed records:", total)

    successful_count = 0
    failed_count = 0

    # Process every unprocessed record
    for index, question in enumerate(pending_questions, start=1):

        print("\n======================================")
        print(f" PROCESSING {index}/{total}")
        print("======================================")

        try:

            process_question(question)

            successful_count += 1

        except Exception as error:

            failed_count += 1

            print("\nAI PROCESSING FAILED")
            print("Question ID:", question["id"])
            print("Error:", error)

            print("Moving to the next record...")

    # ======================================
    # FINAL PROCESSING SUMMARY
    # ======================================

    print("\n======================================")
    print(" AI PROCESSING SUMMARY")
    print("======================================")

    print("Total records:", total)
    print("Successfully processed:", successful_count)
    print("Failed records:", failed_count)

    print("\n========== BATCH PROCESSING FINISHED ==========")


# ==========================================
# 5. RUN PROGRAM
# ==========================================

if __name__ == "__main__":
    main()
