#!/usr/bin/env python3
"""
FocusFlow — Autostart Installer
Installs FocusFlow to run automatically on login for macOS, Linux, and Windows.
"""
import os
import sys
import platform
import subprocess
import stat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYTHON = sys.executable
MAIN   = os.path.join(ROOT, "main.py")
APP_NAME = "FocusFlow"


def install_macos():
    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.focusflow.app</string>
    <key>ProgramArguments</key>
    <array>
        <string>{PYTHON}</string>
        <string>{MAIN}</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
    <key>StandardOutPath</key>
    <string>{ROOT}/data/stdout.log</string>
    <key>StandardErrorPath</key>
    <string>{ROOT}/data/stderr.log</string>
    <key>WorkingDirectory</key>
    <string>{ROOT}</string>
</dict>
</plist>"""
    plist_dir  = os.path.expanduser("~/Library/LaunchAgents")
    plist_path = os.path.join(plist_dir, "com.focusflow.app.plist")
    os.makedirs(plist_dir, exist_ok=True)
    with open(plist_path, "w") as f:
        f.write(plist_content)
    subprocess.run(["launchctl", "load", plist_path])
    print(f"✓ macOS LaunchAgent installed: {plist_path}")
    print("  FocusFlow will start automatically on next login.")


def install_linux():
    autostart_dir = os.path.expanduser("~/.config/autostart")
    os.makedirs(autostart_dir, exist_ok=True)
    desktop_entry = f"""[Desktop Entry]
Type=Application
Name={APP_NAME}
Exec={PYTHON} {MAIN}
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
Comment=Personal productivity tracker
"""
    path = os.path.join(autostart_dir, "focusflow.desktop")
    with open(path, "w") as f:
        f.write(desktop_entry)
    os.chmod(path, stat.S_IRWXU | stat.S_IRGRP | stat.S_IROTH)
    print(f"✓ Linux autostart entry installed: {path}")
    print("  FocusFlow will start automatically on next login (GNOME/KDE/XFCE).")

    # Also create a systemd user service as alternative
    systemd_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(systemd_dir, exist_ok=True)
    service = f"""[Unit]
Description=FocusFlow Productivity Tracker
After=graphical-session.target

[Service]
Type=simple
ExecStart={PYTHON} {MAIN}
WorkingDirectory={ROOT}
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
"""
    svc_path = os.path.join(systemd_dir, "focusflow.service")
    with open(svc_path, "w") as f:
        f.write(service)
    print(f"  systemd service also installed: {svc_path}")
    print("  Enable with: systemctl --user enable focusflow && systemctl --user start focusflow")


def install_windows():
    import winreg
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0, winreg.KEY_SET_VALUE
    )
    cmd = f'"{PYTHON}" "{MAIN}"'
    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
    winreg.CloseKey(key)
    print(f"✓ Windows Registry Run key set: {APP_NAME}")
    print("  FocusFlow will start automatically on next login.")


def uninstall():
    os_name = platform.system()
    if os_name == "Darwin":
        path = os.path.expanduser("~/Library/LaunchAgents/com.focusflow.app.plist")
        subprocess.run(["launchctl", "unload", path], capture_output=True)
        if os.path.exists(path):
            os.remove(path)
            print("✓ macOS LaunchAgent removed")
    elif os_name == "Linux":
        path = os.path.expanduser("~/.config/autostart/focusflow.desktop")
        if os.path.exists(path):
            os.remove(path)
            print("✓ Linux autostart entry removed")
    elif os_name == "Windows":
        import winreg
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE
            )
            winreg.DeleteValue(key, APP_NAME)
            winreg.CloseKey(key)
            print("✓ Windows Registry Run key removed")
        except FileNotFoundError:
            print("Not installed in registry")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "install"
    os_name = platform.system()

    if action == "uninstall":
        uninstall()
        sys.exit(0)

    print(f"Installing FocusFlow autostart for {os_name}...")
    if os_name == "Darwin":
        install_macos()
    elif os_name == "Linux":
        install_linux()
    elif os_name == "Windows":
        install_windows()
    else:
        print(f"⚠ Unsupported OS: {os_name}. Manual setup required.")
        print(f"  Run on startup: {PYTHON} {MAIN}")
