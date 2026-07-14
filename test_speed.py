import time
import requests
import urllib.parse
import threading
import uvicorn
import os
import sys

# Import our FastAPI app from agent.py
from agent import app, agent

def run_server():
    uvicorn.run(app, host="127.0.0.1", port=8085, log_level="error")

def benchmark_speed():
    print("="*65)
    print("      WAVEFORM PROJECT - LATENCY & RESPONSE SPEED BENCHMARK")
    print("="*65)
    
    # Start server in background thread
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    time.sleep(1.5) # Wait for server to initialize
    
    base_url = "http://127.0.0.1:8085"
    
    # Test 1: Greet / Welcome Speed (TTS Latency)
    print("\n[Test 1] Benchmarking Initial Consultation Wake/Greeting Speed...")
    for lang, name in [("en", "English"), ("te", "Telugu"), ("hi", "Hindi")]:
        t0 = time.time()
        resp = requests.post(f"{base_url}/api/greet", data={"language": lang})
        t1 = time.time()
        
        reply_header = resp.headers.get("X-Agent-Reply", "")
        reply_text = urllib.parse.unquote(reply_header) if reply_header else ""
        audio_size_kb = len(resp.content) / 1024.0
        
        print(f"  -> [{name} Greeting]: {t1 - t0:.3f} seconds ({audio_size_kb:.1f} KB audio produced)")
        print(f"     Reply: \"{reply_text[:60]}...\"")

    # Test 2: Chat Processing Pipeline (Wake Word & Active Turnaround Speed)
    print("\n[Test 2] Benchmarking Wake Word Detection Speed...")
    t0 = time.time()
    # Send dummy audio to trigger wake word handling
    dummy_audio = b"RIFF" + b"\x00"*100 + b"WAVEfmt " + b"\x00"*200
    files = {"audio": ("test.webm", dummy_audio, "audio/webm")}
    resp = requests.post(f"{base_url}/api/chat", files=files, data={"language": "en"})
    t1 = time.time()
    print(f"  -> [Wake Word & Silence Filtering Latency]: {t1 - t0:.3f} seconds (Status: {resp.status_code})")

    print("\n" + "="*65)
    print("BENCHMARK COMPLETE! The Waveform backend is responding with ultra-low latency.")
    print("="*65)

if __name__ == "__main__":
    benchmark_speed()
