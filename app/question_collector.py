
import json
import re

from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone

from app.database import create_table, add_question


# ==========================================
# 1. API CONFIGURATION
# ==========================================

STACK_EXCHANGE_API = (
    "https://api.stackexchange.com/2.3/search/advanced"
)

HACKER_NEWS_API = "https://hn.algolia.com/api/v1/search"

SEARCH_QUERIES = [
    "WhatsApp Business API",
    "WhatsApp chatbot"
]

HN_SEARCH_QUERIES = [
    "WhatsApp chatbot",
    "WhatsApp Business API",
    "AI chatbot business"
]

INVALID_TITLES = {
    "n/a",
    "na",
    "none",
    "null",
    "undefined",
    "untitled",
    "no title",
    "no question",
    "unknown",
    "test",
    "deleted",
    "[deleted]",
    "[removed]"
}


# ==========================================
# 2. VALIDATE COLLECTED TITLES
# ==========================================

def is_valid_title(title):

    if not isinstance(title, str):
        return False

    title = title.strip()

    if not title:
        return False

    normalized = " ".join(
        title.lower().split()
    )

    if normalized in INVALID_TITLES:
        return False

    if len(normalized) < 10:
        return False

    if re.fullmatch(r"[\W_]+", title):
        return False

    if normalized.startswith("http://") or normalized.startswith("https://"):
        return False

    return True


# ==========================================
# 3. STACK EXCHANGE COLLECTOR
# ==========================================

def fetch_stackexchange_questions():

    collected_questions = []

    print("\nFetching questions from Stack Exchange...")

    for search_query in SEARCH_QUERIES:

        params = {
            "site": "stackoverflow",
            "q": search_query,
            "sort": "relevance",
            "order": "desc",
            "pagesize": 10
        }

        url = STACK_EXCHANGE_API + "?" + urlencode(params)

        request = Request(
            url,
            headers={
                "User-Agent": "VyohmAIContentEngine/1.0"
            }
        )

        try:

            with urlopen(request, timeout=20) as response:
                data = json.loads(
                    response.read().decode("utf-8")
                )

            for item in data.get("items", []):

                title = item.get("title")

                if not is_valid_title(title):
                    print("Skipped invalid Stack Exchange title:", title)
                    continue

                link = item.get("link")

                if not link:
                    continue

                collected_questions.append({
                    "question": title.strip(),
                    "source": "Stack Overflow",
                    "source_url": link,
                    "score": item.get("score", 0),
                    "tags": item.get("tags", []),
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

        except HTTPError as error:
            print("Stack Exchange HTTP error:", error)

        except (URLError, TimeoutError) as error:
            print("Stack Exchange connection error:", error)

        except (json.JSONDecodeError, KeyError, TypeError) as error:
            print("Stack Exchange data error:", error)

    return collected_questions


# ==========================================
# 4. HACKER NEWS COLLECTOR
# ==========================================

def fetch_hackernews_questions():

    collected_questions = []

    print("\nFetching discussions from Hacker News...")

    for search_query in HN_SEARCH_QUERIES:

        params = {
            "query": search_query,
            "tags": "story",
            "hitsPerPage": 10
        }

        url = HACKER_NEWS_API + "?" + urlencode(params)

        request = Request(
            url,
            headers={
                "User-Agent": "VyohmAIContentEngine/1.0"
            }
        )

        try:

            with urlopen(request, timeout=20) as response:
                data = json.loads(
                    response.read().decode("utf-8")
                )

            for item in data.get("hits", []):

                title = item.get("title")

                if not is_valid_title(title):
                    print("Skipped invalid Hacker News title:", title)
                    continue

                object_id = item.get("objectID")

                if not object_id:
                    continue

                collected_questions.append({
                    "question": title.strip(),
                    "source": "Hacker News",
                    "source_url": (
                        "https://news.ycombinator.com/item?id="
                        + str(object_id)
                    ),
                    "score": item.get("points", 0),
                    "tags": [],
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

        except HTTPError as error:
            print("Hacker News HTTP error:", error)

        except (URLError, TimeoutError) as error:
            print("Hacker News connection error:", error)

        except (json.JSONDecodeError, KeyError, TypeError) as error:
            print("Hacker News data error:", error)

    return collected_questions


# ==========================================
# 5. REMOVE DUPLICATES
# ==========================================

def remove_duplicates(questions):

    unique_questions = []
    seen_questions = set()

    for question in questions:

        title = question.get("question", "")

        if not is_valid_title(title):
            continue

        normalized_title = " ".join(
            title.lower().split()
        )

        if normalized_title not in seen_questions:

            seen_questions.add(normalized_title)
            unique_questions.append(question)

    return unique_questions


# ==========================================
# 6. MAIN FUNCTION
# ==========================================

def main():

    # Collect data from both sources
    stack_questions = fetch_stackexchange_questions()

    hacker_questions = fetch_hackernews_questions()

    # Combine results
    all_questions = stack_questions + hacker_questions

    # Count invalid records
    invalid_count = sum(
        1 for item in all_questions
        if not is_valid_title(item.get("question"))
    )

    # Remove invalid records and duplicates
    valid_questions = [
        item for item in all_questions
        if is_valid_title(item.get("question"))
    ]

    unique_questions = remove_duplicates(
        valid_questions
    )

    duplicates_removed = (
        len(valid_questions) - len(unique_questions)
    )

    # ======================================
    # SAVE RESULTS INTO SQLITE
    # ======================================

    create_table()

    saved_count = 0
    skipped_count = 0

    for item in unique_questions:

        try:

            result = add_question(
                question=item["question"],
                category="Other",
                source=item["source"],
                source_url=item["source_url"]
            )

            if result:
                saved_count += 1
            else:
                skipped_count += 1

        except Exception as error:

            skipped_count += 1

            print(
                "Could not save question:",
                item.get("question"),
                "| Error:",
                error
            )

    # ======================================
    # COLLECTION SUMMARY
    # ======================================

    print("\n======================================")
    print(" VYOHM AI CONTENT ENGINE")
    print(" QUESTION COLLECTION SUMMARY")
    print("======================================")

    print("Stack Exchange:", len(stack_questions))
    print("Hacker News:", len(hacker_questions))
    print("Total collected:", len(all_questions))
    print("Invalid records removed:", invalid_count)
    print("Duplicates removed:", duplicates_removed)
    print("Unique valid results:", len(unique_questions))

    print("\n========== DATABASE SAVE SUMMARY ==========")

    print("New records saved:", saved_count)
    print("Already existing records skipped:", skipped_count)

    print("\n========== COLLECTION COMPLETED ==========")


# ==========================================
# 7. RUN PROGRAM
# ==========================================

if __name__ == "__main__":
    main()
