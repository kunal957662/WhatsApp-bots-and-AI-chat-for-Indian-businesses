
import os
import json
import re

from dotenv import load_dotenv
from groq import Groq

from app.database import update_question_ai_data

load_dotenv()

GROQ_MODEL = "openai/gpt-oss-20b"

ALLOWED_CATEGORIES = [
    "Pricing",
    "Setup",
    "Integrations",
    "Customer Support",
    "Features",
    "Other"
]


def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Check your .env file or Vercel environment variables."
        )

    return Groq(
        api_key=api_key,
        timeout=60.0,
        max_retries=2
    )


def parse_ai_response(ai_response):
    if not ai_response:
        raise ValueError("Groq returned an empty response.")

    cleaned = ai_response.strip()

    # Remove Markdown code fences if present.
    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # First try parsing the complete response.
    try:
        result = json.loads(cleaned)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # If extra text surrounds the JSON, extract the JSON object.
    match = re.search(r"\{[\s\S]*\}", cleaned)

    if not match:
        raise ValueError(
            "Could not find a JSON object in the Groq response."
        )

    try:
        result = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise ValueError(
            "Groq returned invalid JSON."
        ) from error

    if not isinstance(result, dict):
        raise ValueError("AI response is not a JSON object.")

    return result


def generate_prompt(question_text, source):
    return f"""
You are an AI content research assistant for AI Atlas India.

Analyze this question about WhatsApp Business, chatbots,
AI assistants, business automation or customer support.

QUESTION:
{question_text}

SOURCE:
{source}

Choose exactly one category from:
Pricing
Setup
Integrations
Customer Support
Features
Other

Return a JSON object with these three keys:

{{
  "category": "one allowed category",
  "summary": "A short summary of what the customer wants to know.",
  "draft": "A useful, clear preliminary answer for an Indian business."
}}

Rules:
- Do not invent prices or provider policies.
- If exact pricing is unknown, explain that costs depend on provider,
  features, message volume and setup requirements.
- Do not present estimates as confirmed facts.
- Use simple professional English.
- The draft must be suitable for human expert review.
- Return JSON only.
"""


def process_question(question_data):
    question_id = question_data["id"]

    question_text = str(
        question_data.get("question", "")
    ).strip()

    source = str(
        question_data.get("source") or "Unknown"
    ).strip()

    if not question_text:
        raise ValueError("Question text is empty.")

    client = get_groq_client()

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "user",
                "content": generate_prompt(question_text, source)
            }
        ],
        temperature=0.2,
        max_completion_tokens=4096,
        reasoning_effort="low",
        include_reasoning=False,
        response_format={"type": "json_object"}
    )

    if not response.choices:
        raise ValueError("Groq returned no response choices.")

    message = response.choices[0].message
    ai_response = message.content

    if not ai_response:
        raise ValueError(
            "Groq returned no final text. Check the model response and token budget."
        )

    result = parse_ai_response(ai_response)

    category = result.get("category", "Other")
    summary = result.get("summary", "")
    draft = result.get("draft", "")

    if not isinstance(category, str):
        category = "Other"

    category = category.strip()

    if category not in ALLOWED_CATEGORIES:
        category = "Other"

    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("AI summary is missing.")

    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("AI draft answer is missing.")

    updated = update_question_ai_data(
        question_id=question_id,
        category=category,
        ai_summary=summary.strip(),
        ai_draft=draft.strip()
    )

    if not updated:
        raise ValueError(
            f"Database could not update question ID {question_id}."
        )

    print(f"AI successfully generated for question ID {question_id}.")

    return True


def main():
    from app.database import create_table, get_all_questions

    create_table()

    questions = get_all_questions()

    unprocessed = [
        item for item in questions
        if not item.get("ai_processed_at")
    ]

    print(f"Found {len(unprocessed)} unprocessed questions.")

    successful = 0
    failed = 0

    for question in unprocessed:
        try:
            process_question(question)
            successful += 1

        except Exception as error:
            failed += 1
            print(
                f"Question {question['id']} failed: {type(error).__name__}: {error}"
            )

    print("\nAI PROCESSING REPORT")
    print("Successfully processed:", successful)
    print("Failed:", failed)


if __name__ == "__main__":
    main()
