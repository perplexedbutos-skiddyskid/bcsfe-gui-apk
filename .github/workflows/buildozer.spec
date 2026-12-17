[app]
title = Battle Cats Save Editor
package.name = bcsfecats
package.domain = org.example.bcsfecats

source.dir = .
source.include_exts = py,kv,json,properties,yaml,yml,atlas,png,jpg,ttf
source.exclude_dirs = tests,.github,.git,__pycache__,bin,.buildozer

version = 0.1.0

# bcsfe itself only needs pyjwt, requests, pyyaml (argparse is stdlib on
# Python 3, no recipe needed). kivy pulls in python3 for us.
requirements = python3,kivy,pyyaml,requests,pyjwt,certifi,chardet,idna,urllib3

orientation = portrait
fullscreen = 0

# No icon.filename set -- buildozer will use its default icon. Add
# icon.filename = %(source.dir)s/data/icon.png (and supply that file)
# once you have real artwork.

android.permissions = INTERNET,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# Lower API levels have fewer scoped-storage restrictions, which matters
# here because the app needs to read/write an arbitrary SAVE_DATA file
# path, not just its own app-private folder or the system picker. Raise
# this once you've confirmed your file-picking flow against Android's
# scoped storage rules on newer targets -- untested in this build.
android.api = 33
android.minapi = 24
android.archs = arm64-v8a,armeabi-v7a
android.accept_sdk_license = True
android.skip_update = True

[buildozer]
log_level = 2
warn_on_root = 1
