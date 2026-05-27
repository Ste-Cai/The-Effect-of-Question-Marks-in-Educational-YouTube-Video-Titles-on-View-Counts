import html
import re
import requests
import pandas as pd
import numpy as np
import isodate
from datetime import datetime, timedelta, timezone
import time


# =========================
# 1. Basic settings
# =========================
API_KEY = " "

SEARCH_QUERIES = [
    "education",
    "learning",
    "teaching",
    "science",
    "history",
    "math",
    "English",
    "physics",
    "chemistry",
    "formula",
    "theory"
]

VIDEO_CATEGORY_ID = "27"      # YouTube Education category
TARGET_SAMPLE_SIZE = 500      # final valid videos wanted
DAYS_BACK = 365               # past 365 days
MIN_DURATION_SECONDS = 60     # remove Shorts / very short videos
CANDIDATE_MULTIPLIER = 10     # collect more candidates before filtering

# =========================
# 2. Time range
# =========================
today = datetime.now(timezone.utc)
start_date = today - timedelta(days=DAYS_BACK)

published_after = start_date.isoformat()
published_before = today.isoformat()

# =========================
# 3. Collect video IDs
# =========================
video_ids = []
seen_ids = set()

for query in SEARCH_QUERIES:
    print(f"Searching query: {query}")

    next_page_token = None

    while len(video_ids) < TARGET_SAMPLE_SIZE * CANDIDATE_MULTIPLIER:
        search_url = "https://www.googleapis.com/youtube/v3/search"

        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "videoCategoryId": VIDEO_CATEGORY_ID,
            "publishedAfter": published_after,
            "publishedBefore": published_before,
            "maxResults": 50,
            "order": "relevance",
            "key": API_KEY
        }

        if next_page_token:
            params["pageToken"] = next_page_token

        response = requests.get(search_url, params=params, timeout=30)
        data = response.json()

        time.sleep(7)

        if "error" in data:
            print("API error:", data["error"])
            break

        for item in data.get("items", []):
            video_id = item["id"]["videoId"]

            # avoid duplicate videos from different search queries
            if video_id not in seen_ids:
                seen_ids.add(video_id)
                video_ids.append(video_id)

        next_page_token = data.get("nextPageToken")

        if not next_page_token:
            break

        time.sleep(0.3)

    if len(video_ids) >= TARGET_SAMPLE_SIZE * CANDIDATE_MULTIPLIER:
        break

print("Candidate video IDs collected:", len(video_ids))

# =========================
# 4. Get video details
# =========================
rows = []

for i in range(0, len(video_ids), 50):
    batch_ids = video_ids[i:i + 50]

    video_url = "https://www.googleapis.com/youtube/v3/videos"

    params = {
        "part": "snippet,statistics,contentDetails",
        "id": ",".join(batch_ids),
        "key": API_KEY
    }

    response = requests.get(video_url, params=params, timeout=30)
    data = response.json()

    if "error" in data:
        print("API error:", data["error"])
        break

    for video in data.get("items", []):
        title = html.unescape(video["snippet"]["title"]).strip()
        channel = video["snippet"]["channelTitle"]
        published_at = video["snippet"]["publishedAt"]

        views = int(video["statistics"].get("viewCount", 0))

        duration_text = video["contentDetails"]["duration"]
        duration_seconds = isodate.parse_duration(duration_text).total_seconds()

        # remove Shorts / very short videos
        if duration_seconds < MIN_DURATION_SECONDS:
            continue

        question_marks_found = re.findall(r"[?？]", title)
        has_question_mark = len(question_marks_found) > 0

        rows.append({
            "title": title,
            "channel": channel,
            "published_at": published_at,
            "duration_seconds": duration_seconds,
            "views": views,
            "has_question_mark": has_question_mark,
            "question_marks_found": "".join(question_marks_found),
            "question_mark_count": len(question_marks_found),
        })

        if len(rows) >= TARGET_SAMPLE_SIZE:
            break

    if len(rows) >= TARGET_SAMPLE_SIZE:
        break

    time.sleep(0.3)

# =========================
# 5. Create dataframe
# =========================
df = pd.DataFrame(rows)

# Add log transformation
df["log_views"] = np.log10(df["views"] + 1)

# Save CSV
df.to_csv("youtube_education_no_shorts.csv", index=False)

# =========================
# 6. Print summary
# =========================
print(df.head())
print(df["has_question_mark"].value_counts())
print("Candidate video IDs collected:", len(video_ids))
print("Videos kept after removing shorts:", len(rows))
print("Final sample size:", len(df))
print("Saved to youtube_education_no_shorts.csv")