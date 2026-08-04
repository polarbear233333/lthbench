FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY tasks ./tasks
RUN pip install --no-cache-dir .
ENTRYPOINT ["lthbench"]
CMD ["validate"]

