import threading
import time
import webbrowser
import socket

from detector import create_app

HOST = "127.0.0.1"
PORT = 5000


def is_port_open(host: str, port: int) -> bool:
    """Check if server is accepting connections."""
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except Exception:
        return False


def open_browser_when_ready():
    """Wait until Flask is ready, then open browser."""
    url = f"http://{HOST}:{PORT}"

    # Wait up to 10 seconds
    for _ in range(20):
        if is_port_open(HOST, PORT):
            webbrowser.open(url)
            return
        time.sleep(0.5)

    # Fallback (still try)
    webbrowser.open(url)


app = create_app()

if __name__ == "__main__":
    # Start browser watcher thread
    threading.Thread(target=open_browser_when_ready, daemon=True).start()

    # Run Flask
    app.run(host=HOST, port=PORT, debug=False)