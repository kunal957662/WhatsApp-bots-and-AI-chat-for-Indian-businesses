
import json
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


# ==========================================
# 2. STACK EXCHANGE COLLECTOR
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
            headers={"User-Agent": "VyohmAIContentEngine/1.0"}
        )

        try:
            with urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))

            for item in data.get("items", []):

                collected_questions.append({
                    "question": item["title"],
                    "source": "Stack Overflow",
                    "source_url": item["link"],
                    "score": item["score"],
                    "tags": item.get("tags", []),
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

        except (HTTPError, URLError, TimeoutError) as error:
            print("Stack Exchange API error:", error)

        except (json.JSONDecodeError, KeyError) as error:
            print("Stack Exchange data error:", error)

    return collected_questions


# ==========================================
# 3. HACKER NEWS COLLECTOR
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
            headers={"User-Agent": "VyohmAIContentEngine/1.0"}
        )

        try:
            with urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))

            for item in data.get("hits", []):

                title = item.get("title")

                if not title:
                    continue

                collected_questions.append({
                    "question": title,
                    "source": "Hacker News",
                    "source_url": (
                        "https://news.ycombinator.com/item?id="
                        + item["objectID"]
                    ),
                    "score": item.get("points", 0),
                    "tags": [],
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

        except (HTTPError, URLError, TimeoutError) as error:
            print("Hacker News API error:", error)

        except (json.JSONDecodeError, KeyError) as error:
            print("Hacker News data error:", error)

    return collected_questions


# ==========================================
# 4. REMOVE DUPLICATES
# ==========================================

def remove_duplicates(questions):

    unique_questions = []
    seen_questions = set()

    for question in questions:

        normalized_title = " ".join(
            question["question"].lower().split()
        )

        if normalized_title not in seen_questions:

            seen_questions.add(normalized_title)
            unique_questions.append(question)

    return unique_questions


# ==========================================
# 5. MAIN FUNCTION
# ==========================================

def main():

    # Collect data from both sources
    stack_questions = fetch_stackexchange_questions()

    hacker_questions = fetch_hackernews_questions()

    # Combine collected results
    all_questions = stack_questions + hacker_questions

    # Remove duplicate titles
    unique_questions = remove_duplicates(all_questions)

    duplicates_removed = (
        len(all_questions) - len(unique_questions)
    )

    # ======================================
    # SAVE RESULTS INTO SQLITE DATABASE
    # ======================================

    create_table()

    saved_count = 0
    skipped_count = 0

    for item in unique_questions:

        result = add_question(
            question=item["question"],
            category="Unclassified",
            source=item["source"],
            source_url=item["source_url"]
        )

        if result:
            saved_count += 1
        else:
            skipped_count += 1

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
    print("Duplicates removed:", duplicates_removed)
    print("Unique results:", len(unique_questions))

    print("\n========== DATABASE SAVE SUMMARY ==========")

    print("New records saved:", saved_count)
    print("Already existing records skipped:", skipped_count)

    print("\n========== COLLECTION COMPLETED ==========")


# ==========================================
# 6. RUN THE PROGRAM
# ==========================================

if __name__ == "__main__":
    main()
