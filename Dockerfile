FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium

# Copy bot code
COPY bot/ bot/
COPY .env* ./

# Create directories for data
RUN mkdir -p screenshots .browser_data

CMD ["python", "-m", "bot.main"]
