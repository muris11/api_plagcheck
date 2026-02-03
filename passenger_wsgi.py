"""
Passenger WSGI Entry Point for cPanel Python App
=================================================
This file is required for cPanel's Passenger to run FastAPI.
Place this file in the root of your backend directory on cPanel.

IMPORTANT: Update the paths below to match your cPanel structure!
"""
import sys
import os

# ============================================================
# CONFIGURATION - UPDATE THESE PATHS FOR YOUR CPANEL!
# ============================================================

# Path to your backend application folder on cPanel
# Example: /home/yourusername/backend
APP_PATH = os.path.dirname(os.path.abspath(__file__))

# Path to your virtual environment on cPanel
# Example: /home/yourusername/virtualenv/backend/3.10/lib/python3.10/site-packages
# Leave empty if using cPanel's automatic venv
VENV_SITE_PACKAGES = ""

# ============================================================
# DO NOT MODIFY BELOW THIS LINE
# ============================================================

# Add app path to Python path
if APP_PATH not in sys.path:
    sys.path.insert(0, APP_PATH)

# Add virtual environment site-packages if specified
if VENV_SITE_PACKAGES and VENV_SITE_PACKAGES not in sys.path:
    sys.path.insert(0, VENV_SITE_PACKAGES)

# Set environment variables
os.environ.setdefault('ENV', 'production')

# Import FastAPI app
from app.main import app

# Passenger expects an 'application' variable
# For ASGI apps like FastAPI, we need an adapter
# cPanel's Passenger should handle this automatically for Python apps
application = app
