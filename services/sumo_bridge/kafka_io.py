import json
import logging
import time

from confluent_kafka import Consumer, KafkaException, Producer

log = logging.getLogger(__name__)


def now_ms():
    return int(time.time() * 1000)


def create_producer(bootstrap):
    return Producer({
        "bootstrap.servers": bootstrap,
        "client.id": "sumo-bridge",
        "linger.ms": 20,
    })


def create_consumer(bootstrap, group_id, topic):
    consumer = Consumer({
        "bootstrap.servers": bootstrap,
        "group.id": group_id,
        # run başlamadan önceki komutlar okunmaz
        "auto.offset.reset": "latest",
        "enable.auto.commit": True,
    })
    consumer.subscribe([topic])
    return consumer


def send(producer, topic, key, value):
    payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
    while True:
        try:
            producer.produce(topic, key=key, value=payload)
            break
        except BufferError:
            # kuyruk dolarsa biraz boşalması beklenir
            producer.poll(0.2)
    producer.poll(0)


def read_messages(consumer, limit=50):
    messages = []
    for msg in consumer.consume(num_messages=limit, timeout=0):
        if msg.error():
            log.warning("kafka mesaj hatası: %s", msg.error())
            continue
        try:
            messages.append(json.loads(msg.value()))
        except (TypeError, ValueError):
            log.warning("çözülemeyen mesaj atlandı")
    return messages


def wait_for_kafka(bootstrap, timeout=60):
    # broker hazır olana kadar metadata istenir
    producer = Producer({"bootstrap.servers": bootstrap})
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            producer.list_topics(timeout=5)
            return
        except KafkaException:
            log.info("kafka bekleniyor...")
            time.sleep(2)
    raise RuntimeError(f"kafka'ya bağlanılamadı: {bootstrap}")
