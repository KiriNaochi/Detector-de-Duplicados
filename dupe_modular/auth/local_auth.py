import json
import os

AUTH_FILE = "auth.json"

def save_auth(user_id, username):
    with open(AUTH_FILE, "w") as f:
        json.dump({
            "authenticated": True,
            "user_id": user_id,
            "username": username
        }, f)

def is_authenticated():
    if os.path.exists(AUTH_FILE):
        with open(AUTH_FILE, "r") as f:
            data = json.load(f)
            return data.get("authenticated", False)
    return False

def get_auth_data():
    if not os.path.exists(AUTH_FILE):
        return None
    with open(AUTH_FILE, "r") as f:
        return json.load(f)

def clear_auth():
    if os.path.exists(AUTH_FILE):
        os.remove(AUTH_FILE)
