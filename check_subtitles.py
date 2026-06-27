import json
import sys
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

COURSES = [
    {"name": "Intro to Computer Science (Harvard CS50)", "platform": "edX", "slug": "harvardx/cs50x"},
    {"name": "Java Programming: Solving Problems with Software", "platform": "Coursera", "search": "Java Programming Solving Problems Software Duke"},
    {"name": "Java Programming: Arrays, Lists, and Structured Data", "platform": "Coursera", "search": "Java Programming Arrays Lists Structured Data Duke"},
    {"name": "Object Oriented Programming in Java", "platform": "Coursera", "search": "Object Oriented Programming Java Duke"},
    {"name": "Data Structures and Performance", "platform": "Coursera", "search": "Data Structures Performance Java Duke"},
    {"name": "Java Programming: Principles of Software Design", "platform": "Coursera", "search": "Java Programming Principles Software Design Duke"},
    {"name": "Java Programming: Build a Recommendation System", "platform": "Coursera", "search": "Java Programming Build Recommendation System Duke"},
    {"name": "Programming Languages, Part A", "platform": "Coursera", "search": "Programming Languages Part A University Washington"},
    {"name": "Programming Languages, Part B", "platform": "Coursera", "search": "Programming Languages Part B University Washington"},
    {"name": "Programming Languages, Part C", "platform": "Coursera", "search": "Programming Languages Part C University Washington"},
    {"name": "Calculus 1A: Differentiation", "platform": "MIT xOnline", "url": "https://openlearning.mit.edu/courses-programs/mitx-courses-edx"},
    {"name": "Calculus 1B: Integration", "platform": "MIT xOnline", "url": "https://openlearning.mit.edu/courses-programs/mitx-courses-edx"},
    {"name": "Calculus 1C: Coordinate Systems & Infinite Series", "platform": "MIT xOnline", "url": "https://openlearning.mit.edu/courses-programs/mitx-courses-edx"},
    {"name": "Linear Algebra - Foundations to Frontiers", "platform": "edX", "slug": "utaustinx/ut.5.05x"},
    {"name": "Introduction to Probability and Data", "platform": "Coursera", "search": "Introduction Probability Data Duke"},
    {"name": "Intro to Statistics", "platform": "Udacity", "url": "https://www.udacity.com/course/intro-to-statistics--st101"},
    {"name": "From Nand to Tetris", "platform": "Coursera", "search": "Nand to Tetris Hebrew University"},
    {"name": "From Nand to Tetris II", "platform": "Coursera", "search": "Nand Tetris II Hebrew University"},
    {"name": "CS: Algorithms, Theory, and Machines", "platform": "Coursera", "search": "Algorithms Theory Machines Princeton"},
    {"name": "Algorithms, Part I", "platform": "Coursera", "search": "Algorithms Part I Princeton Sedgewick"},
    {"name": "Algorithms, Part II", "platform": "Coursera", "search": "Algorithms Part II Princeton Sedgewick"},
    {"name": "Software Engineering: Introduction", "platform": "edX", "slug": "ubcx/softeng1x"},
    {"name": "Machine Learning", "platform": "Coursera", "search": "Machine Learning Stanford Andrew Ng"},
    {"name": "Database Management Essentials", "platform": "Coursera", "search": "Database Management Essentials CU Boulder"},
    {"name": "Cryptography I", "platform": "Coursera", "search": "Cryptography I Stanford Dan Boneh"},
    {"name": "Linux Command Line Basics", "platform": "Coursera", "search": "Linux Command Line Basics"},
    {"name": "The Unix Workbench", "platform": "Coursera", "search": "Unix Workbench Johns Hopkins"},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

ZH_TRADITIONAL_CODES = {"zh-TW", "zh-Hant", "zh_TW", "zh_Hant", "Chinese (Traditional)", "Traditional Chinese"}
ZH_SIMPLIFIED_CODES = {"zh-CN", "zh-Hans", "zh_CN", "zh_Hans", "Chinese (Simplified)", "Simplified Chinese", "zh"}


def detect_zh(langs):
    """Detect Traditional/Simplified Chinese from a list of language strings."""
    zh_t = any(any(code.lower() in lang.lower() for code in ["zh-tw", "zh-hant", "traditional"]) for lang in langs)
    zh_s = any(any(code.lower() in lang.lower() for code in ["zh-cn", "zh-hans", "simplified"]) for lang in langs)
    zh_any = any("zh" in lang.lower() or "chinese" in lang.lower() for lang in langs)
    return zh_t, zh_s, zh_any


def check_coursera_api(course):
    """Try Coursera Catalog API for subtitle languages."""
    query = course.get("search", course["name"])
    url = f"https://api.coursera.org/api/courses.v1?q=search&query={quote(query)}&fields=subtitleLanguages,name&limit=5"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return None, f"API status {resp.status_code}"
        data = resp.json()
        elements = data.get("elements", [])
        if not elements:
            return None, "No results from API"
        # Take first result
        elem = elements[0]
        subtitle_langs = elem.get("subtitleLanguages", [])
        zh_t, zh_s, zh_any = detect_zh(subtitle_langs)
        notes = f"Subtitles: {subtitle_langs}" if subtitle_langs else "No subtitle language data"
        if zh_any and not zh_t and not zh_s:
            zh_s = True  # Default ambiguous "zh" to Simplified
        return {"zh_traditional": zh_t or None, "zh_simplified": zh_s or None, "method": "api", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def scrape_coursera(course):
    """Scrape Coursera course page for language info."""
    query = course.get("search", course["name"])
    search_url = f"https://www.coursera.org/search?query={quote(query)}"
    try:
        resp = requests.get(search_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        zh_t = "traditional chinese" in text or "繁體" in text or "zh-tw" in text
        zh_s = "simplified chinese" in text or "简体" in text or "zh-cn" in text
        zh_any = "chinese" in text or "中文" in text
        notes = "Scraped Coursera search page"
        if zh_any and not zh_t and not zh_s:
            zh_s = True
        return {"zh_traditional": zh_t or None, "zh_simplified": zh_s or None, "method": "scrape", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def check_edx_api(course):
    """Try edX courses API."""
    slug = course.get("slug", "")
    if slug:
        url = f"https://courses.edx.org/api/courses/v1/courses/{slug}/"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                course_lang = data.get("language", "")
                # edX doesn't expose subtitle languages directly in basic API
                notes = f"Course language: {course_lang}"
                return {"zh_traditional": None, "zh_simplified": None, "method": "api", "notes": notes + "; edX API doesn't expose subtitle list"}, None
        except Exception as e:
            pass

    # Fall back to search
    search_name = course.get("name", "")
    url = f"https://courses.edx.org/api/courses/v1/courses/?search_term={quote(search_name)}&page_size=5"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return None, f"API status {resp.status_code}"
        data = resp.json()
        results = data.get("results", [])
        notes = f"edX search returned {len(results)} results; subtitle data not in API"
        return {"zh_traditional": None, "zh_simplified": None, "method": "api", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def scrape_edx(course):
    """Scrape edX course page."""
    slug = course.get("slug", "")
    if slug:
        url = f"https://www.edx.org/course/{slug.split('/')[-1]}"
    else:
        query = course.get("name", "")
        url = f"https://www.edx.org/search?q={quote(query)}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        zh_t = "traditional chinese" in text or "繁體" in text or "zh-tw" in text
        zh_s = "simplified chinese" in text or "简体" in text or "zh-cn" in text
        zh_any = "chinese" in text or "中文" in text
        notes = f"Scraped edX page: {url}"
        if zh_any and not zh_t and not zh_s:
            zh_s = True
        return {"zh_traditional": zh_t or None, "zh_simplified": zh_s or None, "method": "scrape", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def scrape_udacity(course):
    """Scrape Udacity course page."""
    url = course.get("url", "https://www.udacity.com")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        zh_t = "traditional chinese" in text or "繁體" in text or "zh-tw" in text
        zh_s = "simplified chinese" in text or "simplified" in text or "zh-cn" in text
        zh_any = "chinese" in text or "中文" in text
        notes = f"Scraped Udacity page: {url}"
        if zh_any and not zh_t and not zh_s:
            zh_s = True
        return {"zh_traditional": zh_t or None, "zh_simplified": zh_s or None, "method": "scrape", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def scrape_mit_xonline(course):
    """Check MIT xOnline / MITx courses (hosted on edX)."""
    name = course["name"]
    # Map to known edX course IDs
    mitx_map = {
        "Calculus 1A: Differentiation": "MITx/18.01.1x",
        "Calculus 1B: Integration": "MITx/18.01.2x",
        "Calculus 1C: Coordinate Systems & Infinite Series": "MITx/18.01.3x",
    }
    edx_slug = mitx_map.get(name)
    if edx_slug:
        url = f"https://www.edx.org/course/{edx_slug.split('/')[-1]}"
    else:
        url = f"https://www.edx.org/search?q={quote(name)}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        zh_t = "traditional chinese" in text or "繁體" in text or "zh-tw" in text
        zh_s = "simplified chinese" in text or "简体" in text or "zh-cn" in text
        zh_any = "chinese" in text or "中文" in text
        notes = f"MIT xOnline (via edX), scraped: {url}"
        if zh_any and not zh_t and not zh_s:
            zh_s = True
        return {"zh_traditional": zh_t or None, "zh_simplified": zh_s or None, "method": "scrape", "notes": notes}, None
    except Exception as e:
        return None, str(e)


def check_course(index, course):
    platform = course["platform"]
    name = course["name"]
    print(f"Checking {index}/{len(COURSES)}: {name} ({platform})...", file=sys.stderr)

    result = {"course": name, "platform": platform, "zh_traditional": None, "zh_simplified": None, "method": None, "notes": ""}
    data, err = None, None

    if platform == "Coursera":
        data, err = check_coursera_api(course)
        if data is None:
            print(f"  API failed ({err}), falling back to scrape...", file=sys.stderr)
            data, err = scrape_coursera(course)
    elif platform == "edX":
        data, err = check_edx_api(course)
        if data is None:
            print(f"  API failed ({err}), falling back to scrape...", file=sys.stderr)
            data, err = scrape_edx(course)
    elif platform == "MIT xOnline":
        data, err = scrape_mit_xonline(course)
    elif platform == "Udacity":
        data, err = scrape_udacity(course)

    if data:
        result.update(data)
        # Normalize: False -> null if we have no evidence either way
        if result["zh_traditional"] is False:
            result["zh_traditional"] = None
        if result["zh_simplified"] is False:
            result["zh_simplified"] = None
    else:
        result["notes"] = f"All methods failed: {err}"

    return result


if __name__ == "__main__":
    output_path = "/Users/maki/Documents/open-source-cs-zh-tw/subtitle-check-result.json"
    results = []

    for i, course in enumerate(COURSES, 1):
        try:
            entry = check_course(i, course)
        except Exception as e:
            entry = {
                "course": course["name"],
                "platform": course["platform"],
                "zh_traditional": None,
                "zh_simplified": None,
                "method": None,
                "notes": f"Unexpected error: {e}",
            }
        results.append(entry)
        time.sleep(0.5)  # polite delay between requests

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\nDone. Results written to {output_path}", file=sys.stderr)

    # Print summary to stdout
    has_zh_t = sum(1 for r in results if r["zh_traditional"])
    has_zh_s = sum(1 for r in results if r["zh_simplified"])
    print(f"Summary: {len(results)} courses checked")
    print(f"  Traditional Chinese subtitles detected: {has_zh_t}")
    print(f"  Simplified Chinese subtitles detected: {has_zh_s}")
