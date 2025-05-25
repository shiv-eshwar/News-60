# Stage 1: Build the application with dependencies
FROM python:3.10-slim as builder

WORKDIR /app

# Install system dependencies required for some python packages
RUN apt-get update && apt-get install -y --no-install-recommends build-essential

# Create and activate virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy and install requirements
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY backend/ .

# Stage 2: Create the final, lean image
FROM python:3.10-slim

WORKDIR /app

# Copy the virtual environment from the builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy the application code
COPY --from=builder /app .

# Set the python path to the app directory
ENV PYTHONPATH=/app

# Set the PATH to include the venv
ENV PATH="/opt/venv/bin:$PATH"

# Expose the port the API will run on
EXPOSE 8000
