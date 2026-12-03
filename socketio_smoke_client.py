import socketio

client = socketio.Client(logger=True, engineio_logger=True)

@client.on("connect")
def on_connect():
    print("PASS: Socket.IO connection established")
    client.emit("ping_test", {"test": 123})

@client.on("pong_test")
def on_pong(data):
    print("PASS: Test event round-trip:", data)
    client.disconnect()

@client.on("connect_error")
def on_connect_error(data):
    print("FAIL: Connection error:", data)

try:
    client.connect(
        "http://127.0.0.1:5055",
        transports=["websocket"],
        wait_timeout=5,
    )
    client.wait()
except Exception as exc:
    print("FAIL:", type(exc).__name__, str(exc))
finally:
    if client.connected:
        client.disconnect()