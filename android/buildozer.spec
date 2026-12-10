[app]

title = Smart Document Analyzer
package.name = smartdocumentanalyzer
package.domain = org.philipkhoswe

source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,atlas
icon.filename = %(source.dir)s/icon.png
source.exclude_dirs = tests,__pycache__

version = 1.4.0

requirements = python3,kivy,pypdf==7.2.0

orientation = portrait
fullscreen = 0

android.api = 35
android.minapi = 27
android.ndk = 28c
android.archs = arm64-v8a
android.accept_sdk_license = True
android.sdk_path = ~/.android/sdk
android.skip_update = True

p4a.branch = master
p4a.bootstrap = sdl2

android.allow_backup = False

[buildozer]

log_level = 2
warn_on_root = 1
