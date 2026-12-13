@echo off
pip install -r requirements.txt pyinstaller
pyinstaller --noconsole --onefile --name Borderless --icon icon.ico --add-data "icon.png;." main.py
