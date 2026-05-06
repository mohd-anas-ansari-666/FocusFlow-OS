"""
FocusFlow — Package Setup
Build with: python setup.py build (cx_Freeze)
Or PyInstaller: pyinstaller focusflow.spec
"""
from setuptools import setup, find_packages

setup(
    name="focusflow",
    version="1.0.0",
    description="Automated personal productivity system",
    author="You",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "flask>=3.0",
        "flask-socketio>=5.3",
        "psutil>=5.9",
        "pynput>=1.7",
        "schedule>=1.2",
        "plyer>=2.1",
        "SQLAlchemy>=2.0",
        "APScheduler>=3.10",
        "python-dotenv>=1.0",
        "eventlet>=0.35",
    ],
    entry_points={
        "console_scripts": [
            "focusflow=main:main",
        ],
    },
)
