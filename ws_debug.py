import os
import sys
import logging
import traceback
import flask_socketio

# 1. Setup logging
logging.basicConfig(level=logging.WARNING, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("WS_DEBUG")

# 2. Patch flask_socketio.disconnect BEFORE app.py is imported
_original_disconnect = flask_socketio.disconnect

def _logging_disconnect(*args, **kwargs):
    # Find which line inside _ws_connect called disconnect()
    tb = traceback.extract_stack()
    caller = None
    for frame in reversed(tb):
        if frame.name == "_ws_connect":
            caller = frame
            break
    
    if caller:
        log.warning("REJECTED AT app.py LINE %d", caller.lineno)
    else:
        log.warning("DISCONNECT called outside _ws_connect: %r", args)
        
    return _original_disconnect(*args, **kwargs)

flask_socketio.disconnect = _logging_disconnect

# 3. Load env and start the app
if __name__ == "__main__":
    sys.path.insert(0, r"C:\c2")
    os.chdir(r"C:\c2")
    
    # Manually load .env.dev
    for line in open(".env.dev"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip()
            
    os.environ["FLASK_APP"] = "app"
    os.environ["FLASK_ENV"] = "development"
    os.environ["FLASK_RUN_PORT"] = "5000"
    
    import app
    
    log.warning("Starting server with WS_DEBUG active...")
    app.socketio.run(
        app.app, 
        host="0.0.0.0", 
        port=5000, 
        debug=False,
        allow_unsafe_werkzeug=True
    )