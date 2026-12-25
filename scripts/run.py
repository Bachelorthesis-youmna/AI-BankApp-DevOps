import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASES = REPO / "scripts" / "cases"
RESULTS = REPO / "benchmark_daten" / "fehlerfaelle"

def git(*args):
    result = subprocess.run(
        ["git", *args],
        cwd=REPO,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


def create_branch(case_id):
    branch = f"benchmark/{case_id}"

    if not case_id:
        raise RuntimeError("Fehlerfall-ID fehlt!")

    if not (CASES / f"{case_id}.json").is_file():
        raise RuntimeError("Fehlerfall-JSON nicht gefunden!")

    if git("branch", "--show-current") != "main":
        raise RuntimeError("Bitte zuerst auf main wechseln!")

    if git("status", "--porcelain"):
        raise RuntimeError("Bitte zuerst alle Aenderungen speichern!")

    if git("branch", "--list", branch):
        raise RuntimeError(f"Branch {branch} existiert bereits!")

    git("switch", "-c", branch)
    print(f"Branch erstellt: {branch}")

    subprocess.run(
        [sys.executable, str(REPO / "scripts" / "inject.py"), case_id],
        cwd=REPO,
        check=True
    )

    
    output = RESULTS / case_id
    output.mkdir(parents=True, exist_ok=True)


    diff = git("diff", "--binary")
    (output / "change.diff").write_text(
        diff, encoding="utf-8"
    )

    print("Maven-Build startet ...")

    command = [
        "docker", "run", "--rm",
        "-v", f"{REPO}:/workspace",
        "-w", "/workspace",
        "maven:3.9-eclipse-temurin-21",
        "mvn", "-B", "clean", "test",
    ]

    with (output / "build.log").open("w", encoding="utf-8") as log:
        result = subprocess.run(
            command,
            cwd=REPO,
            stdout=log,
            stderr=subprocess.STDOUT
        )

    metadata = {
        "case_id": case_id,
        "branch": branch,
        "build_exit_code": result.returncode,
        "build_success": result.returncode == 0
    }

    (output / "metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8"
    )

    print(f"Build-Exit-Code: {result.returncode}")
    print(f"Ergebnisse gespeichert: {output}")



def collect_reports(case_id):
    branch = f"benchmark/{case_id}"

    if git("branch", "--show-current") != "main":
        raise RuntimeError("Bitte zuerst auf main wechseln!")

    if git("status", "--porcelain"):
        raise RuntimeError("Bitte zuerst alle Änderungen speichern!")

    if not git("branch", "--list", branch):
        raise RuntimeError(f"Branch {branch} nicht gefunden!")

    git("switch", branch)

    try:
        output = RESULTS / case_id
        source_reports = REPO / "target" / "surefire-reports"
        reports_output = output / "surefire-reports"

        if reports_output.exists():
            raise RuntimeError(
                f"Surefire-Reports für {case_id} existieren bereits!"
            )

        if source_reports.exists():
            shutil.rmtree(source_reports)

        command = [
            "docker", "run", "--rm",
            "-v", f"{REPO}:/workspace",
            "-w", "/workspace",
            "maven:3.9-eclipse-temurin-21",
            "mvn", "-B", "clean", "test",
        ]

        print(f"Maven-Build für {case_id} startet ...")

        result = subprocess.run(command, cwd=REPO)

        metadata = json.loads(
            (output / "metadata.json").read_text(
                encoding="utf-8"
            )
        )

        print("Ursprünglicher Exit-Code:",
              metadata["build_exit_code"])
        print("Neuer Exit-Code:", result.returncode)

        if result.returncode != metadata["build_exit_code"]:
            raise RuntimeError(
                f"Abweichender Build-Exit-Code bei {case_id}"
            )

        count = 0

        if source_reports.exists():
            for report in source_reports.iterdir():
                if report.is_file() and report.suffix in (".xml", ".txt"):
                    reports_output.mkdir(
                        parents=True, exist_ok=True
                    )

                    shutil.copy2(
                        report,
                        reports_output / report.name
                    )
                    count += 1

        if count > 0:
            relative = reports_output.relative_to(REPO)

            git(
                "-c", "core.longpaths=true",
                "add", "-f", "--", relative.as_posix()
            )

            git(
                "commit", "-m",
                f"Add Surefire reports for {case_id}"
            )

        print(f"{case_id}: {count} Surefire-Dateien gespeichert")

    finally:
        git("switch", "main")



if __name__ == "__main__":
    try:
        if len(sys.argv) == 3 and sys.argv[2] == "--reports-only":
            collect_reports(sys.argv[1])

        elif len(sys.argv) == 2:
            create_branch(sys.argv[1])

        else:
            print("Verwendung:")
            print("python scripts/run.py <fehlerfall-id>")
            print("python scripts/run.py <fehlerfall-id> --reports-only")
            sys.exit(1)

    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Fehler: {error}")
        sys.exit(1)
