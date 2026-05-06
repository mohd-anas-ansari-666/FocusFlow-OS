# focusflow.spec
# Build standalone app: pyinstaller focusflow.spec

import os
ROOT = os.path.abspath('.')

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[ROOT],
    binaries=[],
    datas=[
        ('ui/templates', 'ui/templates'),
        ('ui/static', 'ui/static'),
    ],
    hiddenimports=[
        'flask_socketio',
        'engineio',
        'socketio',
        'eventlet',
        'eventlet.hubs',
        'eventlet.hubs.epolls',
        'eventlet.hubs.kqueue',
        'eventlet.hubs.selects',
        'eventlet.support',
        'dns',
        'dns.resolver',
        'plyer.platforms.macosx.notification',
        'plyer.platforms.linux.notification',
        'plyer.platforms.win.notification',
        'APScheduler',
        'sqlalchemy.dialects.sqlite',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FocusFlow',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,   # No terminal window on Windows
    icon=None,       # Add icon=path_to_icon.ico for custom icon
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='FocusFlow',
)
