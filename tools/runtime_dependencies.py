"""Print the installed runtime dependency closure for a reviewed constraints file.

Read-only: does not install packages or alter the virtual environment.
Training/plotting/test extras are deliberately not pulled into the app runtime.
"""
from importlib.metadata import distribution
from pathlib import Path
from packaging.markers import default_environment
from packaging.requirements import Requirement


def runtime_closure():
    root = Path(__file__).resolve().parents[1]
    pending = [Requirement(line).name for line in (root/"requirements.txt").read_text().splitlines()
               if line.strip() and not line.startswith(("#", "-"))]
    found = {}
    environment = default_environment()
    environment["extra"] = ""
    while pending:
        package = distribution(pending.pop())
        name = package.metadata["Name"]
        key = name.lower().replace("_", "-")
        if key in found:
            continue
        found[key] = (name, package.version)
        for raw in package.requires or []:
            requirement = Requirement(raw)
            if not requirement.marker or requirement.marker.evaluate(environment):
                pending.append(requirement.name)
    return sorted(found.values(), key=lambda item: item[0].lower())


if __name__ == "__main__":
    for name, version in runtime_closure():
        print(f"{name}=={version}")
