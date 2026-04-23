from concurrent.futures import ThreadPoolExecutor

from earthquake.models import Channel, OutboxRecord, OutboxStatus
from earthquake.repositories import InMemoryOutboxRepository, notification_id_for


def make_record(version: int = 1, status: OutboxStatus = OutboxStatus.ENQUEUED) -> OutboxRecord:
    return OutboxRecord(
        notification_id=notification_id_for("alert-1", version, "device-1"),
        alert_id="alert-1",
        version=version,
        device_id="device-1",
        channel=Channel.FCM,
        status=status,
    )


def test_notification_id_is_deterministic_sha256():
    first = notification_id_for("alert-1", 1, "device-1")
    second = notification_id_for("alert-1", 1, "device-1")

    assert first == second
    assert len(first) == 64
    assert first != notification_id_for("alert-1", 2, "device-1")


def test_duplicate_enqueue_creates_one_record():
    repo = InMemoryOutboxRepository()
    record = make_record()

    first = repo.enqueue(record)
    second = repo.enqueue(record)

    assert first.enqueued is True
    assert second.enqueued is False
    assert second.deduped is True
    assert repo.list_records() == [record]


def test_terminal_record_is_not_re_enqueued():
    repo = InMemoryOutboxRepository()
    terminal = make_record(status=OutboxStatus.ATTEMPTED)
    repo.upsert(terminal)

    result = repo.enqueue(make_record(status=OutboxStatus.ENQUEUED))

    assert result.enqueued is False
    assert result.deduped is True
    assert repo.get(terminal.notification_id).status == OutboxStatus.ATTEMPTED


def test_cancel_non_terminal_older_versions():
    repo = InMemoryOutboxRepository()
    old = make_record(version=1)
    terminal = OutboxRecord(
        notification_id=notification_id_for("alert-1", 1, "device-2"),
        alert_id="alert-1",
        version=1,
        device_id="device-2",
        channel=Channel.FCM,
        status=OutboxStatus.FAILED,
    )
    current = make_record(version=2)
    repo.upsert(old)
    repo.upsert(terminal)
    repo.upsert(current)

    cancelled = repo.cancel_non_terminal_older_versions("alert-1", latest_version=2)

    assert cancelled == [old.notification_id]
    assert repo.get(old.notification_id).status == OutboxStatus.CANCELLED_SUPERSEDED
    assert repo.get(terminal.notification_id).status == OutboxStatus.FAILED
    assert repo.get(current.notification_id).status == OutboxStatus.ENQUEUED


def test_concurrent_duplicate_enqueue_creates_one_record():
    repo = InMemoryOutboxRepository()
    record = make_record()

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _: repo.enqueue(record), range(50)))

    assert sum(result.enqueued for result in results) == 1
    assert len(repo.list_records()) == 1
