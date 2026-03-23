#!/bin/bash

# Smart Backlog Assistant V2 - Setup Script

set -e

echo "🚀 Setting up Smart Backlog Assistant V2..."

# Create data directory
mkdir -p data
echo "📁 Created data directory"

# Copy environment template
if [ ! -f .env ]; then
    cp .env.example .env
    echo "📝 Created .env file from template"
    echo "⚠️  Please edit .env file with your API keys"
else
    echo "✅ .env file already exists"
fi

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install -e .

# Install development dependencies
echo "🔧 Installing development dependencies..."
pip install -e ".[dev]"

# Set up pre-commit hooks (if available)
if command -v pre-commit &> /dev/null; then
    echo "🎣 Setting up pre-commit hooks..."
    pre-commit install
else
    echo "ℹ️  pre-commit not available, skipping hooks setup"
fi

# Initialize database
echo "🗄️  Initializing database..."
python -c "
import asyncio
from src.storage.sqlite_storage import SQLiteStorage

async def init_db():
    storage = SQLiteStorage()
    print('Database initialized successfully')

asyncio.run(init_db())
"

# Run basic tests
echo "🧪 Running basic tests..."
python -m pytest tests/unit/test_document_agent.py -v || echo "⚠️  Some tests failed, but setup continues..."

echo ""
echo "✅ Setup completed successfully!"
echo ""
echo "🎯 Next steps:"
echo "1. Edit .env file with your API keys"
echo "2. Test the CLI: python -m src.api.main analyze --help"
echo "3. Start the API server: python -m src.api.main serve"
echo "4. Run tests: pytest"
echo ""
echo "📚 Documentation:"
echo "- README.md for overview"
echo "- docs/ folder for detailed guides"
echo ""
