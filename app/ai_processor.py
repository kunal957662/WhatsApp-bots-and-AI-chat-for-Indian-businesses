
import os
import json
import re

from dotenv import load_dotenv
from groq import Groq

from app.database import (
    create_table,
    get_all_questions,
    update_question_ai_data
)


# ==========================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==========================================

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY not found. Check your .env file."
    )

client = Groq(
    api_key=GROQ_API_KEY,
    timeout=60.0,
    max_retries=2
)


# ==========================================
# 2. ALLOWED CATEGORIES
# ==========================================

ALLOWED_CATEGORIES = [
    "Pricing",
    "Setup",
    "Integrations",
    "Customer Support",
    "Features",
    "Other"
]


# ==========================================
# 3. PARSE AI JSON RESPONSE
# ==========================================

def parse_ai_response(ai_response):

    if not ai_response or not ai_response.strip():
        raise ValueError(
            "Groq returned an empty response."
        )

    cleaned_response = ai_response.strip()

    # Remove Markdown code fences
    if cleaned_response.startswith("```"):

        cleaned_response = re.sub(
            r"^```(?:json)?\s*",
            "",
            cleaned_response,
            flags=re.IGNORECASE
        )

        cleaned_response = re.sub(
            r"\s*```$",
            "",
            cleaned_response
        )

    # Parse JSON
    try:

        result = json.loads(cleaned_response)

    except json.JSONDecodeError:

        print("\n========== INVALID GROQ RESPONSE ==========")
        print(repr(ai_response))

        raise ValueError(
            "Groq did not return valid JSON."
        )

    if not isinstance(result, dict):
        raise ValueError(
            "AI response must be a JSON object."
        )

    return result


# ==========================================
# 4. GENERATE AI PROMPT
# ==========================================

def generate_prompt(question_text, source):

    return f"""
You are an AI content research assistant for AI Atlas India.

Your task is to analyze collected content about WhatsApp
Business APIs, chatbots, business automation and AI chat.

CONTENT:
{question_text}

SOURCE:
{source}

Choose exactly ONE category from:

Pricing
Setup
Integrations
Customer Support
Features
Other

Return a valid JSON object with exactly these keys:

{{
    "category": "one allowed category",
    "summary": "A short and clear summary",
    "draft": "A helpful preliminary answer draft"
}}

IMPORTANT RULES:

1. Do not invent facts, prices, policies or technical details.
2. Do not claim that unverified information is confirmed.
3. If the content is an article or discussion rather than a
   direct question, summarize its topic accurately.
4. Mention when information requires verification.
5. Keep the summary concise and informative.
6. Make the draft suitable for human expert review.
7. Use clear, professional English.
8. Return JSON only. Do not include Markdown code fences.
"""


# ==========================================
# 5. PROCESS ONE QUESTION
# ==========================================

def process_question(question_data):

    question_id = question_data["id"]

    question_text = str(
        question_data.get("question", "")
    ).strip()

    source = str(
        question_data.get("source") or "Unknown"
    ).strip()

    if not question_text:
        raise ValueError(
            "Question content is empty."
        )

    print("\nProcessing question ID:", question_id)
    print("Question:", question_text)

    prompt = generate_prompt(
        question_text,
        source
    )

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

    if not response.choices:
        raise ValueError(
            "Groq returned no response choices."
        )

    ai_response = response.choices[0].message.content

    print("\n========== RAW GROQ RESPONSE ==========")
    print(repr(ai_response))

    print("\nFinish reason:")
    print(response.choices[0].finish_reason)

    # ======================================
    # PARSE AI RESPONSE
    # ======================================

    result = parse_ai_response(
        ai_response
    )

    # ======================================
    # VALIDATE AI RESULTS
    # ======================================

    category = result.get("category", "Other")

    if not isinstance(category, str):
        category = "Other"

    category = category.strip()

    if category not in ALLOWED_CATEGORIES:
        category = "Other"

    summary = result.get("summary", "")
    draft = result.get("draft", "")

    if not isinstance(summary, str):
        raise ValueError(
            "AI returned an invalid summary."
        )

    if not isinstance(draft, str):
        raise ValueError(
            "AI returned an invalid draft."
        )

    summary = summary.strip()
    draft = draft.strip()

    if not summary:
        raise ValueError(
            "AI returned an empty summary."
        )

    if not draft:
        raise ValueError(
            "AI returned an empty draft."
        )

    # ======================================
    # SAVE RESULTS TO DATABASE
    # ======================================

    updated = update_question_ai_data(
        question_id=question_id,
        category=category,
        ai_summary=summary,
        ai_draft=draft
    )

    if not updated:
        raise ValueError(
            "Could not save AI results to database."
        )

    # ======================================
    # DISPLAY RESULTS
    # ======================================

    print("\n========== PROCESSING COMPLETED ==========")
    print("Question ID:", question_id)
    print("Category:", category)
    print("Summary:", summary)
    print("Draft:", draft)

    return True


# ==========================================
# 6. PROCESS ALL UNPROCESSED QUESTIONS
# ==========================================

def main():

    create_table()

    questions = get_all_questions()

    if not questions:

        print("No questions found in database.")
        return

    pending_questions = [
        item for item in questions
        if not item.get("ai_processed_at")
    ]

    if not pending_questions:

        print("\nAll questions have already been processed.")
        return

    total = len(pending_questions)

    print("\n======================================")
    print("      VYOHM AI CONTENT ENGINE")
    print("         AI PROCESSING")
    print("======================================")

    print("Total questions:", len(questions))
    print("Unprocessed questions:", total)

    successful_count = 0
    failed_count = 0

    failed_question_ids = []

    # ======================================
    # PROCESS QUESTIONS ONE BY ONE
    # ======================================

    for index, question in enumerate(
        pending_questions,
        start=1
    ):

        print("\n======================================")
        print(f" PROCESSING {index}/{total}")
        print("======================================")

        try:

            process_question(question)

            successful_count += 1

        except Exception as error:

            failed_count += 1

            failed_question_ids.append(
                question["id"]
            )

            print("\n========== PROCESSING FAILED ==========")
            print("Question ID:", question["id"])
            print("Error:", str(error))
            print("Moving to the next question...")

    # ======================================
    # FINAL REPORT
    # ======================================

    print("\n======================================")
    print("       AI PROCESSING SUMMARY")
    print("======================================")

    print("Total unprocessed:", total)
    print("Successfully processed:", successful_count)
    print("Failed:", failed_count)

    if failed_question_ids:

        print("\nFailed question IDs:")

        for question_id in failed_question_ids:
            print("-", question_id)

    print("\n========== BATCH PROCESSING FINISHED ==========")


# ==========================================
# 7. RUN PROGRAM
# ==========================================

if __name__ == "__main__":
    main()
