FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 数据与索引用卷挂载，镜像里不放语料（语料几百 MB，进镜像会让构建不可复现）
VOLUME ["/app/data"]
EXPOSE 8000

CMD ["python", "-m", "app.server", "8000"]
