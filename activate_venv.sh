#!/bin/bash
# Script to activate virtual environment

cd /home/workerai-ii/Pulpit/docker\ ai/docker_ai
source venv/bin/activate

echo "✅ Virtual environment activated"
echo "📦 Python: $(which python3)"
echo "📦 Pip: $(which pip)"
echo ""
echo "🤖 AI packages installed:"
echo "   - mistralai"
echo "   - openai" 
echo "   - google-generativeai"
echo "   - anthropic"
echo ""
echo "To deactivate, type: deactivate"

# Keep shell open
exec bash