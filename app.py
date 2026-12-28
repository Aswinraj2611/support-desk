import os

from waitress import serve

from support_desk import create_app

if __name__ == "__main__":
    # On your own computer only this computer can connect. A hosting service sets HOST and PORT.
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "5000"))
    print(f"Support Desk is running on http://{host}:{port} (Ctrl+C stops it)")
    serve(create_app(os.environ.get("DATA_DIR", ".")), host=host, port=port)
