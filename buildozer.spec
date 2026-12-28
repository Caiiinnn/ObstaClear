[app]

android.enable_androidx = True

android.add_resources = android_src/res
android.apptheme = @style/ObstaClearTheme

android.add_src = android_src

android.extra_manifest_application_arguments = %(source.dir)s/android_src/manifest_application_arguments.xml

android.gradle_dependencies = com.microsoft.onnxruntime:onnxruntime-android:1.23.0,androidx.camera:camera-core:1.4.2,androidx.camera:camera-camera2:1.4.2,androidx.camera:camera-lifecycle:1.4.2

title = ObstaClear
package.name = obstaclear
package.domain = org.obstaclear

icon.filename = assets/branding/obstaclear_logo.png

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,onnx,ttf
source.exclude_dirs = venv,.git,__pycache__

version = 0.9.0

requirements = python3,kivy,numpy,opencv

orientation = portrait
fullscreen = 0
android.presplash_color = #040C29

android.api = 36
android.minapi = 24
android.ndk = 29
android.archs = arm64-v8a
android.permissions = CAMERA, INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE, CHANGE_WIFI_STATE, CHANGE_NETWORK_STATE, (name=android.permission.NEARBY_WIFI_DEVICES;usesPermissionFlags=neverForLocation), (name=android.permission.ACCESS_FINE_LOCATION;maxSdkVersion=32)

android.accept_sdk_license = True
android.release_artifact = apk

p4a.branch = develop
p4a.local_recipes = ./p4a_recipes

[buildozer]

log_level = 2
warn_on_root = 1
