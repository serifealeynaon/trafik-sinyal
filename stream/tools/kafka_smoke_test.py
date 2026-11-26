import json
import os
import sys
import time
import uuid
from pathlib import Path

from confluent_kafka import Consumer, Producer
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

BOOTSTRAP = f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC = os.getenv("TOPIC_TRAFFIC_RAW", "traffic.raw")


def main() -> int:
    test_id = str(uuid.uuid4())
    now_ms = int(time.time() * 1000)
    message = {
        "run_id": f"smoke-{test_id[:8]}",
        "scenario": "test",
        "control_mode": "fixed",
        "seed": 0,
        "sim_time": 0.0,
        "event_ts_ms": now_ms,
        "junction_id": "J_TEST",
        "queue_len": 0,
        "vehicle_count": 0,
        "mean_speed": 0.0,
        "waiting_time_sum": 0.0,
        "occupancy": 0.0,
        "current_plan": "A",
    }

    producer = Producer({"bootstrap.servers": BOOTSTRAP})
    producer.produce(TOPIC, key=message["junction_id"], value=json.dumps(message))
    producer.flush(10)
    print(f"Gönderildi -> {TOPIC}: run_id={message['run_id']}")

    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": f"smoke-{test_id}",
        "auto.offset.reset": "earliest",
    })
    consumer.subscribe([TOPIC])

    deadline = time.time() + 20
    try:
        while time.time() < deadline:
            msg = consumer.poll(1.0)
            if msg is None or msg.error():
                continue
            data = json.loads(msg.value())
            if data.get("run_id") == message["run_id"]:
                print(f"Okundu  <- {TOPIC}: {data}")
                print("Kafka testi BAŞARILI")
                return 0
    finally:
        consumer.close()

    print("Kafka testi BAŞARISIZ: mesaj 20 sn içinde okunamadı", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
