from sqlalchemy.orm import Session

from linkharbor.models import Capture, Entry, MessageLink, MessageReceipt
from linkharbor.intake.parser import ParsedMessage, extract_urls


class IntakeService:
    def __init__(self, session: Session, allowed_sender_ids: list[str]):
        self.session = session
        self.allowed_sender_ids = set(allowed_sender_ids)

    def ingest(self, raw_xml: str, parsed: ParsedMessage) -> None:
        if parsed.sender_id not in self.allowed_sender_ids:
            return

        receipt = MessageReceipt(
            sender_id=parsed.sender_id,
            message_type=parsed.message_type,
            content=parsed.content,
            raw_xml=raw_xml,
        )
        self.session.add(receipt)
        self.session.flush()

        for url in extract_urls(parsed.content):
            entry = Entry(
                original_url=url,
                normalized_url=url,
                status="pending",
            )
            self.session.add(entry)
            self.session.flush()

            self.session.add(
                MessageLink(
                    receipt_id=receipt.id,
                    entry_id=entry.id,
                    url=url,
                )
            )
            self.session.add(
                Capture(
                    entry_id=entry.id,
                    status="pending",
                )
            )

        self.session.commit()
