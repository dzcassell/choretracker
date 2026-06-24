# ChoreTracker

A simple web app for tracking one person's chores to earn money. The **boss**
configures the pay rate and who's being tracked, adds chores, marks them
complete/open, and grades the work 1–5 stars. The tracked person sees their
chore list and how much they've earned.

## How pay works

For each chore that is **completed and graded**:

```
payout = pay_rate × estimated_hours × (stars ÷ 5)
```

So a 2-hour chore at $10/hr graded 4 stars pays `10 × 2 × 0.8 = $16.00`.
A completed-but-ungraded chore earns $0 until the boss grades it.

## Boss mode

Click the ⚙️ gear in the top-right and enter the boss password
(default: `dickbulger`). Boss mode lets you:

- Set the **pay rate** and the **name of the person** being tracked
- Change the boss password
- **Add chores** (title, description, estimated hours)
- **Mark complete / reopen**, **grade** (1–5 stars), and **delete** chores

Click **Lock** to leave boss mode (read-only view for the tracked person).

## Run with Docker (Debian host)

```bash
git clone https://github.com/dzcassell/choretracker.git
cd choretracker
docker compose up -d --build
```

Then open `http://<host-ip>:8666`.

To update after pulling new changes:

```bash
git pull
docker compose up -d --build
```

Tail logs:

```bash
docker compose logs -f
```

The SQLite database is stored in the `choretracker-data` Docker volume, so your
settings and chores survive container restarts and rebuilds.

> **Security note:** Set a strong `SECRET_KEY` in `docker-compose.yml` and change
> the default boss password from the gear tab before real use. The password is a
> light gate, not strong security — don't expose this to the public internet.

## Run locally without Docker

```bash
pip install -r requirements.txt
CHORETRACKER_DB=./choretracker.db python app.py
```

Open `http://localhost:8666`.

## Configuration

| Env var          | Default                  | Purpose                                  |
|------------------|--------------------------|------------------------------------------|
| `CHORETRACKER_DB`| `/data/choretracker.db`  | Path to the SQLite database file         |
| `SECRET_KEY`     | `change-me-in-production`| Flask session signing key (set this!)    |
