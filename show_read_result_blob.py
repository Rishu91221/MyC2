import base64
import json
from app import app, db
from models import CommandQueue, Device
from double_ratchet import RatchetState, decrypt_from_device

with app.app_context():
    # Fetch row 594 directly
    row = CommandQueue.query.get(594)
    if not row:
        print("Row 594 not found!")
        exit(1)
        
    print(f"Loaded row {row.id}: device={row.device_id}, command={row.command}, blob_len={len(row.result_blob) if row.result_blob else 0}")
    
    if not row.result_blob:
        print("Result blob is empty.")
        exit(1)
        
    device = Device.query.filter_by(device_id=row.device_id).first()
    if not device:
        print(f"Device {row.device_id} not found!")
        exit(1)
        
    print(f"Found device {device.device_id}, loading ratchet state...")
    
    # Load state fresh
    state = RatchetState.from_dict(json.loads(device.ratchet_state))
    
    # Reconstruct AAD used by the client for ACKs: "<deviceId>|ack|<deliveryId>:<commandId>"
    aad = f"{row.device_id}|ack|{row.delivery_id}:{row.command_id}".encode('utf-8')
    print(f"Using AAD: {aad}")
    
    # Try decoding blob from base64 if it's stored as text/base64
    blob_bytes = row.result_blob
    if isinstance(blob_bytes, str):
        try:
            blob_bytes = base64.b64decode(blob_bytes)
        except Exception as e:
            print(f"Base64 decode note: {e}")
            blob_bytes = row.result_blob.encode('utf-8')

    print(f"Attempting decryption on {len(blob_bytes)} bytes...")
    try:
        plaintext = decrypt_from_device(state, blob_bytes, aad)
        print("\nSUCCESS! Decrypted Plaintext:")
        print(plaintext.decode('utf-8', errors='ignore'))
    except Exception as e:
        print(f"\nDecryption failed with exception: {e}")