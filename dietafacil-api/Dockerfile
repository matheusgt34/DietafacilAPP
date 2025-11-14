# ================================
# 🐍 Dockerfile — DietaFácil API
# ================================

# 1️⃣ Base leve e segura do Python
FROM python:3.10-slim

# 2️⃣ Define diretório de trabalho
WORKDIR /app

# 3️⃣ Copia primeiro os requirements (melhora cache)
COPY requirements.txt .

# 4️⃣ Instala dependências com otimização
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 5️⃣ Copia o restante do código
COPY . .

# 6️⃣ Define variáveis de ambiente seguras
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

# 7️⃣ Expõe a porta para o Cloud Run
EXPOSE 8080

# 8️⃣ Comando para iniciar o servidor com Gunicorn
CMD ["gunicorn", "-b", "0.0.0.0:8080", "app:app"]
