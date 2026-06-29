#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
轻量联网搜索与网页摘录。
使用标准库优先访问百度搜索，失败时回退 DuckDuckGo Lite，并可抓取少量网页正文。
"""

import html
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser


SEARCH_KEYWORDS = [
    "搜索",
    "查一下",
    "查查",
    "联网",
    "最新",
    "新闻",
    "目前",
    "实时",
    "天气",
    "价格",
    "汇率",
    "股价",
    "比赛",
    "上映",
    "发布",
    "官网",
    "网页",
    "网址",
    "网站",
    "链接",
    "资料",
    "抓取",
]

REALTIME_TOPIC_KEYWORDS = [
    "天气",
    "新闻",
    "价格",
    "汇率",
    "股价",
    "比赛",
    "上映",
    "发布",
    "政策",
    "公告",
    "热搜",
    "实时",
]

LOCAL_TIME_PATTERNS = [
    r"(现在|当前|本机|电脑|北京时间)?\s*(几点|几时)",
    r"(今天|现在|当前)?\s*(几号|星期几|周几|日期)",
    r"(当前|现在|本机|电脑|北京时间)?\s*时间",
]

URL_PATTERN = re.compile(r"https?://[^\s<>()\"'，。？！；、]+", re.IGNORECASE)
MAX_DIRECT_FETCH_URLS = 2
MAX_FETCHED_SEARCH_PAGES = 1
MAX_PAGE_EXCERPT_CHARS = 900
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
}


class DuckDuckGoLiteParser(HTMLParser):
    """解析 DuckDuckGo Lite 搜索结果"""

    def __init__(self):
        super().__init__()
        self.results = []
        self._capture_title = False
        self._capture_snippet = False
        self._current_title = ""
        self._current_href = ""
        self._current_snippet = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        class_name = attrs.get("class", "")
        if tag == "a" and "result-link" in class_name:
            self._capture_title = True
            self._current_title = ""
            self._current_href = self.clean_url(attrs.get("href", ""))
        elif tag in ("td", "span", "div") and "result-snippet" in class_name:
            self._capture_snippet = True
            self._current_snippet = ""

    def handle_data(self, data):
        if self._capture_title:
            self._current_title += data
        elif self._capture_snippet:
            self._current_snippet += data

    def handle_endtag(self, tag):
        if tag == "a" and self._capture_title:
            self._capture_title = False
            self.add_result_if_ready()
        elif tag in ("td", "span", "div") and self._capture_snippet:
            self._capture_snippet = False
            if self.results:
                self.results[-1]["snippet"] = normalize_text(self._current_snippet)

    def add_result_if_ready(self):
        title = normalize_text(self._current_title)
        if title:
            self.results.append({
                "title": title,
                "url": self._current_href,
                "snippet": "",
                "source": "DuckDuckGo",
            })

    def clean_url(self, url):
        if not url:
            return ""
        parsed = urllib.parse.urlparse(url)
        query = urllib.parse.parse_qs(parsed.query)
        if "uddg" in query:
            return query["uddg"][0]
        return url


class BaiduSearchParser(HTMLParser):
    """尽量解析百度搜索结果；百度页面变动较多，解析失败时会自动回退"""

    def __init__(self):
        super().__init__()
        self.results = []
        self._h3_depth = 0
        self._capture_title = False
        self._current_title = ""
        self._current_href = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        class_name = attrs.get("class", "")
        if tag == "h3" and ("t" in class_name.split() or "c-title" in class_name):
            self._h3_depth += 1
            return

        if self._h3_depth and tag == "a":
            self._capture_title = True
            self._current_title = ""
            self._current_href = self.clean_url(attrs.get("href", ""))

    def handle_data(self, data):
        if self._capture_title:
            self._current_title += data

    def handle_endtag(self, tag):
        if tag == "a" and self._capture_title:
            self._capture_title = False
            self.add_result_if_ready()
        elif tag == "h3" and self._h3_depth:
            self._h3_depth -= 1

    def add_result_if_ready(self):
        title = normalize_text(self._current_title)
        if title and self._current_href and not self.is_duplicate(self._current_href):
            self.results.append({
                "title": title,
                "url": self._current_href,
                "snippet": "",
                "source": "百度",
            })

    def clean_url(self, url):
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return "https://www.baidu.com" + url
        return url

    def is_duplicate(self, url):
        return any(result.get("url") == url for result in self.results)


class WebPageTextParser(HTMLParser):
    """从普通 HTML 页面里提取适合塞进 Prompt 的正文摘录"""

    CAPTURE_TAGS = {"title", "h1", "h2", "h3", "p", "li"}
    SKIP_TAGS = {"script", "style", "noscript", "svg", "canvas", "iframe"}

    def __init__(self):
        super().__init__()
        self.title = ""
        self.parts = []
        self._capture_tag = ""
        self._capture_text = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return

        attrs = dict(attrs)
        if tag == "meta":
            name = attrs.get("name", "").lower()
            prop = attrs.get("property", "").lower()
            if name == "description" or prop == "og:description":
                self.add_part(attrs.get("content", ""))
            return

        if not self._capture_tag and tag in self.CAPTURE_TAGS:
            self._capture_tag = tag
            self._capture_text = []

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._capture_tag:
            self._capture_text.append(data)

    def handle_endtag(self, tag):
        if tag in self.SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
            return
        if tag == self._capture_tag:
            text = normalize_text(" ".join(self._capture_text))
            if tag == "title" and text and not self.title:
                self.title = text
            self.add_part(text)
            self._capture_tag = ""
            self._capture_text = []

    def add_part(self, text):
        text = normalize_text(text)
        if len(text) < 12:
            return
        if text not in self.parts:
            self.parts.append(text)

    def get_excerpt(self, max_chars=MAX_PAGE_EXCERPT_CHARS):
        return clip_text("\n".join(self.parts), max_chars)


CAPABILITY_KEYWORDS = [
    "能不能联网",
    "可以联网",
    "会联网",
    "能联网",
    "联网吗",
    "能上网",
    "可以上网",
    "会上网",
    "联网功能",
    "联网能力",
]


def is_capability_question(text):
    """判断用户是否在问桌宠/程序本身能不能联网，而不是要查实时信息"""
    normalized = str(text or "").strip()
    if not normalized:
        return False
    return any(keyword in normalized for keyword in CAPABILITY_KEYWORDS)


def extract_urls(text):
    """提取用户消息里的 http/https 链接"""
    return [match.group(0).rstrip(".,!?;:") for match in URL_PATTERN.finditer(str(text or ""))]


def is_local_time_question(text):
    """本机时间/日期问题不需要联网搜索"""
    normalized = str(text or "").strip()
    if not normalized:
        return False
    if any(keyword in normalized for keyword in REALTIME_TOPIC_KEYWORDS):
        return False
    return any(re.search(pattern, normalized) for pattern in LOCAL_TIME_PATTERNS)


def should_search_web(text):
    """粗略判断一条用户消息是否需要联网搜索"""
    normalized = str(text or "").strip()
    if not normalized:
        return False
    if is_capability_question(normalized):
        return False
    if extract_urls(normalized):
        return True
    if is_local_time_question(normalized):
        return False
    if any(keyword in normalized for keyword in SEARCH_KEYWORDS):
        return True
    return bool(re.search(r"(20\d{2}|19\d{2}).*(最新|现在|今天|目前|新闻|价格|政策)", normalized))


def search_web(query, max_results=3, timeout=8):
    """优先百度搜索，失败时回退 DuckDuckGo Lite"""
    results = search_baidu(query, max_results=max_results, timeout=min(timeout, 3))
    if results:
        return results
    return search_duckduckgo(query, max_results=max_results, timeout=timeout)


def search_baidu(query, max_results=3, timeout=8):
    """返回百度搜索结果列表；失败时返回空列表"""
    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return []

    url = "https://www.baidu.com/s?" + urllib.parse.urlencode({"wd": cleaned_query})
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            body = response.read(260000).decode(charset, errors="replace")
    except Exception:
        return []

    if is_baidu_verification_page(body):
        return []

    parser = BaiduSearchParser()
    parser.feed(body)
    return parser.results[:max_results]


def search_duckduckgo(query, max_results=3, timeout=8):
    """返回 DuckDuckGo Lite 搜索结果列表；失败时返回空列表"""
    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return []

    url = "https://duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": cleaned_query})
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except Exception:
        return []

    parser = DuckDuckGoLiteParser()
    parser.feed(body)
    return parser.results[:max_results]


def fetch_url_excerpt(url, timeout=5, max_bytes=220000, max_chars=MAX_PAGE_EXCERPT_CHARS):
    """抓取一个网页的标题和正文摘录；失败时返回 None"""
    cleaned_url = str(url or "").strip()
    if not cleaned_url:
        return None

    parsed = urllib.parse.urlparse(cleaned_url)
    if parsed.scheme not in ("http", "https"):
        return None

    request = urllib.request.Request(
        cleaned_url,
        headers=REQUEST_HEADERS,
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            if content_type and not is_readable_content_type(content_type):
                return None
            raw_body = response.read(max_bytes)
            charset = response.headers.get_content_charset() or "utf-8"
    except Exception:
        return None

    try:
        body = raw_body.decode(charset, errors="replace")
    except LookupError:
        body = raw_body.decode("utf-8", errors="replace")

    body_looks_like_html = "<html" in body[:500].lower() or "<!doctype html" in body[:500].lower()
    if "html" not in content_type.lower() and not body_looks_like_html:
        excerpt = clip_text(normalize_text(body), max_chars)
        return {"url": cleaned_url, "title": "", "excerpt": excerpt} if excerpt else None

    parser = WebPageTextParser()
    try:
        parser.feed(body)
    except Exception:
        return None

    excerpt = parser.get_excerpt(max_chars)
    if not excerpt:
        return None
    return {
        "url": cleaned_url,
        "title": parser.title,
        "excerpt": excerpt,
    }


def enrich_results_with_pages(results, max_pages=MAX_FETCHED_SEARCH_PAGES, timeout=5):
    """给搜索结果补充少量网页正文，避免 AI 只看到搜索摘要"""
    enriched = []
    fetched_count = 0
    for result in results:
        item = dict(result)
        url = item.get("url", "")
        if url and fetched_count < max_pages:
            page = fetch_url_excerpt(url, timeout=timeout)
            if page:
                item["page_title"] = page.get("title", "")
                item["page_excerpt"] = page.get("excerpt", "")
                fetched_count += 1
        enriched.append(item)
    return enriched


def build_web_context(query, max_results=3):
    """构造给 AI 的联网资料块，包括直接 URL 抓取和搜索结果正文摘录"""
    direct_pages = [
        page for page in (
            fetch_url_excerpt(url, timeout=4)
            for url in extract_urls(query)[:MAX_DIRECT_FETCH_URLS]
        )
        if page
    ]

    results = []
    if not extract_urls(query):
        results = search_web(query, max_results=max_results, timeout=6)
        results = enrich_results_with_pages(results, timeout=4)

    return format_search_results(query, results, direct_pages)


def format_search_results(query, results, direct_pages=None):
    direct_pages = direct_pages or []
    if not results:
        if not direct_pages:
            return ""

    lines = [f"【联网搜索结果】用户问题：{query}"]
    if direct_pages:
        lines.append("直接网页抓取：")
        for index, page in enumerate(direct_pages, 1):
            title = page.get("title") or page.get("url", "")
            lines.append(format_page_block(index, title, page.get("url", ""), page.get("excerpt", "")))

    if results:
        lines.append("搜索结果：")
    for index, result in enumerate(results, 1):
        title = result.get("title", "")
        snippet = result.get("snippet", "")
        url = result.get("url", "")
        source = result.get("source", "")
        line = f"{index}. {title}"
        if snippet:
            line += f"：{snippet}"
        if source:
            line += f"\n   搜索源：{source}"
        if url:
            line += f"\n   来源：{url}"
        page_excerpt = result.get("page_excerpt", "")
        if page_excerpt:
            line += f"\n   网页摘录：{page_excerpt}"
        lines.append(line)

    return "\n".join(lines)


def format_page_block(index, title, url, excerpt):
    line = f"{index}. {title}"
    if url:
        line += f"\n   来源：{url}"
    if excerpt:
        line += f"\n   网页摘录：{excerpt}"
    return line


def is_readable_content_type(content_type):
    lowered = content_type.lower()
    return (
        "text/html" in lowered
        or "application/xhtml+xml" in lowered
        or "text/plain" in lowered
    )


def is_baidu_verification_page(body):
    return "百度安全验证" in body or "wappass.baidu.com" in body or "verify" in body[:3000].lower()


def clip_text(text, max_chars):
    normalized = normalize_text(text)
    if len(normalized) <= max_chars:
        return normalized
    return normalized[:max_chars].rstrip() + "..."


def normalize_text(text):
    return " ".join(html.unescape(str(text or "")).split())
