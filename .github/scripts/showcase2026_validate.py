#!/usr/bin/env python3
"""Check one showcase2026 submission, or every file a pull request touches."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

LIMIT = 1048576
FIELDS = {"login", "author", "name", "description", "github", "demo", "images"}
AUTHOR_RE = re.compile(r"^[A-Z][a-z]+ [a-z]+$")
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
GITHUB_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$")
PROJECT_RE = re.compile(
    r"^showcase2026/projects/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)\.json$"
)
IMAGE_RE = re.compile(
    r"^showcase2026/images/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)"
    r"-0[1-3]\.(jpg|jpeg|png|webp)$"
)


def login_of(path):
    match = PROJECT_RE.match(path) or IMAGE_RE.match(path)
    return match.group(1) if match else None


def image_kind(path):
    header = path.read_bytes()[:16]
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(header) >= 12 and header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "webp"
    return None


def expected_kind(suffix):
    return {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}[suffix]


def validate_login(login, root=Path("showcase2026")):
    errors = []
    if not LOGIN_RE.fullmatch(login):
        return [f"GitHub 用户名不合格: {login}"]

    project = root / "projects" / f"{login}.json"
    if not project.is_file():
        return [f"缺少 {project.as_posix()}"]

    try:
        data = json.loads(project.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"JSON 无法解析: {exc}"]

    if not isinstance(data, dict):
        return ["JSON 必须是一个对象，不能是数组"]

    if set(data) != FIELDS:
        errors.append(f"字段必须正好是 {sorted(FIELDS)}，现在是 {sorted(data)}")

    if data.get("login") != login:
        errors.append("login 与文件名不一致")

    author = data.get("author")
    if not isinstance(author, str) or not AUTHOR_RE.fullmatch(author):
        errors.append(
            "author 必须是拼音：姓只有首字母大写，名全部小写，中间一个空格。"
            "例如 Zhang san、Ouyang xiu。不能写成 张三、Zhang San、zhang san、Zhang xiao ming。"
            f"现在是 {author!r}"
        )

    for field in ("name", "description"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or value != value.strip() or "\n" in value:
            errors.append(f"{field} 必须是不换行、前后没有空格的非空字符串")
    description = data.get("description")
    if isinstance(description, str) and len(description) > 80:
        errors.append("description 超过 80 字")

    github = data.get("github")
    if not isinstance(github, str) or not GITHUB_RE.fullmatch(github):
        errors.append("github 必须是 https://github.com/用户名/仓库名")
    elif github.rstrip("/").rsplit("/", 1)[-1] == "designer-github-guide":
        errors.append("github 要填作品仓库，不能是展示墙仓库")

    demo = data.get("demo")
    if demo != "" and not (isinstance(demo, str) and demo.startswith("https://") and " " not in demo):
        errors.append("demo 只能是空字符串或以 https:// 开头")

    images = data.get("images")
    image_re = re.compile(
        rf"^images/{re.escape(login)}-0[1-3]\.(jpg|jpeg|png|webp)$"
    )
    listed = []
    if not isinstance(images, list) or not 1 <= len(images) <= 3:
        errors.append("images 必须是 1 到 3 条路径")
    else:
        for rel in images:
            if not isinstance(rel, str) or not image_re.fullmatch(rel):
                errors.append(f"路径必须是 images/{login}-01.jpg 这种写法，现在是 {rel!r}")
                continue
            listed.append(rel)
            path = root / rel
            if not path.is_file():
                errors.append(f"找不到文件: {rel}")
                continue
            check_image(path, errors)
        if len(listed) != len(set(listed)):
            errors.append("images 里有重复路径")

    folder = root / "images"
    if folder.is_dir():
        for path in sorted(folder.glob(f"{login}-*")):
            rel = f"images/{path.name}"
            if rel not in listed:
                errors.append(f"图片没有写进 json: {rel}")
            elif not image_re.fullmatch(rel):
                errors.append(f"图片文件名不合格: {path.name}")

    return errors


def check_image(path, errors):
    size = path.stat().st_size
    if size > LIMIT:
        errors.append(f"{path.as_posix()} 有 {size} 字节，超过 1048576")
        return
    suffix = path.suffix.lower().lstrip(".")
    kind = image_kind(path)
    if kind is None or expected_kind(suffix) != kind:
        errors.append(f"{path.as_posix()} 的内容和扩展名对不上，请换成真正的 jpg、png 或 webp")


def changed_paths(base):
    proc = subprocess.run(
        ["git", "diff", "--name-status", "--find-renames", base, "HEAD"],
        check=True,
        text=True,
        capture_output=True,
    )
    paths = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        paths.extend(parts[1:])
    return paths


def validate_pull_request(base):
    paths = changed_paths(base)
    if not paths:
        return ["这次 PR 没有改动文件"]

    errors = []
    logins = set()
    for path in paths:
        login = login_of(path)
        if login is None:
            errors.append(f"这个文件不能出现在展示墙 PR 里: {path}")
            continue
        logins.add(login)

    if errors:
        return errors
    if len(logins) != 1:
        return [f"一次 PR 只能有一个学生，现在是 {sorted(logins)}"]
    return validate_login(logins.pop())


def main():
    if len(sys.argv) == 2 and sys.argv[1] != "--pr":
        errors = validate_login(sys.argv[1])
    elif len(sys.argv) == 2 and sys.argv[1] == "--pr":
        base = os.environ.get("BASE_SHA", "")
        if not base:
            print("缺少 BASE_SHA", file=sys.stderr)
            return 2
        errors = validate_pull_request(base)
    else:
        print("用法: showcase2026_validate.py <login>  或  showcase2026_validate.py --pr", file=sys.stderr)
        return 2

    if errors:
        print("\n".join(errors))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
