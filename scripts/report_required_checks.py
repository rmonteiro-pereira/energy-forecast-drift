"""Report dispatched daily checks from main.

Usage: python3 scripts/report_required_checks.py
Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, PR_NUMBER.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

POLL_SECONDS = 20
DEADLINE_SECONDS = 25 * 60
ATTEMPTS = 5


class TemporaryError(Exception):
    """GitHub did not answer, or answered that it could not right now."""


@dataclass(frozen=True)
class PullRequest:
    sha: str
    branch: str
    changed_files: int


@dataclass(frozen=True)
class RequiredCheck:
    """A check that main asks for: the workflow that runs it and the job whose name it has."""

    workflow: str
    job: str


REQUIRED_CHECKS = (RequiredCheck("ci.yml", "test"), RequiredCheck("mutation.yml", "mutate"))


@dataclass(frozen=True)
class Check:
    context: str
    url: str
    finished: bool
    conclusion: str | None


def decide(checks: list[Check], deadline: bool) -> list[dict]:
    """Only a completed successful job earns success."""
    if not deadline and any(not check.finished for check in checks):
        return []
    statuses = []
    for check in checks:
        description = (
            f"Job conclusion: {check.conclusion or 'unknown'}"
            if check.finished
            else "Check absent or unfinished at deadline"
        )
        status = dict(
            context=check.context,
            state="success" if check.finished and check.conclusion == "success" else "failure",
            description=description,
        )
        if check.url:
            status["target_url"] = check.url
        statuses.append(status)
    return statuses


def nonempty(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("Expected a nonempty API string")
    return value


def positive(value: object) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError("Expected a positive API integer")
    return value


def parse_pr(data: dict, repository: str) -> PullRequest:
    head = data["head"]
    if (
        data["state"] != "open"
        or data["user"]["login"] != "github-actions[bot]"
        or head["repo"]["full_name"] != repository
        or head["repo"]["fork"] is not False
        or data["base"]["repo"]["full_name"] != repository
        or data["base"]["ref"] != "main"
        or not re.fullmatch(r"metrics/daily-[0-9]+", nonempty(head["ref"]))
    ):
        raise ValueError("PR is not an open same-repository robot daily PR")
    sha = nonempty(head["sha"])
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid head SHA")
    return PullRequest(sha, head["ref"], positive(data["changed_files"]))


def pages(api: Callable, path: str, key: str | None = None) -> list:
    items = []
    page = 1
    while True:
        separator = "&" if "?" in path else "?"
        reply = api("GET", f"{path}{separator}per_page=100&page={page}")
        batch = reply[key] if key else reply
        if not isinstance(batch, list):
            raise ValueError("Expected an API list")
        items.extend(batch)
        if len(batch) < 100:
            return items
        page += 1


def validate_files(files: list, expected: int) -> None:
    if len(files) != expected or len(files) >= 3000 or not files:
        raise ValueError("Incomplete or capped PR file list")
    for changed in files:
        names = [changed["filename"]]
        if "previous_filename" in changed:
            names.append(changed["previous_filename"])
        for name in names:
            if not nonempty(name).startswith("metrics/") or ".." in name.split("/"):
                raise ValueError("PR changes a path outside metrics/")


def read_check(api: Callable, root: str, pr: PullRequest, required: RequiredCheck) -> Check:
    workflow = required.workflow
    job = required.job
    query = urlencode({"event": "workflow_dispatch", "branch": pr.branch, "head_sha": pr.sha})
    runs = pages(api, f"{root}/actions/workflows/{workflow}/runs?{query}", "workflow_runs")
    matching = [
        run
        for run in runs
        if run["event"] == "workflow_dispatch"
        and run["path"] == f".github/workflows/{workflow}"
        and run["head_branch"] == pr.branch
        and run["head_sha"] == pr.sha
    ]
    if not matching:
        return Check(job, "", False, None)
    run = max(matching, key=lambda item: (positive(item["id"]), positive(item["run_attempt"])))
    run_id = positive(run["id"])
    attempt = positive(run["run_attempt"])
    url = nonempty(run["html_url"])
    jobs = pages(api, f"{root}/actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs")
    named = [item for item in jobs if item["name"] == job]
    if len(named) != 1 or run["status"] != "completed":
        return Check(job, url, False, None)
    result = named[0]
    positive(result["id"])
    conclusion = result["conclusion"]
    if conclusion is not None and not isinstance(conclusion, str):
        raise ValueError("Invalid job conclusion")
    return Check(job, url, result["status"] == "completed", conclusion)


def poll_check(api: Callable, root: str, pr: PullRequest, required: RequiredCheck) -> Check:
    """Read a check, taking a passing failure of GitHub as a check that has not finished."""
    try:
        return read_check(api, root, pr, required)
    except TemporaryError:
        return Check(required.job, "", False, None)


def with_retries(api: Callable, sleep: Callable) -> Callable:
    """Repeat a request after a passing failure. Writing the same status twice does no harm."""

    def request(method: str, path: str, payload: dict | None = None):
        for _ in range(ATTEMPTS - 1):
            try:
                return api(method, path, payload)
            except TemporaryError:
                sleep(POLL_SECONDS)
        return api(method, path, payload)

    return request


def report(
    api: Callable, repository: str, number: int, clock=time.monotonic, sleep=time.sleep
) -> None:
    root = f"/repos/{repository}"
    path = f"{root}/pulls/{number}"
    steady_api = with_retries(api, sleep)
    pr = parse_pr(steady_api("GET", path), repository)
    validate_files(pages(steady_api, f"{path}/files"), pr.changed_files)
    deadline = clock() + DEADLINE_SECONDS
    while True:
        checks = [poll_check(api, root, pr, required) for required in REQUIRED_CHECKS]
        statuses = decide(checks, clock() >= deadline)
        if statuses:
            break
        sleep(POLL_SECONDS)
    if parse_pr(steady_api("GET", path), repository) != pr:
        raise ValueError("PR head or metadata moved while waiting")
    for status in statuses:
        reply = steady_api("POST", f"{root}/statuses/{pr.sha}", status)
        positive(reply["id"])
        if reply["state"] != status["state"] or reply["context"] != status["context"]:
            raise ValueError("Unexpected status response")


def rest_api(token: str) -> Callable:
    def request(method: str, path: str, payload: dict | None = None):
        body = None if payload is None else json.dumps(payload).encode()
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        request = Request(f"https://api.github.com{path}", body, headers, method=method)
        try:
            with urlopen(request, timeout=30) as response:
                expected = 201 if method == "POST" else 200
                if response.status != expected:
                    raise ValueError("Unexpected GitHub HTTP status")
                return json.load(response)
        except HTTPError as error:
            if error.code == 429 or error.code >= 500:
                raise TemporaryError(f"GitHub answered HTTP {error.code}") from error
            raise
        except (OSError, HTTPException) as error:
            raise TemporaryError(f"No answer from GitHub: {type(error).__name__}") from error

    return request


def main() -> None:
    repository = os.environ["GITHUB_REPOSITORY"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError("Invalid repository")
    number = positive(int(os.environ["PR_NUMBER"]))
    report(rest_api(os.environ["GITHUB_TOKEN"]), repository, number)


if __name__ == "__main__":
    main()
