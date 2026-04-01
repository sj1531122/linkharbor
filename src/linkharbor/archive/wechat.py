from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from linkharbor.config import WechatArticleCredentials


WECHAT_BLOCK_TEXT_MARKERS = (
    "环境异常",
    "完成验证后即可继续访问",
    "去验证",
)
DEFAULT_WECHAT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
)


def is_wechat_article_url(url: str) -> bool:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or parsed.netloc != "mp.weixin.qq.com":
        return False

    return parsed.path == "/s" or parsed.path.startswith("/s/")


def looks_like_wechat_block_page(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    if not all(marker in text for marker in WECHAT_BLOCK_TEXT_MARKERS):
        return False

    return soup.find(id="js_content") is None


def build_wechat_request_headers(credentials: WechatArticleCredentials) -> dict[str, str]:
    return {
        "Cookie": credentials.cookie.strip(),
        "Referer": "https://mp.weixin.qq.com/",
        "User-Agent": credentials.user_agent or DEFAULT_WECHAT_USER_AGENT,
    }
