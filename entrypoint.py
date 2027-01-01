"""
This is hardcoded for Twisted review labels management.
"""

import os
import re
import json
import urllib.error
import urllib.request

### available configuration ###

TWISTED_CONTRIBUTORS_TEAM = "twisted-contributors"
RE_NEEDS_REVIEW = (
    r".*"
    r"((needs{0,1}[\-_]|please[ \-])review)|"
    r"(review[ \-]please)"
    r".*"
)

RE_NEEDS_CHANGES = r".*needs{0,1}[\-_]changes{0,1}.*"

### end of configuration ###

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_EVENT_PATH = os.environ.get("GITHUB_EVENT_PATH", "")
API_URL = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "twisted/github-actions-hook")

if not GITHUB_EVENT_PATH:
    raise RuntimeError(
        "GITHUB_EVENT_PATH is not set. "
        "For manual testing you can set it to one of the files from ./test-events/"
    )

if not GITHUB_TOKEN:
    raise RuntimeError(
        "GITHUB_TOKEN is not set. "
        "For manual testing you can set it to a personal access token."
    )

with open(GITHUB_EVENT_PATH, "r", encoding="utf-8") as stream:
    eventData = json.load(stream)


def github_api(endpoint: str, method: str = "GET", data: dict = None):
    """
    Helper to make a GitHub API request.
    """
    url = f"{API_URL}/{endpoint.lstrip('/')}"

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "twisted-gh-hooks",
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Content-Type": "application/json",
    }

    body = json.dumps(data).encode("utf-8") if data is not None else None

    print(f"{method}: {url}")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)

    raw = b""
    try:
        with urllib.request.urlopen(req) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        raise RuntimeError(f"GitHub API Error {e.code}: {error_body}") from e

    return json.loads(raw) if raw else None


def handle_pr_comment(event):
    """
    Do the label management for PR reviews.
    """
    action = event.get("action", "missing")
    review = event.get("review") or {}
    comment = event.get("comment") or {}
    is_pr_comment = (
        action == "created" and comment and "pull_request" in event.get("issue", {})
    )
    is_pr_review = action == "submitted" and review and "pull_request" in event

    if not (is_pr_comment or is_pr_review):
        print("Not a PR comment.")
        return

    # When there is no message, the event uses None, so we default to an empty string.
    if is_pr_review:
        message = review["body"] or ""
        number = event["pull_request"]["number"]
    else:
        message = comment["body"] or ""
        number = event["issue"]["number"]

    current_labels = get_labels(event)
    if is_needs_review(message):
        set_needs_review(number, current_labels)
        return

    if is_needs_changes(message, review):
        set_needs_changes(number, current_labels)
        return

    if is_pr_review and is_needs_merge(review):
        set_needs_merge(number, current_labels)
        return

    print("Nothing done")


def is_needs_changes(message: str, review: dict) -> bool:
    """
    Return true if message has the marker for needs changes or is a
    review indicates a needs changes request.
    """
    for line in message.splitlines():
        if re.match(RE_NEEDS_CHANGES, line, re.IGNORECASE):
            return True
    if review.get("state") == "changes_requested":
        return True
    return False


def is_needs_review(message: str) -> bool:
    """
    Return true if message has the marker for needs review.
    """
    for line in message.splitlines():
        if re.match(RE_NEEDS_REVIEW, line, re.IGNORECASE):
            return True
    return False


def is_needs_merge(review: dict) -> bool:
    """
    Return true this is an approved review.
    """
    if review.get("state") == "approved":
        return True
    return False


def set_needs_review(number: int, current_labels: set[str]):
    """
    Update labels for needs-review state.
    """
    set_labels(number, get_needs_review_labels(current_labels))
    request_review(number)
    print("Set to needs-review")


def set_needs_changes(number: int, current_labels: set[str]):
    """
    Update labels for needs-changes state.
    """
    set_labels(number, get_needs_changes_labels(current_labels))
    remove_review_request(number)
    print("Set to needs-changes")


def set_needs_merge(number: int, current_labels: set[str]):
    """
    Update labels for needs-merge state.
    """
    set_labels(number, get_needs_merge_labels(current_labels))
    print("Set to needs-merge")


def get_needs_review_labels(current_labels: set[str]) -> set[str]:
    """
    Keep existing labels, remove needs-merge or needs-changes and set needs-review.
    """
    labels = set(current_labels)
    labels.discard("needs-merge")
    labels.discard("needs-changes")
    labels.add("needs-review")
    return labels


def get_needs_changes_labels(current_labels: set[str]) -> set[str]:
    """
    Keep existing labels, remove needs-merge or needs-review and set needs-changes.
    """
    labels = set(current_labels)
    labels.discard("needs-merge")
    labels.discard("needs-review")
    labels.add("needs-changes")
    return labels


def get_needs_merge_labels(current_labels: set[str]) -> set[str]:
    """
    Keep existing labels, remove needs-changes or needs-review and set needs-merge.
    """
    labels = set(current_labels)
    labels.discard("needs-changes")
    labels.discard("needs-review")
    labels.add("needs-merge")
    return labels


def get_labels(event: dict) -> set[str]:
    """
    Extract current PR label names directly from the webhook event payload.
    """
    target = event.get("pull_request") or event.get("issue") or {}
    return {label["name"] for label in target.get("labels", [])}


def set_labels(number: int, labels: set[str]):
    """
    Set the labels for a given PR number.
    """
    github_api(
        f"repos/{GITHUB_REPOSITORY}/issues/{number}/labels",
        method="PUT",
        data={"labels": list(labels)},
    )


def request_review(number: int):
    """
    Request the team to review this PR>
    """
    github_api(
        f"repos/{GITHUB_REPOSITORY}/pulls/{number}/requested_reviewers",
        method="POST",
        data={"team_reviewers": [TWISTED_CONTRIBUTORS_TEAM]},
    )


def remove_review_request(number: int):
    """
    Remove the review request for the team on this PR.
    """
    github_api(
        f"repos/{GITHUB_REPOSITORY}/pulls/{number}/requested_reviewers",
        method="DELETE",
        data={"team_reviewers": [TWISTED_CONTRIBUTORS_TEAM]},
    )


handle_pr_comment(eventData)
