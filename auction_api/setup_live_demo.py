import asyncio
import uuid
from app.auth.security import hash_password
from app.data.repositories import (
    APP_DATA_DIR,
    auction_state_store_for,
    category_repo,
    player_repo,
    team_repo,
    tournament_repo,
    user_repo,
)
from app.models.entities import AuctionState, Category, Player, Role, Team, Tournament, User


async def setup():
    print("Setting up 4-Team Live Auction Scenario...")

    # Clear existing users file to avoid hash mismatch
    (APP_DATA_DIR / "users.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "tournaments.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "teams.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "players.json").write_text("[]", encoding="utf-8")
    (APP_DATA_DIR / "categories.json").write_text("[]", encoding="utf-8")

    # 0. Create Admin User
    admin_user = User(
        id=str(uuid.uuid4()),
        email="admin@auction.local",
        password_hash=hash_password("admin123"),
        role=Role.ADMIN,
    )
    await user_repo.add(admin_user)
    print("Created Admin User: admin@auction.local / admin123")

    # 1. Create Tournament
    t = Tournament(
        id=str(uuid.uuid4()),
        name="IPL Premier Auction 2026",
        purse_per_team=100000000.0,
        auction_mode="mega",
        status="draft",
    )
    await tournament_repo.add(t)
    print(f"Created Tournament: {t.name} (ID: {t.id})")

    # 2. Create Category
    cat = Category(id=str(uuid.uuid4()), tournament_id=t.id, name="Star Players")
    await category_repo.add(cat)

    # 3. Create 4 Teams & Team Owners
    teams_data = [
        ("Chennai Super Kings", "csk@auction.app", "CSK2026"),
        ("Mumbai Indians", "mi@auction.app", "MI2026"),
        ("Royal Challengers Bengaluru", "rcb@auction.app", "RCB2026"),
        ("Kolkata Knight Riders", "kkr@auction.app", "KKR2026"),
    ]

    team_ids = []
    for name, email, code in teams_data:
        team = Team(
            id=str(uuid.uuid4()),
            tournament_id=t.id,
            name=name,
            purse_total=t.purse_per_team,
            join_code=code,
        )
        owner = User(
            id=str(uuid.uuid4()),
            email=email,
            password_hash=hash_password("team123"),
            role=Role.TEAM_OWNER,
            team_id=team.id,
        )
        await user_repo.add(owner)
        team.owner_user_id = owner.id
        await team_repo.add(team)
        team_ids.append(team.id)
        print(f"Created Team: {name} (Email: {email}, Pass: team123, Code: {code})")

    t.team_ids = team_ids
    t.category_ids = [cat.id]
    await tournament_repo.update(t)

    # 4. Create & Queue 4 Star Players
    players_data = [
        ("Virat Kohli", 20000000.0, 98),
        ("Jasprit Bumrah", 20000000.0, 97),
        ("Hardik Pandya", 15000000.0, 92),
        ("MS Dhoni", 20000000.0, 99),
    ]

    queued_ids = []
    for name, base_price, rating in players_data:
        p = Player(
            id=str(uuid.uuid4()),
            tournament_id=t.id,
            name=name,
            category_id=cat.id,
            base_price=base_price,
            rating=rating,
        )
        await player_repo.add(p)
        queued_ids.append(p.id)
        print(f"Created Player: {name} (Base Price: Rs.{base_price:,.0f})")

    state_store = auction_state_store_for(t.id)
    await state_store.save(AuctionState(tournament_id=t.id, player_queue=queued_ids))
    print("\nSUCCESS: 4-Team Live Auction setup completed successfully!")

if __name__ == "__main__":
    asyncio.run(setup())
