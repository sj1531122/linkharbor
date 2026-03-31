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


class MessageParseError(ValueError):
    pass


def parse_message(xml_text: str) -> ParsedMessage:
    try:
        root = ET.fromstring(xml_text)
        created_at = int(root.findtext("CreateTime", default="0"))
    except (ET.ParseError, ValueError) as exc:
        raise MessageParseError("invalid message payload") from exc

    return ParsedMessage(
        sender_id=root.findtext("FromUserName", default=""),
        message_type=root.findtext("MsgType", default=""),
        content=root.findtext("Content", default=""),
        created_at=created_at,
    )


def extract_urls(text: str) -> list[str]:
    return URL_PATTERN.findall(text)
