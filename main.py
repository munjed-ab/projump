#!/usr/bin/env python3
import os
import sys
import subprocess
import argparse
import tempfile
import tomllib
from pathlib import Path

CONFIG_PATH = Path.home() / ".projump.toml"

EXAMPLE_CONFIG = """
[[projects]]
name = "clipstack"
description = "clipboard history manager"
path = "~/projects/python/clipstack"

[[projects]]
name = "standup"
description = "git standup generator"
path = "~/projects/python/standup"
""".strip()


def load_projects():
    if not CONFIG_PATH.exists():
        print(f"no config found at {CONFIG_PATH}")
        print(f"create it like this:\n\n{EXAMPLE_CONFIG}\n")
        sys.exit(1)
    with open(CONFIG_PATH, "rb") as f:
        config = tomllib.load(f)
    return config.get("projects", [])


def save_project(name, description, path):
    existing = CONFIG_PATH.read_text() if CONFIG_PATH.exists() else ""
    block = f'\n[[projects]]\nname = "{name}"\ndescription = "{description}"\npath = "{path}"\n'
    CONFIG_PATH.write_text(existing.rstrip() + "\n" + block)


def ensure_fzf():
    try:
        subprocess.run(["fzf", "--version"], capture_output=True, check=True)
        return
    except FileNotFoundError:
        pass
    print("fzf not found, installing via apt...")
    result = subprocess.run(["sudo", "apt", "install", "-y", "fzf"])
    if result.returncode != 0:
        print("could not install fzf — install manually: https://github.com/junegunn/fzf")
        sys.exit(1)
    print("fzf installed\n")


def pick(projects):
    ensure_fzf()

    if not projects:
        print("no projects in ~/.projump.toml")
        sys.exit(1)

    lines = []
    for p in projects:
        name  = p.get("name", "")
        desc  = p.get("description", "")
        path  = str(Path(p.get("path", "")).expanduser())
        short = path.replace(str(Path.home()), "~")
        lines.append(f"{path}\t{name}  —  {desc}  ({short})")

    fzf_input = "\n".join(lines).encode()

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".projump")
    os.close(tmp_fd)

    tty = open("/dev/tty", "rb+", buffering=0)
    proc = subprocess.Popen(
        ["fzf", "--delimiter=\t", "--with-nth=2", "--no-sort",
         "--height=50%", "--reverse", "--prompt=jump> ", "--info=inline"],
        stdin=subprocess.PIPE,
        stdout=open(tmp_path, "wb"),
        stderr=tty,
    )
    proc.stdin.write(fzf_input)
    proc.stdin.close()
    returncode = proc.wait()
    tty.close()

    if returncode != 0:
        os.unlink(tmp_path)
        sys.exit(0)

    selected = open(tmp_path).read().strip()
    os.unlink(tmp_path)

    if not selected:
        sys.exit(0)

    return selected.split("\t")[0]


def main():
    parser = argparse.ArgumentParser(prog="projump", description="jump to any project and open neovim")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("list", help="list all projects")

    p_add = sub.add_parser("add", help="add a project to ~/.projump.toml")
    p_add.add_argument("path")
    p_add.add_argument("--name",        default="", help="project name (default: folder name)")
    p_add.add_argument("--description", default="", help="short description")

    args = parser.parse_args()

    if args.cmd == "list":
        projects = load_projects()
        if not projects:
            print("no projects in ~/.projump.toml")
            return
        for p in projects:
            print(f"{p.get('name',''):<25}  {p.get('description',''):<40}  {p.get('path','')}")

    elif args.cmd == "add":
        p    = Path(args.path).expanduser().resolve()
        name = args.name or p.name
        save_project(name, args.description, str(p))
        print(f"added: {name} -> {p}")

    else:
        projects = load_projects()
        target   = pick(projects)
        if not target or not Path(target).is_dir():
            print(f"path not found: {target}", file=sys.stderr)
            sys.exit(1)
        subprocess.run(["nvim", "."], cwd=target)


if __name__ == "__main__":
    main()
