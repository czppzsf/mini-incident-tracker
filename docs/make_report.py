"""Render the English project report using captured evidence."""
import argparse
from html import escape
import json
from pathlib import Path
import textwrap

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

INK = colors.HexColor("#183133")
MUTED = colors.HexColor("#4e6465")
GREEN = colors.HexColor("#146055")
PALE = colors.HexColor("#eaf3f0")
PASS = colors.HexColor("#146055")
WAIT = colors.HexColor("#87521d")


def paragraph(value, size=10, leading=15, color=INK, bold=False, after=8):
    style = ParagraphStyle(
        "text", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
        leading=leading, textColor=color, alignment=TA_LEFT, spaceAfter=after,
    )
    return Paragraph(value, style)


def title(value):
    return paragraph(escape(value), size=25, leading=30, color=GREEN, bold=True, after=14)


def heading(value):
    return paragraph(escape(value), size=12, leading=16, color=GREEN, bold=True, after=5)


def evidence_block(contents):
    style = ParagraphStyle("mono", fontName="Courier", fontSize=7.1, leading=10, textColor=INK)
    lines = []
    for line in contents.splitlines():
        # Keep IDs and command output readable within the PDF margins.
        lines.extend(textwrap.wrap(line, width=106, subsequent_indent="  ",
                                   replace_whitespace=False, drop_whitespace=True) or [""])
    table = Table([[Paragraph("<br/>".join(escape(line).replace(" ", "&#160;") or "&#160;" for line in lines), style)]],
                  colWidths=[495])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def read_text(folder, filename):
    file = folder / filename
    return file.read_text(encoding="utf-8").strip() if file.is_file() else ""


def with_state(summary, key):
    state = summary.get("tests", {}).get(key, "PENDING")
    if summary.get("environment") != "Docker Swarm" and state == "PASS":
        return "PASS · standalone"
    return state


def add_test(story, evidence, summary, key, label, objective, excerpt=None):
    state = with_state(summary, key)
    story.append(heading(label))
    color = PASS if state.startswith("PASS") else WAIT
    story.append(paragraph(f"<b>{escape(state)}</b> · {escape(objective)}", color=color))
    captured = read_text(evidence, key + ".txt")
    if captured:
        story.append(evidence_block(excerpt(captured) if excerpt else captured))
    else:
        story.append(paragraph("The required runtime evidence is pending.", color=MUTED))
    screenshot = evidence / (key + ".png")
    if screenshot.is_file() and state.startswith("PASS"):
        width, height = ImageReader(str(screenshot)).getSize()
        ratio = min(495 / width, 105 / height)
        story.append(Spacer(1, 8))
        story.append(Image(str(screenshot), width=width * ratio, height=height * ratio, hAlign="LEFT"))
    story.append(Spacer(1, 13))


def footer(canvas, doc):
    width, _ = A4
    canvas.setStrokeColor(colors.HexColor("#d2e3df"))
    canvas.line(50, 42, width - 50, 42)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(50, 27, "CLOUD COMPUTING / DOCKER SWARM PROJECT")
    canvas.drawRightString(width - 50, 27, str(doc.page))


def compact_scaling(captured):
    rows = []
    for line in captured.splitlines():
        if line.startswith("$"):
            rows.append(line)
        elif "incident-tracker_api " in line:
            fields = line.split()
            rows.append(f"{fields[1]}  {fields[2]}  {fields[3]}")
    return "\n".join(rows) if len(rows) >= 5 else captured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence = args.evidence
    raw = read_text(evidence, "summary.json")
    summary = json.loads(raw) if raw else {}
    runtime = summary.get("environment", "Pending")
    timestamp = summary.get("timestamp_utc", "pending")
    external = summary.get("verified_public_url") or "Pending verification on a demo host"
    run_context = read_text(evidence, "run-context.txt")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(args.output), pagesize=A4, rightMargin=50, leftMargin=50, bottomMargin=60, topMargin=49,
        title="Mini Incident Tracker | Docker Swarm Project", author="Cloud Computing Project",
    )

    story = [
        paragraph("ÓBUDA UNIVERSITY  /  NIK  /  ARTIFICIAL INTELLIGENCE MSC", size=8, leading=12,
                  color=MUTED, bold=True, after=9),
        title("Mini Incident Tracker"),
        paragraph("A browser-based queue for recording fictional operational incidents, viewing their "
                  "creation times and updating their status."),
        heading("Architecture and data flow"),
    ]
    rows = [
        ["Entry and service", "Replicas", "Communication and responsibility"],
        ["Nginx frontend", "1", "Host :8080 → Nginx :80. Serves UI and proxies /api/."],
        ["Python REST API", "2", "web overlay: api:8000. Validates requests and writes data."],
        ["PostgreSQL", "1", "internal data overlay: db:5432. Stores incidents and timestamps."],
    ]
    table = Table([[paragraph(escape(item), size=8.6, leading=12, bold=(i == 0), after=0)
                    for item in row] for i, row in enumerate(rows)], colWidths=[123, 53, 319])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PALE),
        ("LINEBELOW", (0, 0), (-1, -1), .35, colors.HexColor("#d2e3df")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([
        table, Spacer(1, 10),
        paragraph("Swarm DNS resolves service names. The API VIP distributes connections between replicas. "
                  "Only the frontend publishes a host port. PostgreSQL uses a local named volume on a "
                  "labeled node. Docker mounts the password secret for the API and database."),
        heading("Deployment"),
        paragraph("Build both Dockerfiles and publish their versioned tags to a registry reachable from "
                  "the manager. Initialize the Swarm, set the placement label, create the secret and deploy "
                  "the stack. The API health check verifies a database query."),
        evidence_block("$ bash scripts/deploy.sh\n$ docker node ls\n$ docker stack services incident-tracker\n"
                       "$ docker stack ps incident-tracker\n$ cloudflared tunnel --url http://localhost:8080"),
        Spacer(1, 13),
        heading("Verification scope"),
        paragraph(f"Environment: <b>{escape(runtime)}</b><br/>Capture time: {escape(timestamp)}"
                  f"<br/>Public HTTPS at test time: {escape(external)}"),
    ])
    if run_context:
        story.append(paragraph(escape(run_context)))
    deployment = read_text(evidence, "swarm.txt")
    if deployment:
        section = deployment.split("$ docker stack services incident-tracker\n")[-1].split("\n\n", 1)[0]
        if len(section.splitlines()) >= 2:
            story += [paragraph("Manager output · deployment snapshot", size=9, bold=True, after=4),
                      evidence_block(section)]
    story += [PageBreak(), title("Application and orchestration tests")]
    add_test(story, evidence, summary, "01-functional", "01  Functional",
             "Create a fictional incident through the browser, then reload after changing status.")
    add_test(story, evidence, summary, "02-scaling", "02  Scaling",
             "Increase API replicas from two to three.", compact_scaling)
    add_test(story, evidence, summary, "03-recovery", "03  Task recovery",
             "Stop one API container and identify its replacement task in the same slot.")
    story += [PageBreak(), title("Data durability and public access")]
    add_test(story, evidence, summary, "04-persistence", "04  Persistence",
             "Replace the PostgreSQL task and read the earlier incident from the same volume.")
    add_test(story, evidence, summary, "05-external", "05  External access",
             "Load the public HTTPS UI and read the API in Chromium.")
    story += [
        heading("Operational limits"),
        paragraph("The single-node deployment demonstrates task replacement. Losing the node makes "
                  "the application and its local volume unavailable. A Quick Tunnel requires the host "
                  "and connector to remain running. End the tunnel session after the demo."),
        heading("References"),
        paragraph("Docker Swarm project assignment, sections 2–9. Course handouts 02 Docker, "
                  "03 Docker Compose and 04 Docker Swarm. The README links to the deployment, "
                  "WSL 2 and tunnel documentation.", color=MUTED),
    ]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    main()
