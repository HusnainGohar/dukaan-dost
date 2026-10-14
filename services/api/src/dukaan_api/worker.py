import argparse
import logging
import re
import time
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from sqlalchemy import Engine, exists, func, select, update
from sqlalchemy.orm import Session, aliased

from dukaan_api.config import Settings
from dukaan_api.db import make_engine
from dukaan_api.delivery import DeliveryFailure, WhatsAppSender
from dukaan_api.models import (
    Conversation,
    Customer,
    DeliveryEvent,
    Message,
    WhatsAppJob,
    WorkerLease,
)
from dukaan_api.whatsapp import reconcile_delivery

logger = logging.getLogger("dukaan_api.worker")
TERMINAL = ("accepted", "cancelled")


class Sender(Protocol):
    def send(self, phone_id: str, recipient: str, body: str) -> str: ...


def write_lock(db: Session) -> None:
    if db.bind.dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")


class Worker:
    """One global leased worker serializes conversations across process restarts."""

    def __init__(self, config: Settings, engine: Engine, sender: Sender | None = None):
        self.config = config
        self.engine = engine
        self.sender = sender if sender is not None else WhatsAppSender(config)
        self.owner = str(uuid4())

    def _owns(self, db: Session, now: int) -> bool:
        return (
            db.scalar(
                select(WorkerLease.id).where(
                    WorkerLease.id == "whatsapp",
                    WorkerLease.owner == self.owner,
                    WorkerLease.expires_at > now,
                )
            )
            is not None
        )

    def run_once(self, now: int | None = None) -> bool:
        timestamp = int(time.time()) if now is None else now
        with Session(self.engine) as db, db.begin():
            acquired = db.execute(
                update(WorkerLease)
                .where(WorkerLease.id == "whatsapp", WorkerLease.expires_at <= timestamp)
                .values(owner=self.owner, expires_at=timestamp + 180)
            ).rowcount
        if not acquired:
            return False
        try:
            self._recover(timestamp)
            return self._process(timestamp)
        finally:
            with Session(self.engine) as db, db.begin():
                db.execute(
                    update(WorkerLease)
                    .where(WorkerLease.id == "whatsapp", WorkerLease.owner == self.owner)
                    .values(owner="", expires_at=0)
                )

    def _recover(self, now: int) -> None:
        with Session(self.engine) as db, db.begin():
            # Only the lease owner reaches here: no other valid worker can be sending.
            rows = db.scalars(
                select(WhatsAppJob).where(WhatsAppJob.state.in_(["processing", "sending"]))
            ).all()
            for job in rows:
                if job.state == "sending":
                    job.state = "uncertain"
                    job.error_code = "WORKER_INTERRUPTED_DURING_SEND"
                    conversation = db.get(Conversation, job.conversation_id)
                    conversation.mode = "human"
                    conversation.state = "human_mode"
                else:
                    job.state = "pending"
                    job.error_code = "WORKER_INTERRUPTED_BEFORE_REPLY"
                job.updated_at = now
                logger.warning("job_recovered job_id=%s state=%s", job.id, job.state)
            positive = aliased(DeliveryEvent)
            failed_deliveries = db.scalars(
                select(WhatsAppJob)
                .join(Message, Message.id == WhatsAppJob.outbound_message_id)
                .join(Conversation, Conversation.id == WhatsAppJob.conversation_id)
                .join(Customer, Customer.id == Conversation.customer_id)
                .where(
                    WhatsAppJob.state == "accepted",
                    exists(
                        select(DeliveryEvent.id).where(
                            DeliveryEvent.store_id == WhatsAppJob.store_id,
                            DeliveryEvent.provider_message_id == Message.provider_message_id,
                            DeliveryEvent.phone_number_id == WhatsAppJob.phone_number_id,
                            DeliveryEvent.recipient == Customer.channel_identity,
                            DeliveryEvent.status == "failed",
                        )
                    ),
                    ~exists(
                        select(positive.id).where(
                            positive.store_id == WhatsAppJob.store_id,
                            positive.provider_message_id == Message.provider_message_id,
                            positive.phone_number_id == WhatsAppJob.phone_number_id,
                            positive.recipient == Customer.channel_identity,
                            positive.status.in_(["delivered", "read"]),
                        )
                    ),
                )
                .order_by(WhatsAppJob.id)
                .limit(100)
            ).all()
            for job in failed_deliveries:
                reconcile_delivery(db, job)

    def _process(self, now: int) -> bool:
        with Session(self.engine) as db, db.begin():
            earlier = aliased(WhatsAppJob)
            job = db.scalar(
                select(WhatsAppJob)
                .join(Conversation, Conversation.id == WhatsAppJob.conversation_id)
                .where(
                    WhatsAppJob.state.in_(["pending", "ready"]),
                    WhatsAppJob.available_at <= now,
                    Conversation.mode == "bot",
                    ~exists(
                        select(earlier.id).where(
                            earlier.conversation_id == WhatsAppJob.conversation_id,
                            earlier.id < WhatsAppJob.id,
                            earlier.state.not_in(TERMINAL),
                        )
                    ),
                )
                .order_by(WhatsAppJob.id)
                .limit(1)
            )
            if job is None:
                return False
            job_id = job.id
            if job.phone_number_id != self.config.whatsapp_phone_number_id:
                self._block(db, job, "WHATSAPP_NUMBER_MISMATCH", now)
                return True
            if self.config.whatsapp_reply_mode != "basic":
                self._block(db, job, "AI_INTEGRATION_NOT_VERIFIED", now)
                return True
            if job.outbound_message_id is None:
                reply = Message(
                    id=str(uuid4()),
                    store_id=job.store_id,
                    conversation_id=job.conversation_id,
                    channel="whatsapp",
                    direction="outbound",
                    message_type="text",
                    text=self.config.whatsapp_basic_reply,
                    reply_to_message_id=job.inbound_message_id,
                )
                db.add(reply)
                db.flush()
                job.outbound_message_id = reply.id
            job.state = "sending"
            job.attempts += 1
            job.updated_at = now

        # Persist sending intent first. A crash/unknown send result must not trigger a resend.
        with Session(self.engine) as db, db.begin():
            write_lock(db)
            job = db.get(WhatsAppJob, job_id)
            conversation = db.scalar(
                select(Conversation).where(Conversation.id == job.conversation_id).with_for_update()
            )
            db.refresh(job)
            if not self._owns(db, int(time.time())):
                return True
            if conversation.mode != "bot":
                job.state = "cancelled"
                job.error_code = "HUMAN_MODE"
                return True
            last_inbound = db.scalar(
                select(func.max(Message.received_at)).where(
                    Message.conversation_id == job.conversation_id, Message.direction == "inbound"
                )
            )
            if last_inbound is None:
                self._block(db, job, "INBOUND_CONTEXT_MISSING", now)
                return True
            received = (
                last_inbound.replace(tzinfo=UTC) if last_inbound.tzinfo is None else last_inbound
            )
            if max(now, int(time.time())) >= int(received.timestamp()) + 24 * 3600:
                self._block(db, job, "APPROVED_TEMPLATE_REQUIRED", now)
                return True
            customer = db.get(Customer, conversation.customer_id)
            reply = db.get(Message, job.outbound_message_id)
            try:
                provider_id = self.sender.send(
                    job.phone_number_id, customer.channel_identity, reply.text
                )
            except DeliveryFailure as failure:
                job.error_code = failure.code
                job.updated_at = now
                if failure.uncertain:
                    job.state = "uncertain"
                    conversation.mode = "human"
                    conversation.state = "human_mode"
                elif failure.retryable and job.attempts < self.config.worker_max_attempts:
                    job.state = "ready"
                    job.available_at = now + min(300, 5 * 2 ** (job.attempts - 1))
                else:
                    self._block(db, job, failure.code, now, state="failed")
                logger.warning(
                    "delivery_failure job_id=%s code=%s state=%s", job.id, failure.code, job.state
                )
            else:
                reply.provider_message_id = provider_id
                reply.received_at = datetime.fromtimestamp(now, UTC)
                job.state = "accepted"
                job.error_code = None
                job.updated_at = now
                db.flush()
                reconcile_delivery(db, job)
                logger.info("delivery_accepted job_id=%s", job.id)
        return True

    @staticmethod
    def _block(db: Session, job: WhatsAppJob, code: str, now: int, state: str = "blocked"):
        job.state = state
        job.error_code = code
        job.updated_at = now
        conversation = db.get(Conversation, job.conversation_id)
        conversation.mode = "human"
        conversation.state = "human_mode"
        logger.warning("job_blocked job_id=%s code=%s", job.id, code)


def main() -> None:
    parser = argparse.ArgumentParser(description="Process durable WhatsApp connection-test replies")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    config = Settings()
    if not config.whatsapp_enabled:
        parser.error(
            "Configure WHATSAPP_ENABLED and the verified sender before starting the worker"
        )
    if config.whatsapp_reply_mode != "basic":
        parser.error(
            "AI mode is blocked until basic real messaging and agent integration are verified"
        )
    if not config.whatsapp_access_token.get_secret_value():
        parser.error("WHATSAPP_ACCESS_TOKEN is missing")
    if not re.fullmatch(r"v\d{1,3}\.\d{1,2}", config.whatsapp_graph_api_version):
        parser.error("WHATSAPP_GRAPH_API_VERSION must be an explicit supported version")
    engine = make_engine(config.database_url)
    worker = Worker(config, engine)
    try:
        while True:
            worked = worker.run_once()
            if args.once:
                break
            if not worked:
                time.sleep(1)
    except KeyboardInterrupt:
        logger.info("worker_stopped")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
