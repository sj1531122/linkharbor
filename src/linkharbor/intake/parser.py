import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass


URL_PATTERN = re.compile(r"https?://[^\s<>\]]+")


@dataclass(slots=True)
class ParsedMessage:
    sender_id: str
    message_type: str
    content: str
    created_at: int


def parse_message(xml_text: str) -> ParsedMessage:
    root = ET.fromstring(xml_text)
    return ParsedMessage(
        sender_id=root.findtext("FromUserName", default=""),
        message_type=root.findtext("MsgType", default=""),
        content=root.findtext("Content", default=""),
        created_at=int(root.findtext("CreateTime", default="0")),
    )


def extract_urls(text: str) -> list[str]:
    return URL_PATTERN.findall(text)
