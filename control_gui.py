#!/usr/bin/env python3
"""
Control GUI - Simple interface for AI environment management
Panel kontrolny - prosty interfejs do zarządzania środowiskiem AI
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import asyncio
import aiohttp
import json
import redis
import psycopg2
from typing import Dict, List, Any
import os

# Page config
st.set_page_config(
    page_title="AI Matrix Control",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .stButton > button {
        width: 100%;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.5rem;
        border-radius: 0.5rem;
        font-weight: bold;
    }
    
    .model-card {
        background: white;
        padding: 1rem;
        border-radius: 0.5rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin-bottom: 1rem;
    }
    
    .priority-high { color: #ef4444; }
    .priority-medium { color: #f59e0b; }
    .priority-low { color: #10b981; }
    
    .status-online { color: #10b981; }
    .status-offline { color: #ef4444; }
    .status-busy { color: #f59e0b; }
</style>
""", unsafe_allow_html=True)

class ControlPanel:
    """Main control panel for AI Matrix"""
    
    def __init__(self):
        self.api_url = os.getenv("MATRIX_API_URL", "http://localhost:8001")
        self.redis_client = redis.Redis(decode_responses=True)
        self.db_url = os.getenv('DATABASE_URL')
        
        # Model priorities and colors
        self.model_priorities = {
            "gpt-4": {"priority": 1, "color": "#ff6b6b", "type": "premium"},
            "llama2": {"priority": 2, "color": "#4ecdc4", "type": "local"},
            "mistral": {"priority": 2, "color": "#45b7d1", "type": "local"},
            "tesseract": {"priority": 3, "color": "#96ceb4", "type": "ocr"},
            "easyocr": {"priority": 3, "color": "#ffeaa7", "type": "ocr"},
            "paddleocr": {"priority": 3, "color": "#dfe6e9", "type": "ocr"}
        }
    
    def render(self):
        """Render main control panel"""
        
        # Header
        col1, col2, col3 = st.columns([2, 4, 2])
        with col1:
            st.image("https://via.placeholder.com/150x50/667eea/ffffff?text=AI+Matrix", width=150)
        with col2:
            st.title("🎮 AI Matrix Control Center")
        with col3:
            if st.button("🔄 Refresh"):
                st.rerun()
        
        # Sidebar navigation
        with st.sidebar:
            st.header("Navigation")
            page = st.radio(
                "Select Page",
                ["🏠 Dashboard", "🤖 Models", "📄 Documents", "⚙️ Settings", "📊 Analytics"]
            )
        
        # Main content based on selection
        if page == "🏠 Dashboard":
            self.render_dashboard()
        elif page == "🤖 Models":
            self.render_models()
        elif page == "📄 Documents":
            self.render_documents()
        elif page == "⚙️ Settings":
            self.render_settings()
        elif page == "📊 Analytics":
            self.render_analytics()
    
    def render_dashboard(self):
        """Dashboard with system overview"""
        
        st.header("System Dashboard")
        
        # Metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            nodes_online = self.get_online_nodes()
            st.metric("Nodes Online", nodes_online, delta="2 new")
        
        with col2:
            active_tasks = self.get_active_tasks()
            st.metric("Active Tasks", active_tasks, delta="-5 completed")
        
        with col3:
            docs_processed = self.get_docs_processed()
            st.metric("Docs Processed", f"{docs_processed:,}", delta="+125 today")
        
        with col4:
            system_load = self.get_system_load()
            st.metric("System Load", f"{system_load}%", delta="-5%")
        
        # Two column layout
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.subheader("🔄 Active Processing")
            self.render_active_tasks()
        
        with col2:
            st.subheader("🌐 Node Status")
            self.render_node_status()
        
        # Task queue visualization
        st.subheader("📊 Task Queue")
        self.render_task_queue()
    
    def render_models(self):
        """Model management interface"""
        
        st.header("Model Management")
        
        # Model controls
        col1, col2, col3 = st.columns(3)
        
        with col1:
            model_type = st.selectbox(
                "Model Type",
                ["All", "LLM", "OCR", "Vision", "Embedding"]
            )
        
        with col2:
            sort_by = st.selectbox(
                "Sort By",
                ["Priority", "Name", "Load", "Performance"]
            )
        
        with col3:
            if st.button("➕ Deploy New Model"):
                self.deploy_model_dialog()
        
        # Model grid
        models = self.get_models(model_type)
        
        cols = st.columns(3)
        for idx, model in enumerate(models):
            with cols[idx % 3]:
                self.render_model_card(model)
    
    def render_model_card(self, model: Dict[str, Any]):
        """Render individual model card"""
        
        priority_info = self.model_priorities.get(model['name'], 
                                                  {"priority": 5, "color": "#b0b0b0", "type": "other"})
        
        # Card container
        with st.container():
            st.markdown(f"""
            <div class="model-card" style="border-left: 4px solid {priority_info['color']}">
                <h4>{model['name']}</h4>
                <p>Type: {priority_info['type']}</p>
                <p>Status: <span class="status-{model['status']}">{model['status']}</span></p>
                <p>Load: {model['load']}%</p>
                <p>Priority: {priority_info['priority']}</p>
            </div>
            """, unsafe_allow_html=True)
            
            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button(f"⚙️", key=f"config_{model['name']}"):
                    self.configure_model(model)
            with col2:
                if st.button(f"📊", key=f"stats_{model['name']}"):
                    self.show_model_stats(model)
            with col3:
                if model['status'] == 'online':
                    if st.button(f"⏸️", key=f"pause_{model['name']}"):
                        self.pause_model(model)
                else:
                    if st.button(f"▶️", key=f"start_{model['name']}"):
                        self.start_model(model)
    
    def render_documents(self):
        """Document processing interface"""
        
        st.header("Document Processing")
        
        # Upload section
        st.subheader("📤 Upload Documents")
        
        uploaded_files = st.file_uploader(
            "Choose files",
            type=['pdf', 'png', 'jpg', 'jpeg', 'tiff'],
            accept_multiple_files=True
        )
        
        if uploaded_files:
            col1, col2 = st.columns([3, 1])
            
            with col1:
                ocr_engine = st.selectbox(
                    "OCR Engine",
                    ["Auto (Best Available)", "Tesseract", "EasyOCR", "PaddleOCR", "Cloud OCR"]
                )
            
            with col2:
                priority = st.select_slider(
                    "Priority",
                    options=["Low", "Medium", "High", "Urgent"],
                    value="Medium"
                )
            
            if st.button("🚀 Process Documents"):
                self.process_documents(uploaded_files, ocr_engine, priority)
        
        # Document cache
        st.subheader("📚 Document Cache")
        
        cache_docs = self.get_cached_documents()
        
        if cache_docs:
            df = pd.DataFrame(cache_docs)
            
            # Filter controls
            col1, col2, col3 = st.columns(3)
            
            with col1:
                search = st.text_input("🔍 Search", placeholder="Enter keywords...")
            
            with col2:
                date_filter = st.date_input("Date Range", value=[])
            
            with col3:
                doc_type = st.selectbox("Document Type", ["All", "PDF", "Image", "Scan"])
            
            # Display filtered documents
            if search:
                df = df[df['name'].str.contains(search, case=False)]
            
            st.dataframe(
                df[['name', 'pages', 'status', 'confidence', 'created_at']],
                use_container_width=True,
                height=400
            )
            
            # Batch operations
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if st.button("♻️ Reprocess Selected"):
                    st.info("Reprocessing...")
            
            with col2:
                if st.button("📥 Export Results"):
                    st.download_button(
                        "Download CSV",
                        df.to_csv(index=False),
                        "documents.csv",
                        "text/csv"
                    )
            
            with col3:
                if st.button("🗑️ Clear Cache"):
                    if st.checkbox("Confirm clear"):
                        self.clear_cache()
    
    def render_settings(self):
        """System settings interface"""
        
        st.header("System Settings")
        
        tabs = st.tabs(["⚡ Performance", "🔐 Security", "🌐 Network", "💾 Storage"])
        
        with tabs[0]:  # Performance
            st.subheader("Performance Settings")
            
            col1, col2 = st.columns(2)
            
            with col1:
                max_workers = st.number_input(
                    "Max Worker Threads",
                    min_value=1,
                    max_value=32,
                    value=8
                )
                
                cache_ttl = st.slider(
                    "Cache TTL (hours)",
                    min_value=1,
                    max_value=72,
                    value=24
                )
                
                batch_size = st.select_slider(
                    "Default Batch Size",
                    options=[1, 5, 10, 25, 50, 100],
                    value=10
                )
            
            with col2:
                gpu_enabled = st.checkbox("Enable GPU Acceleration", value=True)
                
                if gpu_enabled:
                    gpu_memory = st.slider(
                        "GPU Memory Limit (GB)",
                        min_value=1,
                        max_value=24,
                        value=8
                    )
                
                auto_scale = st.checkbox("Auto-scale Workers", value=True)
                
                if auto_scale:
                    scale_threshold = st.slider(
                        "Scale Threshold (%)",
                        min_value=50,
                        max_value=95,
                        value=80
                    )
            
            if st.button("💾 Save Performance Settings"):
                self.save_settings("performance", {
                    "max_workers": max_workers,
                    "cache_ttl": cache_ttl,
                    "batch_size": batch_size,
                    "gpu_enabled": gpu_enabled,
                    "auto_scale": auto_scale
                })
                st.success("Settings saved!")
        
        with tabs[1]:  # Security
            st.subheader("Security Settings")
            
            auth_enabled = st.checkbox("Enable Authentication", value=True)
            
            if auth_enabled:
                auth_provider = st.selectbox(
                    "Auth Provider",
                    ["Stack Auth", "OAuth2", "LDAP", "Custom"]
                )
                
                if auth_provider == "Stack Auth":
                    st.text_input("Stack Project ID", value=os.getenv("STACK_PROJECT_ID", ""))
                    st.text_input("Stack API Key", type="password")
            
            encryption = st.checkbox("Enable End-to-End Encryption", value=False)
            audit_log = st.checkbox("Enable Audit Logging", value=True)
        
        with tabs[2]:  # Network
            st.subheader("Network Settings")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.text_input("API Endpoint", value="http://localhost:8001")
                st.text_input("Redis Host", value="localhost:6379")
                st.text_input("PostgreSQL Host", value="localhost:5432")
            
            with col2:
                st.number_input("API Timeout (seconds)", value=30)
                st.number_input("Max Retries", value=3)
                st.checkbox("Use SSL/TLS", value=False)
        
        with tabs[3]:  # Storage
            st.subheader("Storage Settings")
            
            storage_info = self.get_storage_info()
            
            # Storage metrics
            col1, col2, col3 = st.columns(3)
            
            with col1:
                used_gb = storage_info['used'] / (1024**3)
                st.metric("Used Space", f"{used_gb:.2f} GB")
            
            with col2:
                total_gb = storage_info['total'] / (1024**3)
                st.metric("Total Space", f"{total_gb:.2f} GB")
            
            with col3:
                percent = (storage_info['used'] / storage_info['total']) * 100
                st.metric("Usage", f"{percent:.1f}%")
            
            # Storage chart
            fig = go.Figure(go.Indicator(
                mode="gauge+number",
                value=percent,
                title={'text': "Storage Usage"},
                domain={'x': [0, 1], 'y': [0, 1]},
                gauge={
                    'axis': {'range': [None, 100]},
                    'bar': {'color': "darkblue"},
                    'steps': [
                        {'range': [0, 50], 'color': "lightgray"},
                        {'range': [50, 80], 'color': "yellow"},
                        {'range': [80, 100], 'color': "red"}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 90
                    }
                }
            ))
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Cleanup options
            st.subheader("Cleanup Options")
            
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("🧹 Clean Thumbnails"):
                    self.clean_thumbnails()
                
                if st.button("🗑️ Remove Old Cache"):
                    self.remove_old_cache()
            
            with col2:
                if st.button("📦 Compress Archives"):
                    self.compress_archives()
                
                if st.button("🔄 Optimize Database"):
                    self.optimize_database()
    
    def render_analytics(self):
        """Analytics and monitoring"""
        
        st.header("Analytics & Monitoring")
        
        # Time range selector
        col1, col2 = st.columns([3, 1])
        
        with col1:
            time_range = st.select_slider(
                "Time Range",
                options=["1H", "6H", "24H", "7D", "30D"],
                value="24H"
            )
        
        with col2:
            if st.button("📊 Export Report"):
                self.export_analytics_report()
        
        # Metrics overview
        metrics = self.get_analytics_metrics(time_range)
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Requests", f"{metrics['requests']:,}")
        
        with col2:
            st.metric("Avg Response Time", f"{metrics['avg_response']}ms")
        
        with col3:
            st.metric("Success Rate", f"{metrics['success_rate']}%")
        
        with col4:
            st.metric("Error Rate", f"{metrics['error_rate']}%")
        
        # Charts
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 Request Timeline")
            timeline_data = self.get_timeline_data(time_range)
            fig = px.line(timeline_data, x='time', y='requests', 
                         title="Requests Over Time")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("🎯 Model Usage")
            model_usage = self.get_model_usage(time_range)
            fig = px.pie(model_usage, values='usage', names='model',
                        title="Model Usage Distribution")
            st.plotly_chart(fig, use_container_width=True)
        
        # Performance heatmap
        st.subheader("🔥 Performance Heatmap")
        heatmap_data = self.get_performance_heatmap(time_range)
        fig = px.imshow(heatmap_data, 
                       labels=dict(x="Hour", y="Day", color="Load %"),
                       title="System Load Heatmap")
        st.plotly_chart(fig, use_container_width=True)
        
        # Error logs
        st.subheader("⚠️ Recent Errors")
        errors = self.get_recent_errors()
        
        if errors:
            for error in errors[:5]:
                with st.expander(f"❌ {error['timestamp']} - {error['type']}"):
                    st.code(error['message'])
                    st.text(f"Source: {error['source']}")
                    if st.button(f"Resolve", key=f"resolve_{error['id']}"):
                        self.resolve_error(error['id'])
    
    # Helper methods
    def get_online_nodes(self) -> int:
        """Get count of online nodes"""
        try:
            nodes = self.redis_client.hgetall("nodes:status")
            return sum(1 for status in nodes.values() if status == "online")
        except:
            return 0
    
    def get_active_tasks(self) -> int:
        """Get count of active tasks"""
        try:
            return self.redis_client.llen("matrix:tasks:active")
        except:
            return 0
    
    def get_docs_processed(self) -> int:
        """Get total documents processed"""
        try:
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM image_cache")
            count = cur.fetchone()[0]
            cur.close()
            conn.close()
            return count
        except:
            return 0
    
    def get_system_load(self) -> float:
        """Get current system load percentage"""
        try:
            import psutil
            return psutil.cpu_percent()
        except:
            return 0.0
    
    def get_models(self, model_type: str) -> List[Dict[str, Any]]:
        """Get list of models"""
        models = [
            {"name": "llama2", "status": "online", "load": 45},
            {"name": "mistral", "status": "online", "load": 67},
            {"name": "tesseract", "status": "online", "load": 23},
            {"name": "easyocr", "status": "busy", "load": 89},
            {"name": "paddleocr", "status": "offline", "load": 0},
        ]
        
        if model_type != "All":
            # Filter by type
            type_map = {
                "LLM": ["llama2", "mistral", "gpt-4"],
                "OCR": ["tesseract", "easyocr", "paddleocr"],
            }
            valid_models = type_map.get(model_type, [])
            models = [m for m in models if m['name'] in valid_models]
        
        return models
    
    def render_active_tasks(self):
        """Render active tasks list"""
        tasks = [
            {"id": "task_001", "type": "OCR", "status": "processing", "progress": 67},
            {"id": "task_002", "type": "LLM", "status": "queued", "progress": 0},
            {"id": "task_003", "type": "RAG", "status": "processing", "progress": 89},
        ]
        
        for task in tasks:
            col1, col2, col3 = st.columns([2, 3, 1])
            
            with col1:
                st.text(f"{task['type']} - {task['id']}")
            
            with col2:
                st.progress(task['progress'] / 100)
            
            with col3:
                if st.button("❌", key=f"cancel_{task['id']}"):
                    st.info(f"Cancelling {task['id']}...")
    
    def render_node_status(self):
        """Render node status indicators"""
        nodes = [
            {"name": "linux-local", "status": "online"},
            {"name": "windows-1", "status": "online"},
            {"name": "server-gpu", "status": "busy"},
            {"name": "cloud-1", "status": "offline"},
        ]
        
        for node in nodes:
            status_color = "🟢" if node['status'] == "online" else "🟡" if node['status'] == "busy" else "🔴"
            st.text(f"{status_color} {node['name']}")
    
    def render_task_queue(self):
        """Render task queue visualization"""
        queue_data = pd.DataFrame({
            'Task Type': ['OCR', 'LLM', 'RAG', 'Training', 'Embedding'],
            'Queued': [12, 5, 8, 2, 15],
            'Processing': [3, 2, 1, 1, 4]
        })
        
        fig = px.bar(queue_data, x='Task Type', y=['Queued', 'Processing'],
                    title="Task Queue Status", barmode='stack')
        st.plotly_chart(fig, use_container_width=True)

# Main app
def main():
    """Main application entry point"""
    
    # Initialize control panel
    panel = ControlPanel()
    
    # Render UI
    panel.render()

if __name__ == "__main__":
    main()