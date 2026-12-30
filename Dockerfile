FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY runbooks runbooks
RUN useradd --create-home agent && mkdir var && chown agent var
USER agent
ENV WEB_HOST=0.0.0.0 LOG_EVENTS=1
EXPOSE 8100
CMD ["python", "-m", "app.main", "serve"]
