"""Checks the dashboard's data against the project's 20 MB limit and GitHub's file limits.
Run before committing:  python check_size.py"""
import os, subprocess, sys

LIMIT_MB = 20          # project requirement: data shipped with the app
GITHUB_WARN_MB, GITHUB_MAX_MB = 50, 100
HERE = os.path.dirname(os.path.abspath(__file__))

def ignored(path):
    """True if git would ignore the file (falls back to the .gitignore patterns we know if git isn't set up)."""
    try:
        r = subprocess.run(["git", "check-ignore", "-q", path], cwd=HERE, capture_output=True)
        if r.returncode in (0, 1): return r.returncode == 0
    except FileNotFoundError:
        pass
    name = os.path.basename(path)
    return ("_zhvi_" in name or "_zori_" in name or "__pycache__" in path or name.endswith(".pyc")
            or name in {"zip_snapshots.csv", "hv_metro_year.csv", "us_counties.geojson", "state_yoy.csv",
                        "home_value_history.csv", "hv_state_year.csv"})

data_total, repo_total, big, skipped = 0, 0, [], []
for root, dirs, files in os.walk(HERE):
    dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", ".venv", "venv"}]
    for f in files:
        p = os.path.join(root, f); rel = os.path.relpath(p, HERE); mb = os.path.getsize(p) / 1e6
        if ignored(rel): skipped.append((rel, mb)); continue
        repo_total += mb
        if rel.startswith("data" + os.sep): data_total += mb
        if mb >= GITHUB_WARN_MB: big.append((rel, mb))

print(f"Data shipped with the app : {data_total:6.2f} MB  (limit {LIMIT_MB} MB)  ->  {'OK' if data_total <= LIMIT_MB else 'TOO BIG'}")
print(f"Everything committed      : {repo_total:6.2f} MB")
for rel, mb in big:
    print(f"  ! {rel}: {mb:.1f} MB  ({'over GitHub limit' if mb >= GITHUB_MAX_MB else 'GitHub will warn'})")
if skipped:
    print(f"Ignored by .gitignore (stays on your computer): {len(skipped)} files, {sum(m for _, m in skipped):.1f} MB")
sys.exit(0 if data_total <= LIMIT_MB and not [b for b in big if b[1] >= GITHUB_MAX_MB] else 1)
