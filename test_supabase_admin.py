import os
import requests
from dotenv import load_dotenv

load_dotenv(".env")
url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

headers = {
    "apikey": key,
    "Authorization": f"Bearer {key}",
    "Content-Type": "application/json"
}

# Test 1: Check Auth users endpoint
r_users = requests.get(f"{url}/auth/v1/admin/users", headers=headers)
print("Auth Admin Users status:", r_users.status_code)
if r_users.status_code == 200:
    print("Auth working cleanly! Existing users count:", len(r_users.json().get("users", [])))

# Test 2: Check REST tables
r_tables = requests.get(f"{url}/rest/v1/", headers=headers)
print("REST Root OpenAPI definition status:", r_tables.status_code)
