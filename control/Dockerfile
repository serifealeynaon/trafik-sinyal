FROM python:3.12-slim

WORKDIR /app

COPY control/requirements.txt control/requirements.txt
RUN pip install --no-cache-dir -r control/requirements.txt

COPY sim/config/signal_plans.yaml sim/config/signal_plans.yaml
COPY control/config control/config
COPY control/decision_service control/decision_service

WORKDIR /app/control
CMD ["python", "-m", "decision_service"]
