"""Windows desktop launcher and real offline translation self-test."""
import argparse, json, os, socket, sys, threading, time, traceback, urllib.request, webbrowser
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}"
DATA = Path(os.environ.get("FREEREAD_DATA", str(Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share"))/"FreeRead_V1.2.3")))

def self_test(path):
    try:
        import engine
        result = engine.self_test()
        from app import app, TOKEN
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            headers = {"X-FreeRead-Token": TOKEN, "Host": f"{HOST}:{PORT}"}
            response = client.post("/api/translate", headers=headers,
                                   json={"text":"The city is preparing for extreme rainfall.", "academic":False})
            response.raise_for_status()
            translated = response.json()["translation"]
            if not any("\u3400" <= char <= "\u9fff" for char in translated):
                raise RuntimeError("API did not return Chinese text")
            result["api_sample"] = response.json()
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0
    except Exception:
        path.write_text(json.dumps({"ok":False,"error":traceback.format_exc()}, ensure_ascii=False), encoding="utf-8")
        return 1

def error_dialog(message):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "FreeRead", 0x10)
    else:
        print(message, file=sys.stderr)

def same_service():
    try:
        with urllib.request.urlopen(URL+"/health", timeout=1) as resp:
            return json.load(resp) == {"app":"FreeRead","version":"1.2.3"}
    except Exception:
        return False

def wait_and_open():
    for _ in range(120):
        if same_service():
            webbrowser.open(URL)
            return
        time.sleep(.25)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", type=Path)
    parser.add_argument("--no-browser", action="store_true", help="Developer service check")
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None or sys.stderr is None:
        log = (DATA/"freeread.log").open("a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
    if args.self_test:
        return self_test(args.self_test)
    if same_service():
        if not args.no_browser:
            webbrowser.open(URL)
        return 0
    with socket.socket() as s:
        try:
            s.bind((HOST, PORT))
        except OSError:
            error_dialog("8765 端口正在被其他程序或旧版 FreeRead 占用。请退出旧版后重试。")
            return 1
    import uvicorn
    import app as application
    server = uvicorn.Server(uvicorn.Config(application.app, host=HOST, port=PORT, log_level="error", access_log=False, log_config=None))
    application.shutdown_callback = lambda: setattr(server, "should_exit", True)
    application.install()
    if not args.no_browser:
        threading.Thread(target=wait_and_open, daemon=True).start()
    server.run()
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        error_dialog("FreeRead 启动失败。详细信息：" + traceback.format_exc())
        sys.exit(1)
