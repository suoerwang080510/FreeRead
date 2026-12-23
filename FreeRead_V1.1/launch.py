import webbrowser, threading, sys, time
import uvicorn
from app import app

if __name__ == "__main__":
    import socket
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1",8765))==0:
            webbrowser.open("http://127.0.0.1:8765")
            print("Port already in use. If this is FreeRead, the existing instance is open.")
            sys.exit(0)
    threading.Timer(1.5,lambda:webbrowser.open("http://127.0.0.1:8765")).start()
    uvicorn.run(app,host="127.0.0.1",port=8765,log_level="info")
