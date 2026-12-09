import json
import logging
import os
import signal
import time
from pathlib import Path

from confluent_kafka import Consumer, Producer
from dotenv import load_dotenv

from .config import load_plan_ids, load_thresholds
from .policy import DecisionPolicy

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP") or f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC_IN = os.getenv("TOPIC_TRAFFIC_INDICATORS", "traffic.indicators")
TOPIC_OUT = os.getenv("TOPIC_SIGNAL_COMMANDS", "signal.commands")
GROUP_ID = os.getenv("DECISION_GROUP_ID", "decision-service")
THRESHOLDS = Path(os.getenv("THRESHOLDS_PATH", ROOT / "control" / "config" / "thresholds.yaml"))
SIGNAL_PLANS = Path(os.getenv("SIGNAL_PLANS_PATH", ROOT / "sim" / "config" / "signal_plans.yaml"))

log = logging.getLogger("decision_service")


def main():
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    thresholds = load_thresholds(THRESHOLDS, load_plan_ids(SIGNAL_PLANS))
    policy = DecisionPolicy(thresholds)
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": GROUP_ID,
        "auto.offset.reset": "latest",
        "enable.auto.commit": True,
    })
    producer = Producer({"bootstrap.servers": BOOTSTRAP})

    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    consumer.subscribe([TOPIC_IN])
    log.info(
        "Karar servisi başladı: %s -> %s, metrik=%s, ardışık pencere=%d, min. kontrol aralığı=%d sn",
        TOPIC_IN, TOPIC_OUT, thresholds.metric, thresholds.consecutive_windows,
        thresholds.min_control_interval_ms // 1000,
    )
    try:
        while not stopping:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                log.warning("Kafka hatası: %s", message.error())
                continue
            try:
                command = policy.handle(json.loads(message.value()), int(time.time() * 1000))
            except (ValueError, TypeError) as exc:
                log.warning("Gösterge mesajı atlandı: %s", exc)
                continue
            if command:
                producer.produce(TOPIC_OUT, key=command["junction_id"], value=json.dumps(command))
                producer.poll(0)
                log.info(
                    "%s %s -> %s, plan %s (%s)",
                    command["run_id"], command["junction_id"], command["level"], command["plan_id"], command["reason"],
                )
    finally:
        consumer.close()
        producer.flush(10)
        log.info("Karar servisi durdu")


if __name__ == "__main__":
    main()
