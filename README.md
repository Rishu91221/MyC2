# C2 Server

Full-stack command-and-control server with an Android implant, operator
dashboard, provisioning flow, and production deployment.

## Quick start (development, Windows-friendly)

    python build_project.py     # (already done if you extracted from parts)
    cd c2
    python run_dev.py

Then open http://127.0.0.1:5000/ui/login and use the admin key from
`admin_key.txt`.

## Provision a device

    python manage_provision.py new device_demo01

## Build the Android APK

    cd android-implant
    ./gradlew assembleRelease

## Deployment

See `deploy/README.md`.

## Tests

    pip install pytest pytest-cov pytest-xdist locust
    pytest tests/ -v
"# MyMDM" 
# MyC2
# MyC2
