import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

import requests



# -----------------------------
# Configuration
# -----------------------------
BASE_URL = "https://api.github.com"

OWNER = "octocat"
REPO = "Spoon-Knife"

PER_PAGE = 100

RAW_DATA_DIR = Path("data/raw")


# -----------------------------
# API request helper
# -----------------------------

def github_get(endpoint, params=None):
    """
    Send a GET request to GitHub API.
    Handles timeout and HTTP errors.
    """

    url = f"{BASE_URL}{endpoint}"

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response


# -----------------------------
# Get repository
# -----------------------------

def get_repository(owner, repo):
    """
    Retrieve repository metadata.
    """

    response = github_get(
        f"/repos/{owner}/{repo}"
    )

    return response.json()


# -----------------------------
# Get commits with pagination
# -----------------------------

def get_commits(owner, repo, per_page=100):
    """
    Retrieve all commits using GitHub pagination.
    """

    all_commits = []

    page = 1

    while True:

        params = {
            "page": page,
            "per_page": per_page
        }

        response = github_get(
            f"/repos/{owner}/{repo}/commits",
            params=params
        )

        commits = response.json()

        # Stop when GitHub returns an empty page
        if not commits:
            break

        all_commits.extend(commits)

        print(
            f"Downloaded page {page}: "
            f"{len(commits)} commits"
        )

        # GitHub sends pagination information
        # through the Link response header.
        if "next" not in response.links:
            break

        page += 1

    return all_commits

# -----------------------------
# Create ingestion metadata
# -----------------------------

def create_metadata(
    endpoint,
    owner,
    repo,
    record_count
):
    """
    Create metadata describing the API ingestion.
    """

    return {
        "source": "github_rest_api",
        "endpoint": endpoint,
        "owner": owner,
        "repository": repo,
        "ingestion_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "record_count": record_count
    }


# -----------------------------
# Generate deterministic filename
# -----------------------------

def generate_file_name(owner, repo, dataset):
    """
    Generate a deterministic filename.

    Same owner/repo/dataset combination
    produces the same filename. using hashlib.md5 we do file_hash using the key and it represents binary code. 
    hexdigest :8 pick only the 1st 8 characters instead of all 32. 
    """

    key = f"{owner}/{repo}/{dataset}"

    file_hash = hashlib.md5(
        key.encode()
    ).hexdigest()[:8]

    return f"{dataset}_{owner}_{repo}_{file_hash}.json"


# -----------------------------
# Save raw JSON
# -----------------------------

def save_raw_json(
    data,
    metadata,
    owner,
    repo,
    dataset
):
    """
    Save raw API response and ingestion
    metadata to the raw data directory.
    """

    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_name = generate_file_name(
        owner,
        repo,
        dataset
    )

    file_path = RAW_DATA_DIR / file_name

    # Avoid downloading/writing the same dataset
    # repeatedly if the raw file already exists.
    if file_path.exists():

        print(
            f"File already exists. "
            f"Skipping: {file_path}"
        )

        return file_path

    output = {
        "metadata": metadata,
        "data": data
    }

    with open(
        file_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"Raw data written to: {file_path}"
    )

    return file_path


# -----------------------------
# Main pipeline
# -----------------------------

if __name__ == "__main__":

    print(
        f"Starting GitHub ingestion: "
        f"{OWNER}/{REPO}"
    )

    # -------------------------
    # Repository API
    # -------------------------

    repo_data = get_repository(
        OWNER,
        REPO
    )

    repo_metadata = create_metadata(
        endpoint=f"/repos/{OWNER}/{REPO}",
        owner=OWNER,
        repo=REPO,
        record_count=1
    )

    save_raw_json(
        data=repo_data,
        metadata=repo_metadata,
        owner=OWNER,
        repo=REPO,
        dataset="repository"
    )

    # -------------------------
    # Commits API
    # -------------------------

    commits = get_commits(
        OWNER,
        REPO,
        per_page=PER_PAGE
    )

    commits_metadata = create_metadata(
        endpoint=f"/repos/{OWNER}/{REPO}/commits",
        owner=OWNER,
        repo=REPO,
        record_count=len(commits)
    )

    save_raw_json(
        data=commits,
        metadata=commits_metadata,
        owner=OWNER,
        repo=REPO,
        dataset="commits"
    )

    print("\nIngestion completed.")

    print(
        f"Repository records: 1"
    )

    print(
        f"Commit records: {len(commits)}"
    )