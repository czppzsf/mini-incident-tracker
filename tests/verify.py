"""Capture browser and Docker evidence from the running deployment."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlparse
from urllib.request import urlopen

from playwright.sync_api import Error as BrowserError, expect, sync_playwright

STACK = "incident-tracker"
API = f"{STACK}_api"
DB = f"{STACK}_db"


def docker(*args):
    return subprocess.check_output(
        ["docker", *args], text=True, timeout=60, stderr=subprocess.STDOUT
    ).rstrip()


def wait_for(check, description, timeout=180):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (OSError, ValueError, subprocess.SubprocessError, BrowserError) as error:
            last_error = error
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}. {last_error or ''}".strip())


def replicas(service):
    return docker("service", "ls", "--filter", f"name={service}", "--format", "{{.Replicas}}")


def task_rows(service):
    output = docker("service", "ps", "--no-trunc", "--filter", "desired-state=running",
                    "--format", "{{.ID}}|{{.Name}}|{{.CurrentState}}", service)
    return [line.split("|") for line in output.splitlines() if line]


def running_tasks(service, count):
    rows = task_rows(service)
    if len(rows) == count and all(row[2].startswith("Running") for row in rows):
        return {name: identifier for identifier, name, _ in rows}
    return None


def inspect_task(task_id):
    return docker("inspect", "--type", "task", "--format", "{{.Status.ContainerStatus.ContainerID}}", task_id)


def response_json(url):
    with urlopen(url, timeout=6) as response:
        return json.load(response)


def browse_local(browser, base_url, output):
    page = browser.new_page(viewport={"width": 1200, "height": 780})
    title = "Synthetic demo — " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    try:
        page.goto(base_url, wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="Mini Incident Tracker")).to_be_visible()
        page.get_by_label("Title").fill(title)
        page.get_by_label("Description").fill("Fictional telemetry alerts are delayed.")
        page.get_by_label("Severity").select_option("High")
        with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/incidents")) as created:
            page.get_by_role("button", name="Create incident").click()
        assert created.value.status == 201
        incident = created.value.json()
        row = page.locator(f'[data-incident-id="{incident["id"]}"]')
        expect(row.get_by_role("heading", name=title)).to_be_visible()
        expect(row.get_by_text("High", exact=True)).to_be_visible()
        assert row.locator("time").get_attribute("datetime") == incident["created_at"]
        expect(row.get_by_label("Status")).to_have_value("New")
        for status in ("In Progress", "Resolved"):
            with page.expect_response(lambda r: r.request.method == "PATCH") as updated:
                row.get_by_label("Status").select_option(status)
            assert updated.value.status == 200 and updated.value.json()["status"] == status
            expect(page.get_by_role("status").filter(has_text="Status updated.")).to_be_visible()
            expect(row.get_by_label("Status")).to_be_enabled()
        page.reload(wait_until="domcontentloaded")
        expect(row.get_by_role("heading", name=title)).to_be_visible()
        expect(row.get_by_label("Status")).to_have_value("Resolved")
        row.screenshot(path=output / "01-functional.png")
        return incident, (
            f"Browser: Chromium | POST /api/incidents → HTTP {created.value.status}\n"
            f"Incident #{incident['id']} | {incident['created_at']} | High\n"
            "UI read-back and reload: New → In Progress → Resolved; reloaded status: Resolved."
        )
    finally:
        page.close()


def scale_api():
    assert wait_for(lambda: replicas(API) == "2/2", "API at 2/2")
    before = docker("stack", "services", STACK)
    docker("service", "scale", f"{API}=3")
    assert wait_for(lambda: running_tasks(API, 3) and replicas(API) == "3/3", "API at 3/3")
    return f"$ docker stack services {STACK} (before)\n{before}\n\n$ docker service scale {API}=3\n$ docker stack services {STACK} (after)\n{docker('stack', 'services', STACK)}"


def recover_api():
    current = wait_for(lambda: running_tasks(API, 3), "three running API tasks")
    slot, old_task = sorted(current.items())[0]
    old_container = inspect_task(old_task)
    assert old_container
    docker("stop", old_container)

    def replacement():
        rows = running_tasks(API, 3)
        if rows and rows.get(slot) and rows[slot] != old_task:
            return rows[slot]
        return None

    new_task = wait_for(replacement, "a replacement in the same API replica slot")
    new_container = inspect_task(new_task)
    assert new_container and new_container != old_container
    return (f"$ docker stop {old_container}\n"
            f"Replica slot: {slot}\nOld task: {old_task}\nReplacement task: {new_task}\n"
            f"Replacement container: {new_container}\nAPI replicas: {replicas(API)}")


def replace_db(base_url, incident):
    old_task = next(iter(wait_for(lambda: running_tasks(DB, 1), "running DB task").values()))
    old_container = inspect_task(old_task)
    mount_format = '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}'
    old_volume = docker("inspect", "--format", mount_format, old_container)
    assert old_volume == "incident-tracker_pgdata"
    before = next(item for item in response_json(base_url + "/api/incidents")["incidents"]
                  if item["id"] == incident["id"])
    docker("service", "update", "--detach=true", "--force", DB)

    def replacement():
        rows = running_tasks(DB, 1)
        if rows:
            task = next(iter(rows.values()))
            if task != old_task:
                return task
        return None

    new_task = wait_for(replacement, "a new DB task")
    new_container = inspect_task(new_task)
    new_volume = docker("inspect", "--format", mount_format, new_container)
    assert new_container != old_container and new_volume == old_volume
    assert docker("inspect", "--type", "task", "--format", "{{.NodeID}}", old_task) == docker(
        "inspect", "--type", "task", "--format", "{{.NodeID}}", new_task
    )

    def retained_incident():
        return next((item for item in response_json(base_url + "/api/incidents")["incidents"]
                     if item["id"] == incident["id"]), None)

    assert wait_for(retained_incident, "the saved incident via Nginx after the restart") == before
    return (f"$ docker service update --detach=true --force {DB}\n"
            f"Old task: {old_task}\nNew task: {new_task}\n"
            f"Old container: {old_container}\nNew container: {new_container}\n"
            f"Same node. Volume before and after: {new_volume}\n"
            f"Incident #{before['id']} and every field retained. Status: {before['status']}.")


def external(browser, url, label, output, incident):
    page = browser.new_page(viewport={"width": 1200, "height": 780})
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        assert response and response.ok and urlparse(page.url).scheme == "https"
        heading = page.get_by_role("heading", name="Mini Incident Tracker")
        expect(heading).to_be_visible()
        data = page.request.get(url.rstrip("/") + "/api/incidents", timeout=15000)
        assert data.ok
        if incident:
            row = page.locator(f'[data-incident-id="{incident["id"]}"]')
            expect(row.get_by_role("heading", name=incident["title"])).to_be_visible()
            assert any(item["id"] == incident["id"] and item["status"] == "Resolved"
                       for item in data.json()["incidents"])
            row.screenshot(path=output / "05-external.png")
        else:
            heading.screenshot(path=output / "05-external.png")
        return f"Chromium network: {label}\nURL: {page.url}\nPage: HTTP {response.status}\nIncidents API: HTTP {data.status}"
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--public-url")
    parser.add_argument("--network-label", default="Test browser's network via public HTTPS")
    parser.add_argument("--chromium-path")
    parser.add_argument("--output", type=Path, default=Path("test-runs/latest"))
    parser.add_argument("--standalone", action="store_true", help="Run UI checks outside Swarm and label them accordingly.")
    args = parser.parse_args()
    if args.public_url:
        public = urlparse(args.public_url)
        if (public.scheme != "https" or not public.hostname or public.username or public.password
                or public.query or public.fragment or public.path not in ("", "/")):
            parser.error("--public-url must be a public HTTPS origin without credentials or URL parameters.")
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    for artifact in output.glob("*"):
        if re.fullmatch(r"(?:0[1-5]-[a-z]+\.(?:png|txt)|swarm\.txt|summary\.json)", artifact.name):
            artifact.unlink()
    base_url = args.base_url.rstrip("/")
    summary = {"timestamp_utc": datetime.now(timezone.utc).isoformat(),
               "environment": "Standalone processes" if args.standalone else "Docker Swarm",
               "verified_public_url": None, "tests": {}}
    node_names = {}

    def redact(value):
        value = value.replace(str(Path.home()), "~")
        for name, alias in sorted(node_names.items(), key=lambda pair: -len(pair[0])):
            value = re.sub(r"(?<![\w.-])" + re.escape(name) + r"(?![\w.-])", alias, value)
        return value

    def record(name, state, detail):
        detail = redact(detail)
        (output / (name + ".txt")).write_text(detail + "\n", encoding="utf-8")
        summary["tests"][name] = state
        print(f"{name}: {state}", flush=True)

    def run(name, action):
        try:
            detail = action()
        except (AssertionError, OSError, RuntimeError, ValueError, subprocess.SubprocessError, BrowserError) as error:
            record(name, "FAIL", f"{type(error).__name__}: {error}")
        else:
            record(name, "PASS", detail)

    def restore_replicas():
        docker("service", "scale", f"{API}=2")
        if not wait_for(lambda: running_tasks(API, 2) and replicas(API) == "2/2", "restored API at 2/2"):
            raise RuntimeError("The initial replica count was not restored.")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium_path)
        incident = None

        def functional():
            nonlocal incident
            wait_for(lambda: response_json(base_url + "/api/incidents"), "database-backed application")
            incident, detail = browse_local(browser, base_url, output)
            return detail

        if args.standalone:
            run("01-functional", functional)
            for name in ("02-scaling", "03-recovery", "04-persistence"):
                record(name, "PENDING", "This run used standalone processes. A Swarm run is required.")
        else:
            node_names = {host: f"node-{number}" for number, host in enumerate(
                docker("node", "ls", "--format", "{{.Hostname}}").splitlines(), 1)}
            wait_for(lambda: replicas(API) == "2/2" and replicas(DB) == "1/1" and
                     replicas(f"{STACK}_frontend") == "1/1", "all four initial application tasks")
            deployment = "\n\n".join(f"$ docker {' '.join(command)}\n{docker(*command)}" for command in (
                ("node", "ls"), ("stack", "services", STACK), ("stack", "ps", STACK)))
            (output / "swarm.txt").write_text(redact(deployment) + "\n", encoding="utf-8")
            run("01-functional", functional)
            try:
                run("02-scaling", scale_api)
                if summary["tests"]["02-scaling"] == "PASS":
                    run("03-recovery", recover_api)
                else:
                    record("03-recovery", "PENDING", "Scaling must succeed before the recovery test.")
                if incident:
                    run("04-persistence", lambda: replace_db(base_url, incident))
                else:
                    record("04-persistence", "PENDING", "The browser must create a valid fixture first.")
            finally:
                restore_replicas()
        if args.public_url and not args.standalone:
            run("05-external", lambda: external(browser, args.public_url, args.network_label, output, incident))
            if summary["tests"]["05-external"] == "PASS":
                summary["verified_public_url"] = args.public_url
        else:
            record("05-external", "PENDING", "No public HTTPS origin was verified against this Swarm.")
        browser.close()
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return int("FAIL" in summary["tests"].values())


if __name__ == "__main__":
    raise SystemExit(main())
