#!/usr/bin/env bash
# Set up DocuMind in Google Cloud Shell (https://shell.cloud.google.com). Needs no payment card.
#
#     bash cloud_shell.sh
#
# Run it at the start of EVERY session: Cloud Shell only keeps your home folder, so the database
# program must be started again each time. The data itself is kept in ~/.documind. The first run
# takes some minutes, later runs are quick.
set -euo pipefail

project="$HOME/documind-idp"
private="$HOME/.documind"
mkdir -p "$private"
chmod 700 "$private"

say() { printf '\n== %s\n' "$1"; }

say "1/6 The code"
if [ -d "$project/.git" ]; then
    echo "Already here."
else
    git clone --quiet "${DOCUMIND_REPO:-https://github.com/suyogkadam1996/documind-idp}" "$project"
fi

say "2/6 Your two AI keys"
if [ -f "$private/env" ]; then
    echo "Already saved."
else
    echo "Paste each key and press Enter. You won't see it while you paste, that's normal."
    read -rsp "GROQ_API_KEY: " groq; echo
    read -rsp "LLM_API_KEY (the Gemini key): " gemini; echo
    [ -n "$groq" ] && [ -n "$gemini" ] || { echo "A key was empty. Run the script again."; exit 1; }
    # Only you can read this file, and it is outside the project, so it can't reach GitHub.
    (umask 077; printf 'export GROQ_API_KEY=%q\nexport LLM_API_KEY=%q\n' "$groq" "$gemini" > "$private/env.new")
    cat >> "$private/env.new" <<'ENV'
export DATABASE_URL=postgresql://documind:documind@localhost:5432/documind
export PIP_NO_CACHE_DIR=1
[ -f "$HOME/documind-idp/.venv/bin/activate" ] && . "$HOME/documind-idp/.venv/bin/activate"
ENV
    mv "$private/env.new" "$private/env"
    echo "Saved."
fi
# Every new terminal reads the settings by itself.
line='[ -f "$HOME/.documind/env" ] && . "$HOME/.documind/env"'
touch "$HOME/.bashrc"
grep -qxF "$line" "$HOME/.bashrc" || printf '\n%s\n' "$line" >> "$HOME/.bashrc"

say "3/6 The libraries"
cd "$project"
[ -x .venv/bin/python ] || python3 -m venv .venv
set +u; . "$private/env"; . .venv/bin/activate; set -u
pip install --quiet --disable-pip-version-check -r requirements.txt
echo "Ready."

say "4/6 The database"
if ! docker ps --format '{{.Names}}' | grep -qx documind-db; then
    docker rm -f documind-db >/dev/null 2>&1 || true
    docker run -d --name documind-db -p 127.0.0.1:5432:5432 \
        -e POSTGRES_USER=documind -e POSTGRES_PASSWORD=documind -e POSTGRES_DB=documind \
        -v "$private/database:/var/lib/postgresql/data" pgvector/pgvector:pg16 >/dev/null
fi
for attempt in $(seq 1 30); do
    python -c 'import os, psycopg; psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=2).close()' 2>/dev/null && break
    [ "$attempt" = 30 ] && { echo "The database doesn't answer:"; docker logs --tail 15 documind-db; exit 1; }
    sleep 2
done
python scripts/setup_database.py

say "5/6 Saving to GitHub"
# A key only for this one project. GitHub gets the public half; the private half stays here.
key="$private/github_key"
[ -f "$key" ] || ssh-keygen -q -t ed25519 -N "" -C "documind cloud shell" -f "$key"
git config core.sshCommand "ssh -i $key -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new"
git remote set-url --push origin git@github.com:suyogkadam1996/documind-idp.git
# The same name as in the earlier commits.
git config user.name >/dev/null || git config user.name "$(git log -1 --format=%an)"
git config user.email >/dev/null || git config user.email "$(git log -1 --format=%ae)"
if git push --dry-run --quiet 2>/dev/null; then
    echo "Works."
else
    echo "Not connected yet. Open https://github.com/suyogkadam1996/documind-idp/settings/keys/new"
    echo "Title: cloud shell. Tick 'Allow write access'. Paste this whole line as the key:"
    echo
    cat "$key.pub"
fi
# Next time, the newest version of this script starts.
cmp -s scripts/cloud_shell.sh "$HOME/cloud_shell.sh" || cp scripts/cloud_shell.sh "$HOME/cloud_shell.sh.new"
[ -f "$HOME/cloud_shell.sh.new" ] && mv "$HOME/cloud_shell.sh.new" "$HOME/cloud_shell.sh"

say "6/6 This computer"
free -h | sed -n '1,2p'
df -h "$HOME" | sed -n '1,2p'

echo
echo "DONE. Now type:  source ~/.bashrc && cd ~/documind-idp"
