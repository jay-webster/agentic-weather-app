FROM python:3.10-slim

WORKDIR /app

# 1. Copy the code
COPY weather.py .

# 2. Install dependencies
RUN pip install --no-cache-dir fastmcp uvicorn httpx

# 3. Force logs to show up
ENV PYTHONUNBUFFERED=True

# 4. Run the script (The script now handles the port/host automatically)
CMD ["python", "weather.py"]