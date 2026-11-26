FROM apache/spark:3.5.3-python3

ARG SPARK_VERSION=3.5.3
ARG SCALA_VERSION=2.12
ARG MAVEN=https://repo1.maven.org/maven2

USER root
ADD --chmod=644 ${MAVEN}/org/apache/spark/spark-sql-kafka-0-10_${SCALA_VERSION}/${SPARK_VERSION}/spark-sql-kafka-0-10_${SCALA_VERSION}-${SPARK_VERSION}.jar /opt/spark/jars/
ADD --chmod=644 ${MAVEN}/org/apache/spark/spark-token-provider-kafka-0-10_${SCALA_VERSION}/${SPARK_VERSION}/spark-token-provider-kafka-0-10_${SCALA_VERSION}-${SPARK_VERSION}.jar /opt/spark/jars/
ADD --chmod=644 ${MAVEN}/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar /opt/spark/jars/
ADD --chmod=644 ${MAVEN}/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar /opt/spark/jars/
RUN mkdir -p /opt/spark-checkpoints && chown spark:spark /opt/spark-checkpoints

COPY --chown=spark:spark indicators_job.py /opt/app/indicators_job.py

USER spark
WORKDIR /opt/app

CMD ["/bin/bash", "-c", "/opt/spark/bin/spark-submit --master local[${SPARK_CORES:-2}] --driver-memory ${SPARK_DRIVER_MEMORY:-1g} /opt/app/indicators_job.py"]
