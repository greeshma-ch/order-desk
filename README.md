# Order Desk

A human-in-the-loop voice order desk for small food businesses (bakeries, cafes, restaurants) in Tier-3 towns like Agartala.

## Setup

```bash
# 1. Create and activate a virtual environment at the repository root
python -m venv .venv

# Activate environment:
# Windows (cmd / PowerShell):
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2. Install backend dependencies
pip install -r backend/requirements.txt

# 3. Install frontend dependencies
cd frontend && npm install && cd ..

# 4. Verify installation
make check   # or .\make.cmd check on Windows
```

