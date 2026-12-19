from sqlalchemy import Connection, inspect, text

from .models import Base
from .models.TelegramMessageModel import hash_message


def prepare_schema(connection: Connection) -> None:
    connection.exec_driver_sql(
        "SELECT pg_advisory_xact_lock(hashtextextended('side_job_userbot.prepare_schema', 0))"
    )
    Base.metadata.create_all(connection)
    inspector = inspect(connection)

    message_columns = {column["name"] for column in inspector.get_columns("telegram_messages")}
    if "topic_id" not in message_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_messages ADD COLUMN topic_id BIGINT")

    if "text_hash" not in message_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_messages ADD COLUMN text_hash BYTEA")
        rows = connection.exec_driver_sql("SELECT chat_id, message_id, text FROM telegram_messages")
        for batch in rows.partitions(500):
            connection.execute(
                text("UPDATE telegram_messages SET text_hash = :digest "
                     "WHERE chat_id = :chat AND message_id = :msg"),
                [dict(chat=chat, msg=msg, digest=hash_message(body)) for chat, msg, body in batch],
            )
        connection.exec_driver_sql("ALTER TABLE telegram_messages ALTER COLUMN text_hash SET NOT NULL")
        connection.exec_driver_sql(
            "CREATE INDEX ix_telegram_messages_text_hash ON telegram_messages (text_hash)"
        )

    source_columns = {column["name"] for column in inspector.get_columns("telegram_sources")}
    if "is_accessible" not in source_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_sources ADD COLUMN is_accessible BOOLEAN")
    if "access_checked_at" not in source_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_sources ADD COLUMN access_checked_at TIMESTAMPTZ")
    if "name" not in source_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_sources ADD COLUMN name TEXT")
    if "image_url" not in source_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_sources ADD COLUMN image_url TEXT")
    if "channel_type" not in source_columns:
        connection.exec_driver_sql("ALTER TABLE telegram_sources ADD COLUMN channel_type TEXT")

    checks = inspector.get_check_constraints("telegram_messages")
    if not any(check["name"] == "ck_telegram_messages_sender_id" for check in checks):
        connection.exec_driver_sql(
            """
            ALTER TABLE telegram_messages ADD CONSTRAINT ck_telegram_messages_sender_id
            CHECK (sender_id IS NOT NULL AND sender_id > 0) NOT VALID
            """
        )

    foreign_keys = inspector.get_foreign_keys("telegram_messages")
    if not any(key["referred_table"] == "telegram_sources" for key in foreign_keys):
        connection.exec_driver_sql(
            "ALTER TABLE telegram_messages ADD CONSTRAINT fk_message_source "
            "FOREIGN KEY (chat_id) REFERENCES telegram_sources (chat_id) NOT VALID"
        )
    if not any(key["name"] == "fk_telegram_messages_sender_id" for key in foreign_keys):
        connection.exec_driver_sql(
            """
            ALTER TABLE telegram_messages ADD CONSTRAINT fk_telegram_messages_sender_id
            FOREIGN KEY (sender_id) REFERENCES telegram_contacts (id) NOT VALID
            """
        )
