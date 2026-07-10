# config.py

import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'tms_secret_key_2024')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE = os.path.join(BASE_DIR, 'instance', 'database.db')
    SESSION_PERMANENT = False
    SESSION_TYPE = 'filesystem'