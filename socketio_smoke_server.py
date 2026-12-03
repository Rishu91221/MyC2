from flask import Flask
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config["SECRET_KEY"] = "local-smoke-test-only"

socketio = SocketIO(
    app,
    async_mode="gevent",
    cors_allowed_origins=["http://127.0.0.1:5055"],
    logger=True,
    engineio_logger=True,
)

@socketio.on("connect")
def connected(auth=None):
    print("TEST CLIENT CONNECTED", flush=True)

@socketio.on("ping_test")
def ping_test(data):
    emit("pong_test", {"ok": True, "received": data})

if __name__ == "__main__":
    print("Harmless test server: http://127.0.0.1:5055")
    socketio.run(app, host="127.0.0.1", port=5055)