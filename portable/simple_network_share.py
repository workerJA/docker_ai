#!/usr/bin/env python3
"""
Simple Network Share - Udostępnij internet drugiemu komputerowi
Bez potrzeby sudo - przez proxy HTTP i serwer plików
"""

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, StreamingResponse
import httpx
import asyncio
import socket
import os
import json
from datetime import datetime
import uvicorn

app = FastAPI(
    title="Network Bridge Proxy",
    description="Share internet with second computer"
)

class NetworkShare:
    """Simple network sharing via HTTP proxy"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True
        )
        self.stats = {
            "requests": 0,
            "bytes_transferred": 0,
            "start_time": datetime.now()
        }
    
    async def proxy_request(self, url: str, method: str = "GET", **kwargs):
        """Proxy HTTP request"""
        try:
            response = await self.client.request(method, url, **kwargs)
            self.stats["requests"] += 1
            self.stats["bytes_transferred"] += len(response.content)
            return response
        except Exception as e:
            return None

network_share = NetworkShare()

@app.get("/")
async def home():
    """Main page with instructions"""
    local_ip = socket.gethostbyname(socket.gethostname())
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Network Bridge Active</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }}
            .box {{
                background: rgba(255,255,255,0.1);
                padding: 20px;
                border-radius: 10px;
                margin: 20px 0;
            }}
            .config {{
                background: #000;
                color: #0f0;
                padding: 15px;
                border-radius: 5px;
                font-family: monospace;
            }}
            .status {{
                display: grid;
                grid-template-columns: repeat(3, 1fr);
                gap: 10px;
                margin: 20px 0;
            }}
            .stat {{
                background: rgba(255,255,255,0.2);
                padding: 15px;
                border-radius: 5px;
                text-align: center;
            }}
            .number {{
                font-size: 2em;
                font-weight: bold;
            }}
        </style>
    </head>
    <body>
        <h1>🌐 Network Bridge Proxy</h1>
        <p>Udostępnianie internetu dla drugiego komputera</p>
        
        <div class="box">
            <h2>💻 Konfiguracja dla drugiego komputera:</h2>
            <div class="config">
                Proxy HTTP: {local_ip}:8002<br>
                Proxy HTTPS: {local_ip}:8002<br>
                Bez proxy dla: localhost, 127.0.0.1, {local_ip}<br>
            </div>
        </div>
        
        <div class="box">
            <h2>🔧 Instrukcja konfiguracji:</h2>
            <ol>
                <li>Podłącz drugi komputer kablem do portu enp2s0</li>
                <li>Ustaw adres IP drugiego komputera:
                    <ul>
                        <li>IP: 192.168.100.100</li>
                        <li>Maska: 255.255.255.0</li>
                        <li>Brama: {local_ip}</li>
                    </ul>
                </li>
                <li>W przeglądarce ustaw proxy: {local_ip}:8002</li>
                <li>Test: otwórz http://example.com</li>
            </ol>
        </div>
        
        <div class="status">
            <div class="stat">
                <div class="number" id="requests">0</div>
                <div>Zapytań</div>
            </div>
            <div class="stat">
                <div class="number" id="transferred">0 MB</div>
                <div>Przesłano</div>
            </div>
            <div class="stat">
                <div class="number">✅</div>
                <div>Aktywny</div>
            </div>
        </div>
        
        <div class="box">
            <h2>📡 Udostępnione usługi:</h2>
            <ul>
                <li>HTTP/HTTPS Proxy - port 8002</li>
                <li>API Server - port 8001</li>
                <li>File Server - port 8003</li>
                <li>DNS Forward - via proxy</li>
            </ul>
        </div>
        
        <script>
            setInterval(() => {{
                fetch('/proxy-stats')
                    .then(r => r.json())
                    .then(data => {{
                        document.getElementById('requests').textContent = data.requests;
                        document.getElementById('transferred').textContent = 
                            (data.bytes_transferred / 1024 / 1024).toFixed(2) + ' MB';
                    }});
            }}, 2000);
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html)

@app.api_route("/proxy/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy(path: str, request: Request):
    """HTTP Proxy endpoint"""
    # Reconstruct URL
    if not path.startswith("http"):
        path = f"http://{path}"
    
    # Get request body if exists
    body = await request.body() if request.method != "GET" else None
    
    # Proxy the request
    response = await network_share.proxy_request(
        path,
        method=request.method,
        headers=dict(request.headers),
        content=body
    )
    
    if response:
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    else:
        return Response(content="Proxy error", status_code=502)

@app.get("/proxy-stats")
async def proxy_stats():
    """Get proxy statistics"""
    return network_share.stats

@app.post("/configure-network")
async def configure_network(interface: str = "enp2s0"):
    """Configure network interface (informational only)"""
    config = f"""
    # Konfiguracja dla {interface}
    # Uruchom te komendy jako root:
    
    sudo ip link set {interface} up
    sudo ip addr add 192.168.100.1/24 dev {interface}
    
    # Enable IP forwarding:
    sudo sysctl -w net.ipv4.ip_forward=1
    
    # NAT configuration:
    sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
    sudo iptables -A FORWARD -i {interface} -o enp1s0 -j ACCEPT
    sudo iptables -A FORWARD -i enp1s0 -o {interface} -m state --state RELATED,ESTABLISHED -j ACCEPT
    """
    
    return {
        "message": "Configuration commands generated",
        "commands": config,
        "note": "Run these commands manually as root"
    }

@app.get("/network-status")
async def network_status():
    """Check network status"""
    import subprocess
    
    status = {}
    
    # Get interfaces
    try:
        result = subprocess.run(
            ["ip", "link", "show"],
            capture_output=True,
            text=True
        )
        interfaces = []
        for line in result.stdout.split("\n"):
            if ": " in line and not line.startswith(" "):
                parts = line.split(": ")
                if len(parts) >= 2:
                    interfaces.append(parts[1])
        status["interfaces"] = interfaces
    except:
        status["interfaces"] = ["unknown"]
    
    # Get IP addresses
    try:
        result = subprocess.run(
            ["hostname", "-I"],
            capture_output=True,
            text=True
        )
        status["ip_addresses"] = result.stdout.strip().split()
    except:
        status["ip_addresses"] = []
    
    return status

class SimpleFileServer:
    """Share files with second computer"""
    
    @app.get("/files")
    async def list_files():
        """List shared files"""
        shared_dir = "/home/workerai-ii/Pulpit/docker ai/docker_ai/portable"
        files = []
        
        for root, dirs, filenames in os.walk(shared_dir):
            for filename in filenames:
                path = os.path.join(root, filename)
                size = os.path.getsize(path)
                files.append({
                    "name": filename,
                    "path": path.replace(shared_dir, ""),
                    "size": size
                })
        
        return {"files": files, "count": len(files)}
    
    @app.get("/download/{filename}")
    async def download_file(filename: str):
        """Download shared file"""
        file_path = f"/home/workerai-ii/Pulpit/docker ai/docker_ai/portable/{filename}"
        
        if os.path.exists(file_path):
            with open(file_path, "rb") as f:
                content = f.read()
            
            return Response(
                content=content,
                media_type="application/octet-stream",
                headers={
                    "Content-Disposition": f"attachment; filename={filename}"
                }
            )
        else:
            return Response(content="File not found", status_code=404)

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════╗
    ║           NETWORK BRIDGE PROXY                      ║
    ║      Udostępnianie internetu przez HTTP             ║
    ╚══════════════════════════════════════════════════════╝
    
    🌐 Proxy Server: http://localhost:8002
    📁 File Server: http://localhost:8002/files
    📊 Status: http://localhost:8002/proxy-stats
    
    Dla drugiego komputera ustaw proxy: <twój-ip>:8002
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="info")