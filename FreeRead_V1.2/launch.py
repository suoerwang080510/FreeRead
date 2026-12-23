"""Quiet desktop launcher. The browser opens after the local service is ready."""
import socket, threading, time, webbrowser
import uvicorn
from app import app

HOST, PORT = "127.0.0.1", 8765

def wait_and_open():
    for _ in range(80):
        try:
            with socket.create_connection((HOST, PORT), timeout=.3):
                webbrowser.open(f"http://{HOST}:{PORT}")
                return
        except OSError:
            time.sleep(.25)

if __name__ == "__main__":
    threading.Thread(target=wait_and_open, daemon=True).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="error", access_log=False)
