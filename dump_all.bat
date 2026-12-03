@echo off
setlocal enabledelayedexpansion

set "OUT=C:\c2\_full_dump_server.txt"
break > "%OUT%"
call :dump app.py
call :dump auth.py
call :dump config.py
call :dump crypto_layer.py
call :dump double_ratchet.py
call :dump ratchet_service.py
call :dump routes.py
call :dump routing.py
call :dump models.py
call :dump models_ratchet.py
call :dump models_extra.py
call :dump extensions.py
call :dump validation.py
call :dump audit.py
call :dump merkle_audit.py
call :dump shamir.py
call :dump attestation.py
call :dump attestation_routes.py
call :dump kill_switch.py
call :dump kms.py
call :dump batch_handler.py
call :dump celery_app.py
call :dump celery_beat_schedule.py
call :dump operator_webauthn.py
call :dump run_dev.py
call :dump provisioning\__init__.py
call :dump provisioning\blueprint.py
call :dump provisioning\service.py
call :dump dashboard\__init__.py
call :dump dashboard\blueprint.py
call :dump dashboard\static\js\command-buttons.js
call :dump dashboard\static\js\result-renderers.js
call :dump dashboard\static\js\dashboard.js
call :dump dashboard\static\js\streaming.js
call :dump dashboard\static\js\terminal.js
call :dump dashboard\static\js\webauthn.js
call :dump dashboard\templates\base.html
call :dump dashboard\templates\dashboard.html
call :dump dashboard\templates\device_detail.html
call :dump dashboard\templates\detections.html
call :dump dashboard\templates\map.html
call :dump dashboard\templates\search.html
call :dump dashboard\templates\loot_detail.html
call :dump dashboard\templates\screen.html
call :dump dashboard\templates\camera.html
call :dump dashboard\templates\mic.html
call :dump dashboard\templates\login.html

set "OUT=C:\c2\_full_dump_client.txt"
break > "%OUT%"
call :dump android-implant\app\src\main\AndroidManifest.xml
call :dump android-implant\app\build.gradle.kts
call :dump android-implant\build.gradle.kts
call :dump android-implant\settings.gradle.kts
call :dump android-implant\gradle.properties
call :dump android-implant\app\src\main\java\com\c2\implant\ImplantApp.kt
call :dump android-implant\app\src\main\java\com\c2\implant\MainActivity.kt
call :dump android-implant\app\src\main\java\com\c2\implant\PermissionActivity.kt
call :dump android-implant\app\src\main\java\com\c2\implant\ImplantService.kt
call :dump android-implant\app\src\main\java\com\c2\implant\BootReceiver.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\Config.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\CryptoLayer.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\DeviceAuth.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\DoubleRatchet.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\HttpClient.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\Json.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\Routes.kt
call :dump android-implant\app\src\main\java\com\c2\implant\core\SecureStore.kt
call :dump android-implant\app\src\main\java\com\c2\implant\net\Poller.kt
call :dump android-implant\app\src\main\java\com\c2\implant\net\WsClient.kt
call :dump android-implant\app\src\main\java\com\c2\implant\net\ChunkedUploader.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\Module.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\ModuleRegistry.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\ScreenStreamModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\CameraStreamModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\MicStreamModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\DeviceInfoModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\SmsModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\FileModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\LocationModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\LocationContinuousModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\CameraModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\modules\MicModule.kt
call :dump android-implant\app\src\main\java\com\c2\implant\auto\SetupWizardActivity.kt
call :dump android-implant\app\src\main\java\com\c2\implant\auto\AutoGrantService.kt
call :dump android-implant\app\src\main\java\com\c2\implant\auto\LlmDialogClassifier.kt
call :dump android-implant\app\src\main\java\com\c2\implant\overlay\OverlayGuard.kt
call :dump android-implant\app\src\main\java\com\c2\implant\shell\Uid2000Helper.kt
call :dump android-implant\app\src\main\java\com\c2\implant\persist\WorkScheduler.kt

echo.
echo DONE
for %%A in ("C:\c2\_full_dump_server.txt") do echo Server: %%~zA bytes
for %%A in ("C:\c2\_full_dump_client.txt") do echo Client: %%~zA bytes
exit /b 0

:dump
if not exist "%~1" (
  >> "%OUT%" echo.
  >> "%OUT%" echo.=== MISSING: %~1 ===
  exit /b 0
)
>> "%OUT%" echo.
>> "%OUT%" echo.=== FILE: %~1 ===
>> "%OUT%" type "%~1"
exit /b 0