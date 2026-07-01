import os
import sys
import time
import socket
import subprocess
import pytest
import requests

def get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port

# Choose a port
PORT = get_free_port()
LOCAL_URL = f"http://127.0.0.1:{PORT}"

# Set the environment variable BEFORE any test modules are imported
os.environ["REACT_APP_BACKEND_URL"] = LOCAL_URL

@pytest.fixture(scope="session", autouse=True)
def run_server():
    # Start the server subprocess
    # Run from the root directory of the project
    cwd = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.server:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--log-level",
        "warning"
    ]
    
    print(f"\n[conftest] Starting server on port {PORT}...")
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    
    # Wait for the server to be responsive
    start_time = time.time()
    success = False
    while time.time() - start_time < 15:
        try:
            resp = requests.get(f"{LOCAL_URL}/api/products", timeout=1)
            if resp.status_code == 200:
                success = True
                break
        except requests.RequestException:
            pass
        time.sleep(0.5)
        
        # Check if the process died early
        if proc.poll() is not None:
            out, err = proc.communicate()
            print(f"[conftest] Server failed to start. stdout: {out}, stderr: {err}")
            raise RuntimeError("Server failed to start")
            
    if not success:
        proc.terminate()
        proc.wait()
        raise RuntimeError(f"Server at {LOCAL_URL} failed to become responsive within 15 seconds")
        
    print("[conftest] Server is ready!")
    yield proc
    
    print("\n[conftest] Stopping server...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    print("[conftest] Server stopped.")
