#!/usr/bin/env python3
"""Test Neon connection and local capabilities"""

import subprocess
import json
from datetime import datetime
import sys
import os

# Add venv packages to path
sys.path.insert(0, '/home/workerai-ii/Pulpit/docker ai/docker_ai/venv/lib/python3.11/site-packages')

import psycopg2

print("🔌 Testing Neon Database Connection...")
print("="*50)

try:
    # Connect to Neon
    conn = psycopg2.connect(
        'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'
    )
    cur = conn.cursor()
    
    # Test connection
    cur.execute("SELECT version()")
    version = cur.fetchone()[0]
    print(f"✅ Connected to Neon")
    print(f"   Database: {version[:50]}...")
    
    # Check existing tables
    cur.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
        ORDER BY table_name
    """)
    tables = cur.fetchall()
    
    print(f"\n📊 Existing tables ({len(tables)}):")
    for table in tables:
        print(f"   • {table[0]}")
    
    # Check workers if table exists
    if any('workers' in t for t in tables):
        cur.execute("SELECT COUNT(*) FROM workers")
        worker_count = cur.fetchone()[0]
        print(f"\n👷 Workers registered: {worker_count}")
        
        if worker_count > 0:
            cur.execute("""
                SELECT worker_id, platform, status, last_heartbeat 
                FROM workers 
                ORDER BY last_heartbeat DESC 
                LIMIT 5
            """)
            workers = cur.fetchall()
            print("   Recent workers:")
            for w in workers:
                print(f"   • {w[0]}: {w[1]} - {w[2]}")
    
    # Check task queue if exists
    if any('task_queue' in t for t in tables):
        cur.execute("SELECT COUNT(*) FROM task_queue")
        task_count = cur.fetchone()[0]
        print(f"\n📋 Tasks in queue: {task_count}")
        
        if task_count > 0:
            cur.execute("""
                SELECT status, COUNT(*) 
                FROM task_queue 
                GROUP BY status
            """)
            task_stats = cur.fetchall()
            for stat in task_stats:
                print(f"   • {stat[0]}: {stat[1]} tasks")
    
    # Check benchmark results
    if any('benchmark_results' in t for t in tables):
        cur.execute("""
            SELECT COUNT(*), AVG(total_time), MAX(created_at)
            FROM benchmark_results
        """)
        bench = cur.fetchone()
        if bench[0] > 0:
            print(f"\n⚡ Benchmark results: {bench[0]} runs")
            print(f"   Average time: {bench[1]:.2f}s" if bench[1] else "   No times recorded")
            print(f"   Last run: {bench[2]}")
    
    conn.close()
    print("\n✅ Neon connection successful!")
    
except Exception as e:
    print(f"❌ Neon connection failed: {e}")
    sys.exit(1)

# Check local capabilities
print("\n🖥️ Local System Capabilities:")
print("="*50)

# Check Python packages
print("\n📦 Python packages:")
try:
    import numpy
    print("   ✅ numpy installed")
except:
    print("   ❌ numpy not found")

try:
    import redis
    print("   ✅ redis installed")
except:
    print("   ❌ redis not found")

try:
    import PIL
    print("   ✅ PIL/Pillow installed")
except:
    print("   ❌ PIL/Pillow not found")

# Check system tools
print("\n🔧 System tools:")

# Docker
result = subprocess.run(['docker', '--version'], capture_output=True, text=True)
if result.returncode == 0:
    print(f"   ✅ Docker: {result.stdout.strip()}")
else:
    print("   ❌ Docker not available")

# Git
result = subprocess.run(['git', '--version'], capture_output=True, text=True)
if result.returncode == 0:
    print(f"   ✅ Git: {result.stdout.strip()}")
else:
    print("   ❌ Git not available")

# Check disk space
result = subprocess.run(['df', '-h', '.'], capture_output=True, text=True)
if result.returncode == 0:
    lines = result.stdout.strip().split('\n')
    if len(lines) > 1:
        parts = lines[1].split()
        if len(parts) >= 4:
            print(f"\n💾 Disk space: {parts[3]} available")

print("\n" + "="*50)
print("🚀 System check complete!")
print("\nNext steps:")
print("1. Run local_worker.py to start processing tasks")
print("2. Use test_local_loop.py for benchmarking")
print("3. Deploy to Docker when ready")
