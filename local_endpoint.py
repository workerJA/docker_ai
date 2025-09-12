#!/usr/bin/env python3
"""
Local AI Endpoint - Unified API Gateway
Lokalny endpoint dla wszystkich usług AI
"""

import os
import json
import asyncio
import aiohttp
from flask import Flask, request, jsonify, render_template_string
from datetime import datetime
import requests
from typing import Dict, Any, Optional

app = Flask(__name__)

# Konfiguracja endpointów
SERVICES = {
    'gemini': {
        'url': 'http://localhost:5001',
        'name': 'Google Gemini',
        'models': ['gemini-pro', 'gemini-1.5-pro']
    },
    'openai': {
        'url': 'http://localhost:5002', 
        'name': 'OpenAI GPT',
        'models': ['gpt-3.5-turbo', 'gpt-4']
    },
    'database': {
        'url': 'http://localhost:5003',
        'name': 'Database Manager',
        'models': []
    }
}

# HTML Dashboard
DASHBOARD_HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>Local AI Endpoint</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
        }
        .container {
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }
        h1 {
            color: #333;
            border-bottom: 3px solid #667eea;
            padding-bottom: 10px;
        }
        .service {
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            margin: 15px 0;
            border-left: 5px solid #667eea;
        }
        .online { border-left-color: #28a745; }
        .offline { border-left-color: #dc3545; }
        .status {
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            color: white;
            font-size: 12px;
            font-weight: bold;
        }
        .status.online { background: #28a745; }
        .status.offline { background: #dc3545; }
        .endpoint {
            background: #e9ecef;
            padding: 10px;
            border-radius: 5px;
            margin: 10px 0;
            font-family: 'Courier New', monospace;
        }
        .test-area {
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            margin-top: 30px;
        }
        textarea {
            width: 100%;
            padding: 10px;
            border: 2px solid #dee2e6;
            border-radius: 5px;
            font-family: monospace;
        }
        button {
            background: #667eea;
            color: white;
            border: none;
            padding: 10px 30px;
            border-radius: 5px;
            font-size: 16px;
            cursor: pointer;
            margin: 10px 5px;
        }
        button:hover {
            background: #5a67d8;
        }
        #response {
            background: #263238;
            color: #aed581;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
            font-family: monospace;
            white-space: pre-wrap;
            min-height: 100px;
        }
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }
        .stat-value {
            font-size: 36px;
            font-weight: bold;
        }
        .stat-label {
            font-size: 14px;
            opacity: 0.9;
            margin-top: 5px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🚀 Local AI Endpoint Dashboard</h1>
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-value">{{ services_count }}</div>
                <div class="stat-label">Active Services</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{{ models_count }}</div>
                <div class="stat-label">Available Models</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{{ requests_count }}</div>
                <div class="stat-label">Total Requests</div>
            </div>
        </div>
        
        <h2>📡 Services Status</h2>
        {% for service_id, service in services.items() %}
        <div class="service {{ 'online' if service.online else 'offline' }}">
            <h3>{{ service.name }} 
                <span class="status {{ 'online' if service.online else 'offline' }}">
                    {{ 'ONLINE' if service.online else 'OFFLINE' }}
                </span>
            </h3>
            <div class="endpoint">{{ service.url }}</div>
            {% if service.models %}
            <div>Models: {{ ', '.join(service.models) }}</div>
            {% endif %}
        </div>
        {% endfor %}
        
        <div class="test-area">
            <h2>🧪 Test API</h2>
            <select id="service">
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
            </select>
            <textarea id="prompt" rows="4" placeholder="Enter your prompt here...">Hello, how are you?</textarea>
            <br>
            <button onclick="testAPI()">Send Request</button>
            <button onclick="testAll()">Test All Services</button>
            <div id="response">Response will appear here...</div>
        </div>
        
        <h2>📚 API Documentation</h2>
        <div class="endpoint">
            <strong>POST /api/generate</strong><br>
            Generate text using specified service<br>
            Body: { "service": "gemini|openai", "prompt": "...", "model": "..." }
        </div>
        <div class="endpoint">
            <strong>POST /api/chat</strong><br>
            Chat with AI service<br>
            Body: { "service": "gemini|openai", "messages": [...], "model": "..." }
        </div>
        <div class="endpoint">
            <strong>GET /api/status</strong><br>
            Get status of all services
        </div>
        <div class="endpoint">
            <strong>POST /api/compare</strong><br>
            Compare responses from multiple services<br>
            Body: { "prompt": "...", "services": ["gemini", "openai"] }
        </div>
    </div>
    
    <script>
        let requestCount = 0;
        
        async function testAPI() {
            const service = document.getElementById('service').value;
            const prompt = document.getElementById('prompt').value;
            const responseDiv = document.getElementById('response');
            
            responseDiv.textContent = 'Sending request...';
            
            try {
                const response = await fetch('/api/generate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({service, prompt})
                });
                
                const data = await response.json();
                responseDiv.textContent = JSON.stringify(data, null, 2);
            } catch (error) {
                responseDiv.textContent = 'Error: ' + error.message;
            }
        }
        
        async function testAll() {
            const prompt = document.getElementById('prompt').value;
            const responseDiv = document.getElementById('response');
            
            responseDiv.textContent = 'Testing all services...';
            
            try {
                const response = await fetch('/api/compare', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        prompt,
                        services: ['gemini', 'openai']
                    })
                });
                
                const data = await response.json();
                responseDiv.textContent = JSON.stringify(data, null, 2);
            } catch (error) {
                responseDiv.textContent = 'Error: ' + error.message;
            }
        }
        
        // Auto-refresh status every 10 seconds
        setInterval(async () => {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                console.log('Status updated:', data);
            } catch (error) {
                console.error('Status update failed:', error);
            }
        }, 10000);
    </script>
</body>
</html>
'''

# Licznik requestów
request_counter = 0

@app.route('/')
def dashboard():
    """Dashboard HTML"""
    global request_counter
    
    # Sprawdź status usług
    services_with_status = {}
    online_count = 0
    total_models = 0
    
    for service_id, service_info in SERVICES.items():
        service_data = service_info.copy()
        try:
            response = requests.get(f"{service_info['url']}/health", timeout=1)
            service_data['online'] = response.status_code == 200
            if service_data['online']:
                online_count += 1
                total_models += len(service_info['models'])
        except:
            service_data['online'] = False
        services_with_status[service_id] = service_data
    
    return render_template_string(
        DASHBOARD_HTML,
        services=services_with_status,
        services_count=online_count,
        models_count=total_models,
        requests_count=request_counter
    )

@app.route('/api/status', methods=['GET'])
def api_status():
    """Status wszystkich usług"""
    status = {}
    
    for service_id, service_info in SERVICES.items():
        try:
            response = requests.get(f"{service_info['url']}/health", timeout=2)
            status[service_id] = {
                'name': service_info['name'],
                'online': response.status_code == 200,
                'models': service_info['models']
            }
        except:
            status[service_id] = {
                'name': service_info['name'],
                'online': False,
                'models': service_info['models']
            }
    
    return jsonify({
        'status': status,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/generate', methods=['POST'])
def api_generate():
    """Generuj tekst używając wybranej usługi"""
    global request_counter
    request_counter += 1
    
    try:
        data = request.json
        service = data.get('service', 'gemini')
        prompt = data.get('prompt', '')
        model = data.get('model')
        
        if service not in SERVICES:
            return jsonify({'error': f'Unknown service: {service}'}), 400
        
        if not prompt:
            return jsonify({'error': 'No prompt provided'}), 400
        
        # Wywołaj odpowiednią usługę
        service_url = SERVICES[service]['url']
        
        payload = {'prompt': prompt}
        if model:
            payload['model'] = model
        
        response = requests.post(
            f"{service_url}/generate",
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            result['service'] = service
            return jsonify(result)
        else:
            return jsonify({'error': 'Service error', 'details': response.text}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def api_chat():
    """Chat z AI"""
    global request_counter
    request_counter += 1
    
    try:
        data = request.json
        service = data.get('service', 'gemini')
        messages = data.get('messages', [])
        model = data.get('model')
        
        if service not in SERVICES:
            return jsonify({'error': f'Unknown service: {service}'}), 400
        
        if not messages:
            return jsonify({'error': 'No messages provided'}), 400
        
        service_url = SERVICES[service]['url']
        
        payload = {'messages': messages}
        if model:
            payload['model'] = model
        
        response = requests.post(
            f"{service_url}/chat",
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            result['service'] = service
            return jsonify(result)
        else:
            return jsonify({'error': 'Service error', 'details': response.text}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/compare', methods=['POST'])
def api_compare():
    """Porównaj odpowiedzi z różnych usług"""
    global request_counter
    request_counter += 1
    
    try:
        data = request.json
        prompt = data.get('prompt', '')
        services = data.get('services', ['gemini', 'openai'])
        
        if not prompt:
            return jsonify({'error': 'No prompt provided'}), 400
        
        results = {}
        
        for service in services:
            if service not in SERVICES:
                continue
            
            try:
                service_url = SERVICES[service]['url']
                response = requests.post(
                    f"{service_url}/generate",
                    json={'prompt': prompt},
                    timeout=30
                )
                
                if response.status_code == 200:
                    results[service] = response.json()
                else:
                    results[service] = {'error': 'Service error'}
            except Exception as e:
                results[service] = {'error': str(e)}
        
        return jsonify({
            'prompt': prompt,
            'results': results,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/database/query', methods=['POST'])
def api_database_query():
    """Proxy do database managera"""
    global request_counter
    request_counter += 1
    
    try:
        response = requests.post(
            f"{SERVICES['database']['url']}/query",
            json=request.json,
            timeout=30
        )
        return response.json(), response.status_code
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("""
    ╔══════════════════════════════════════════════════════╗
    ║     LOCAL AI ENDPOINT                               ║
    ║     Unified API Gateway                             ║
    ╚══════════════════════════════════════════════════════╝
    
    🌐 Dashboard: http://localhost:8080
    📡 API:       http://localhost:8080/api
    
    Endpoints:
    - GET  /                 - Dashboard
    - GET  /api/status       - Service status
    - POST /api/generate     - Generate text
    - POST /api/chat         - Chat with AI
    - POST /api/compare      - Compare services
    - POST /api/database/query - Database query
    """)
    
    app.run(host='0.0.0.0', port=8080, debug=False)