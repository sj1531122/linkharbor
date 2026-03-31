import logging

from sqlalchemy.orm import Session

from linkharbor.archive.normalize import normalize_url
from linkharbor.models import Capture, Entry, MessageLink, MessageReceipt
from linkharbor.intake.parser import ParsedMessage, extract_urls


logger = logging.getLogger(__name__)


class IntakeService:
    def __init__(self, session: Session, allowed_sender_ids: list[str]):
        self.session = session
        self.allowed_sender_ids = set(allowed_sender_ids)

    def ingest(self, raw_xml: str, parsed: ParsedMessage) -> None:
        if parsed.sender_id not in self.allowed_sender_ids:
            logger.warning(
                "ignored message from unknown sender_id=%s message_type=%s",
                parsed.sender_id,
                parsed.message_type,
            )
            return
        if parsed.message_type != "text":
            return

        receipt = MessageReceipt(
            sender_id=parsed.sender_id,
            message_type=parsed.message_type,
            content=parsed.content,
            raw_xml=raw_xml,
        )
        self.session.add(receipt)
        self.session.flush()

        for link in self.ingest_urls(extract_urls(parsed.content), receipt.id):
            self.session.add(link)

        self.session.commit()

    def ingest_urls(self, urls: list[str], receipt_id: int | None = None) -> list[MessageLink]:
        links: list[MessageLink] = []

        for url in urls:
            normalized = normalize_url(url)
            entry = self.session.query(Entry).filter_by(normalized_url=normalized).one_or_none()

            if entry is None:
                entry = Entry(
                    original_url=url,
                    normalized_url=normalized,
                    status="pending",
                )
                self.session.add(entry)
                self.session.flush()

            link = MessageLink(
                receipt_id=receipt_id,
                entry_id=entry.id,
                url=url,
            )
            links.append(link)

            has_capture = (
                self.session.query(Capture)
                .filter(Capture.entry_id == entry.id)
                .filter(Capture.status.in_(["pending", "running", "success", "partial_success"]))
                .first()
            )
            if has_capture is None:
                self.session.add(
                    Capture(
                        entry_id=entry.id,
                        status="pending",
                    )
                )

        self.session.flush()
        return links
