import json
from pathlib import Path

APP_DATA_DIR = Path(__file__).resolve().parent / "app" / "app_data"

def clear_data():
    print(f"Cleaning dummy data in {APP_DATA_DIR}...")
    
    # 1. Clear JSON repositories
    (APP_DATA_DIR / "tournaments.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "teams.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "players.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "categories.json").write_text("[]", encoding="utf-8")
    
    # 2. Reset users.json to keep only admin@auction.local
    users_path = APP_DATA_DIR / "users.json"
    if users_path.exists():
        users = json.loads(users_path.read_text(encoding="utf-8"))
        admin_users = [u for u in users if u.get("email") == "admin@auction.local"]
        users_path.write_text(json.dumps(admin_users, indent=2), encoding="utf-8")
        print(f"Preserved {len(admin_users)} admin user(s) in users.json.")
        
    # 3. Remove all auctionstate_*.json and bids_*.json
    for file in APP_DATA_DIR.glob("auctionstate_*.json"):
        file.unlink()
        print(f"Deleted {file.name}")
        
    for file in APP_DATA_DIR.glob("bids_*.json"):
        file.unlink()
        print(f"Deleted {file.name}")
        
    print("Dummy data cleared successfully!")

if __name__ == "__main__":
    clear_data()
