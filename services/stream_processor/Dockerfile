FROM apache/spark:3.5.10-python3

USER root

# kafka connector jar'ları imaja gömülür, çalışırken internetten indirilmez
ARG MAVEN=https://repo1.maven.org/maven2
ADD ${MAVEN}/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.10/spark-sql-kafka-0-10_2.12-3.5.10.jar /opt/spark/jars/
ADD ${MAVEN}/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.10/spark-token-provider-kafka-0-10_2.12-3.5.10.jar /opt/spark/jars/
ADD ${MAVEN}/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar /opt/spark/jars/
ADD ${MAVEN}/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar /opt/spark/jars/
RUN chmod 644 /opt/spark/jars/*.jar && pip install --no-cache-dir pyyaml==6.0.4

WORKDIR /app
COPY services/stream_processor/job.py services/stream_processor/job.py
RUN mkdir -p /tmp/checkpoints && chown -R spark /tmp/checkpoints

USER spark
ENV SETTINGS_PATH=/app/config/settings.yaml
ENTRYPOINT ["/opt/spark/bin/spark-submit", "--master", "local[2]", "--driver-memory", "1g", "services/stream_processor/job.py"]
