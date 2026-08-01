import asyncio
import json
import uuid
from app.auth.security import hash_password
from app.data.repositories import (
    auction_state_store_for,
    category_repo,
    player_repo,
    team_repo,
    tournament_repo,
    user_repo,
)
from app.models.entities import AuctionState, Category, Player, Role, Team, Tournament, User


async def setup():
    print("Setting up 5-Team Live Auction Scenario...")

    t = Tournament(
        id=str(uuid.uuid4()),
        name="Live 5-Team Auction Demo",
        purse_per_team=100_000_000.0,
        auction_mode="mega",
        status="draft",
        timer_seconds=30,
        anti_snipe_seconds=4,
    )
    await tournament_repo.add(t)
    print(f"Created Tournament: {t.name} (ID: {t.id})")

    cat = Category(id=str(uuid.uuid4()), tournament_id=t.id, name="Star Players")
    await category_repo.add(cat)

    teams_data = [
        ("Chennai Super Kings", "csk@auction.app", "CSK2026"),
        ("Mumbai Indians", "mi@auction.app", "MI2026"),
        ("Royal Challengers Bengaluru", "rcb@auction.app", "RCB2026"),
        ("Kolkata Knight Riders", "kkr@auction.app", "KKR2026"),
        ("Gujarat Titans", "gt@auction.app", "GT2026"),
    ]

    team_ids = []
    credentials = []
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
        credentials.append({"team_name": name, "email": email, "password": "team123", "team_id": team.id})
        print(f"Created Team: {name} (Email: {email}, Pass: team123, Code: {code})")

    t.team_ids = team_ids
    t.category_ids = [cat.id]
    await tournament_repo.update(t)

    players_data = [
        ("Virat Kohli", 20_000_000.0, 98),
        ("Jasprit Bumrah", 20_000_000.0, 97),
        ("Hardik Pandya", 15_000_000.0, 92),
        ("MS Dhoni", 20_000_000.0, 99),
        ("Rohit Sharma", 18_000_000.0, 96),
        ("Rashid Khan", 17_000_000.0, 95),
        ("Suryakumar Yadav", 14_000_000.0, 93),
        ("KL Rahul", 13_000_000.0, 90),
        ("Ravindra Jadeja", 16_000_000.0, 94),
        ("Shubman Gill", 12_000_000.0, 91),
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
    print("\nSUCCESS: 5-Team Live Auction setup completed successfully!")

    demo_info = {
        "tournament_id": t.id,
        "admin_email": "admin@auction.local",
        "admin_password": "admin123",
        "teams": credentials,
    }
    with open("live_demo_5teams.json", "w") as f:
        json.dump(demo_info, f, indent=2)
    print("Wrote live_demo_5teams.json")


if __name__ == "__main__":
    asyncio.run(setup())
