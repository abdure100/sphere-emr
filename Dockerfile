FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Copy the project files
COPY . .

# Install the package in development mode with dev dependencies
RUN pip install -e .[dev]

# Run the MCP server by default
CMD ["python", "-m", "filemaker_mcp.server"]