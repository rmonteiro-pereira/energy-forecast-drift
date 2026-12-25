"""Exercise the reporter through its injected REST boundary, without network."""

from copy import deepcopy
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from scripts import report_required_checks
from scripts.report_required_checks import TemporaryError, report, rest_api

REPOSITORY = "owner/energy"
SHA = "a" * 40


class GitHub:
    def __init__(self):
        self.pr = {
            "state": "open",
            "user": {"login": "github-actions[bot]"},
            "head": {
                "sha": SHA,
                "ref": "metrics/daily-123",
                "repo": {"full_name": REPOSITORY, "fork": False},
            },
            "base": {"ref": "main", "repo": {"full_name": REPOSITORY}},
            "changed_files": 1,
        }
        self.files = [{"filename": "metrics/a.json"}]
        self.writes = []
        self.calls = []
        self.overrides = {}
        self.conclusion = "success"
        self.moved = False
        self.reads = 0

    def __call__(self, method, path, payload=None):
        self.calls.append(path)
        if method == "POST":
            self.writes.append(payload)
            return {"id": 1, **payload}
        if "/files?" in path:
            page = int(path.split("page=")[-1])
            return self.files[(page - 1) * 100 : page * 100]
        if "/pulls/" in path:
            self.reads += 1
            result = deepcopy(self.pr)
            if self.moved and self.reads > 1:
                result["head"]["sha"] = "b" * 40
            return result
        if "/jobs?" in path:
            job = "test" if "/runs/10/" in path else "mutate"
            return {
                "jobs": [
                    {"id": 5, "name": job, "status": "completed", "conclusion": self.conclusion}
                ]
            }
        workflow = "ci.yml" if "/ci.yml/" in path else "mutation.yml"
        run = {
            "id": 10 if workflow == "ci.yml" else 20,
            "run_attempt": 1,
            "event": "workflow_dispatch",
            "path": f".github/workflows/{workflow}",
            "head_branch": self.pr["head"]["ref"],
            "head_sha": SHA,
            "html_url": "https://github.com/owner/energy/actions/runs/10",
            "status": "completed",
        }
        run.update(self.overrides)
        return {"workflow_runs": [run]}


def execute(api):
    ticks = iter([0, 1500])
    report(api, REPOSITORY, 1, clock=lambda: next(ticks), sleep=lambda _: None)


def test_success_and_links():
    api = GitHub()
    execute(api)
    assert [item["context"] for item in api.writes] == ["test", "mutate"]
    assert all(item["state"] == "success" and item["target_url"] for item in api.writes)


@pytest.mark.parametrize(
    "path,value",
    [
        (("state",), "closed"),
        (("user", "login"), "someone"),
        (("head", "repo", "full_name"), "other/repo"),
        (("head", "repo", "fork"), True),
        (("base", "ref"), "develop"),
        (("base", "repo", "full_name"), "other/repo"),
        (("head", "ref"), "metrics/daily-no"),
        (("head", "ref"), "metrics/daily-1-other"),
    ],
)
def test_untrusted_pr(path, value):
    api = GitHub()
    target = api.pr
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        execute(api)
    assert not api.writes


@pytest.mark.parametrize(
    "files,count",
    [
        ([{"filename": "code.py"}], 1),
        ([{"filename": "metrics/a", "previous_filename": "code.py"}], 1),
        ([{"filename": "metrics/a"}], 2),
        ([{"filename": "metrics/../scripts/x.py"}], 1),
        ([{"filename": "metrics-other/x.json"}], 1),
        ([{"filename": "metrics/a"}] * 3000, 3000),
    ],
)
def test_file_scope_and_completeness(files, count):
    api = GitHub()
    api.files = files
    api.pr["changed_files"] = count
    with pytest.raises(ValueError):
        execute(api)
    assert not api.writes


def test_all_file_pages_are_checked():
    api = GitHub()
    api.files = [{"filename": "metrics/a"}] * 100 + [{"filename": "code.py"}]
    api.pr["changed_files"] = 101
    with pytest.raises(ValueError):
        execute(api)
    assert any("page=2" in path for path in api.calls)
    assert not api.writes


def test_moved_head_writes_nothing():
    api = GitHub()
    api.moved = True
    with pytest.raises(ValueError):
        execute(api)
    assert not api.writes


@pytest.mark.parametrize(
    "conclusion",
    [
        "failure",
        "cancelled",
        "skipped",
        "neutral",
        "timed_out",
        "action_required",
        "unknown",
        None,
    ],
)
def test_non_success_never_green(conclusion):
    api = GitHub()
    api.conclusion = conclusion
    execute(api)
    assert all(item["state"] == "failure" for item in api.writes)


@pytest.mark.parametrize(
    "overrides",
    [
        {"event": "push"},
        {"path": ".github/workflows/other.yml"},
        {"head_branch": "other"},
        {"head_sha": "b" * 40},
        {"status": "in_progress"},
    ],
)
def test_missing_or_unfinished_at_deadline(overrides):
    api = GitHub()
    api.overrides = overrides
    execute(api)
    assert all(
        item["state"] == "failure" and "deadline" in item["description"] for item in api.writes
    )


def test_api_error_before_decision_never_writes_success():
    api = GitHub()

    def broken(method, path, payload=None):
        if "mutation.yml" in path:
            raise OSError("API unavailable")
        return api(method, path, payload)

    with pytest.raises(OSError):
        execute(broken)
    assert not api.writes


def test_newest_run_overrides_older_success():
    api = GitHub()

    def newer(method, path, payload=None):
        reply = api(method, path, payload)
        if "/runs?" in path:
            old = reply["workflow_runs"][0]
            reply["workflow_runs"].append({**old, "id": old["id"] + 100, "status": "queued"})
        return reply

    execute(newer)
    assert all(item["state"] == "failure" for item in api.writes)


def test_poll_until_finished():
    api = GitHub()
    ticks = iter([0, 0, 20])
    sleeps = []
    api.overrides = {"status": "queued"}

    def sleep(seconds):
        sleeps.append(seconds)
        api.overrides = {}

    report(api, REPOSITORY, 1, clock=lambda: next(ticks), sleep=sleep)
    assert sleeps == [20]
    assert all(item["state"] == "success" for item in api.writes)


@pytest.mark.parametrize("job_change", [{"name": "other"}, {"status": "in_progress"}])
def test_missing_or_unfinished_job_is_failure(job_change):
    api = GitHub()

    def altered(method, path, payload=None):
        reply = api(method, path, payload)
        if "/jobs?" in path:
            reply["jobs"][0].update(job_change)
        return reply

    execute(altered)
    assert all(item["state"] == "failure" for item in api.writes)


def test_latest_attempt_is_the_only_job_source():
    api = GitHub()
    api.overrides = {"run_attempt": 2}
    execute(api)
    assert any("/attempts/2/jobs" in path for path in api.calls)
    assert not any("/attempts/1/jobs" in path for path in api.calls)


def test_successful_multi_page_file_list():
    api = GitHub()
    api.files = [{"filename": f"metrics/{index}.json"} for index in range(101)]
    api.pr["changed_files"] = 101
    execute(api)
    assert len(api.writes) == 2


def test_invalid_success_response_stops():
    api = GitHub()

    def invalid(method, path, payload=None):
        reply = api(method, path, payload)
        if "/jobs?" in path:
            reply["jobs"][0]["id"] = ""
        return reply

    with pytest.raises(ValueError):
        execute(invalid)
    assert not api.writes


def test_two_jobs_with_the_same_name_are_not_trusted():
    api = GitHub()

    def doubled(method, path, payload=None):
        reply = api(method, path, payload)
        if "/jobs?" in path:
            reply["jobs"].append({**reply["jobs"][0], "id": 6})
        return reply

    execute(doubled)
    assert all(item["state"] == "failure" for item in api.writes)


@pytest.mark.parametrize("failing", ["/pulls/1", "/files?", "/runs?", "/jobs?", "/statuses/"])
def test_a_passing_failure_does_not_stop_the_report(failing):
    api = GitHub()
    failures = iter([True, True])
    moments = iter(range(0, 1000, 20))

    def unsteady(method, path, payload=None):
        if failing in path and next(failures, False):
            raise TemporaryError("HTTP 502")
        return api(method, path, payload)

    report(unsteady, REPOSITORY, 1, clock=lambda: next(moments), sleep=lambda _: None)
    assert [item["context"] for item in api.writes] == ["test", "mutate"]
    assert all(item["state"] == "success" for item in api.writes)


def test_a_check_that_cannot_be_read_until_the_deadline_is_a_failure():
    api = GitHub()

    def unreadable(method, path, payload=None):
        if "mutation.yml" in path:
            raise TemporaryError("HTTP 502")
        return api(method, path, payload)

    execute(unreadable)
    assert [item["state"] for item in api.writes] == ["success", "failure"]


def test_a_lasting_failure_to_write_stops_the_report():
    api = GitHub()

    def unwritable(method, path, payload=None):
        if method == "POST":
            raise TemporaryError("HTTP 503")
        return api(method, path, payload)

    with pytest.raises(TemporaryError):
        execute(unwritable)


def http_error(code):
    return HTTPError("https://api.github.com/x", code, "message", {}, BytesIO())


@pytest.mark.parametrize(
    "error,expected",
    [
        (http_error(502), TemporaryError),
        (http_error(429), TemporaryError),
        (URLError("reset"), TemporaryError),
        (TimeoutError(), TemporaryError),
        (http_error(404), HTTPError),
        (http_error(403), HTTPError),
    ],
)
def test_only_passing_failures_are_repeated_and_none_shows_the_token(monkeypatch, error, expected):
    def fail(request, timeout):
        raise error

    monkeypatch.setattr(report_required_checks, "urlopen", fail)
    with pytest.raises(expected) as raised:
        rest_api("secret-token")("GET", "/x")
    assert "secret-token" not in str(raised.value)
