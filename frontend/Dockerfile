FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8501

# 0.0.0.0 so the browser on my Mac can reach it through the port mapping
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
