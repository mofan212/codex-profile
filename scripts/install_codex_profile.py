#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path


MANIFEST_NAME = ".agents-profile-install.json"
MANIFEST_SCHEMA_VERSION = 1
REFERENCE_URL = "https://github.com/mofan212/codex-profile"


def user_home():
    if os.name == "nt" and os.environ.get("USERPROFILE"):
        return Path(os.environ["USERPROFILE"])
    return Path.home()


def default_codex_home():
    return user_home() / ".codex"


def default_agents_home():
    return user_home() / ".agents"


def optional_home(path):
    target_home = Path(path).expanduser()
    if not target_home.is_dir():
        print(f"skip optional directory {target_home} (not an existing directory)")
        return None
    return target_home.resolve()


def configure_output():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")


def confirm_install(skip_confirmation, input_func=None):
    if skip_confirmation:
        return

    input_func = input if input_func is None else input_func
    try:
        answer = input_func("确认按上述范围执行安装？[y/N]：").strip().lower()
    except (EOFError, KeyboardInterrupt) as exc:
        raise SystemExit("安装已取消。非交互执行请使用 --yes。") from exc
    if answer not in {"y", "yes"}:
        raise SystemExit("安装已取消。")


def is_relative_to(path, parent):
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def validate_target_home(target_home, repo_root):
    if is_relative_to(target_home, repo_root):
        raise SystemExit(f"Refusing to install into repository path: {target_home}")
    if target_home == target_home.parent:
        raise SystemExit(f"Refusing to install into filesystem root: {target_home}")


def copy_file(source, target, dry_run):
    print(f"copy {source} -> {target}")
    if dry_run:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def replace_directory(source, target, dry_run):
    print(f"replace {target} <- {source}")
    if dry_run:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=target.parent, prefix=".profile-"))
    staged = work / "new"
    backup = work / "old"
    try:
        shutil.copytree(source, staged)
        if os.path.lexists(target):
            target.rename(backup)
        staged.rename(target)
    except BaseException:
        try:
            if os.path.lexists(backup):
                backup.rename(target)
        except OSError as exc:
            raise SystemExit(f"Cannot restore {target}. Backup retained at {backup}") from exc
        finally:
            if os.path.lexists(staged):
                remove_entry(staged)
        work.rmdir()
        raise

    # 新版已就位，清理失败不能中断后续安装和清单写入。
    try:
        if os.path.lexists(backup):
            remove_entry(backup)
        work.rmdir()
    except OSError as exc:
        print(f"Warning: installed {target}, but could not finish cleanup in {work}: {exc}", file=sys.stderr)


def is_safe_skill_name(name):
    return (
        isinstance(name, str)
        and bool(name)
        and name == name.rstrip(" .")
        and not any(char in name for char in "/\\:\0")
    )


def current_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def current_timezone():
    offset = datetime.now().astimezone().strftime("%z")
    if not offset:
        return "local"
    return f"UTC{offset[:3]}:{offset[3:]}"


def load_manifest(manifest_path):
    if not manifest_path.is_file():
        return {"skills": set(), "created_at": None}

    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid install manifest: {manifest_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise SystemExit(f"Invalid install manifest format: {manifest_path}")

    skills = data.get("skills", [])
    if not isinstance(skills, list):
        raise SystemExit(f"Invalid install manifest skills list: {manifest_path}")

    invalid_names = [name for name in skills if not is_safe_skill_name(name)]
    if invalid_names:
        raise SystemExit(f"Invalid skill names in install manifest: {invalid_names}")

    created_at = data.get("created_at")
    if created_at is not None and not isinstance(created_at, str):
        raise SystemExit(f"Invalid install manifest created_at: {manifest_path}")

    return {"skills": set(skills), "created_at": created_at}


def write_manifest(manifest_path, skill_names, previous_manifest, dry_run):
    print(f"write manifest {manifest_path}")
    if dry_run:
        return
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    now = current_timestamp()
    data = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "created_at": previous_manifest.get("created_at") or now,
        "updated_at": now,
        "timezone": current_timezone(),
        "reference": REFERENCE_URL,
        "skills": sorted(skill_names),
    }
    with tempfile.TemporaryDirectory(dir=manifest_path.parent, prefix=".profile-") as directory:
        pending = Path(directory) / manifest_path.name
        with pending.open("w", encoding="utf-8", newline="\n") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
        pending.replace(manifest_path)


def validate_skills_target(path):
    # 父目录已解析为真实路径，只允许替换单个 Skill 链接。
    if os.path.lexists(path) and (path.resolve() != path or not path.is_dir()):
        raise SystemExit(f"Refusing to use redirected or non-directory skills path: {path}")


def retry_readonly_file(func, path, exc_info):
    error = exc_info[1]
    if os.name != "nt" or func is not os.unlink or not isinstance(error, PermissionError):
        raise error
    # 只修改普通只读文件，避免影响链接指向的内容。
    info = os.lstat(path)
    readonly = info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
    if not readonly or not stat.S_ISREG(info.st_mode) or info.st_nlink > 1:
        raise error
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_entry(path):
    # lstat 保留链接本身。Windows 目录联接用 rmdir 摘除，不能递归进入。
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        path.unlink()
    elif os.name == "nt" and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        path.rmdir()
    else:
        shutil.rmtree(path, onerror=retry_readonly_file)


def remove_installed_skill(skill_name, skills_target, dry_run):
    if not is_safe_skill_name(skill_name):
        raise SystemExit(f"Refusing to remove invalid skill name: {skill_name}")

    target = skills_target / skill_name
    # 不区分大小写的文件系统上，旧名称可能已指向刚安装的新名称。
    if not skills_target.is_dir() or skill_name not in os.listdir(skills_target):
        print(f"skip missing removed skill {target}")
        return

    print(f"remove removed skill {target}")
    if not dry_run:
        remove_entry(target)


def main():
    configure_output()

    parser = argparse.ArgumentParser(
        description=(
            "Install profile/global-rules.md to ~/.codex/AGENTS.md and "
            "~/.gemini/GEMINI.md only when the respective home directory exists. "
            "Install shared skills to ~/.agents/skills. Also install "
            "profile/dsh-global-rules.md to ~/.dsh/AGENTS.md when the "
            "~/.dsh directory already exists, and skills to "
            "~/.workbuddy/skills when the ~/.workbuddy directory already exists."
        )
    )
    parser.add_argument(
        "--codex-home",
        default=str(default_codex_home()),
        help="Codex home directory (must already exist). Default: ~/.codex",
    )
    parser.add_argument(
        "--agents-home",
        default=str(default_agents_home()),
        help="Shared agents home directory. Default: ~/.agents",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned changes without writing files.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the confirmation prompt for a real install.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    codex_home = optional_home(args.codex_home)
    agents_home = Path(args.agents_home).expanduser().resolve()
    skills_homes = [agents_home]
    gemini_home = optional_home(user_home() / ".gemini")
    dsh_home = optional_home(user_home() / ".dsh")
    workbuddy_home = optional_home(user_home() / ".workbuddy")
    if workbuddy_home is not None and workbuddy_home not in skills_homes:
        skills_homes.append(workbuddy_home)

    install_homes = list(skills_homes)
    for rules_home in (codex_home, gemini_home, dsh_home):
        if rules_home is not None and rules_home not in install_homes:
            install_homes.append(rules_home)

    for target_home in install_homes:
        validate_target_home(target_home, repo_root)

    profile_root = repo_root / "profile"
    global_rules_source = profile_root / "global-rules.md"
    dsh_rules_source = profile_root / "dsh-global-rules.md"
    skills_source = profile_root / "skills"

    if (codex_home is not None or gemini_home is not None) and not global_rules_source.is_file():
        raise SystemExit("profile/global-rules.md not found")
    if dsh_home is not None and not dsh_rules_source.is_file():
        raise SystemExit("profile/dsh-global-rules.md not found")
    if not skills_source.is_dir():
        raise SystemExit("profile/skills directory not found")

    rules_installs = []
    if codex_home is not None:
        rules_installs.append((global_rules_source, codex_home / "AGENTS.md"))
    if gemini_home is not None:
        rules_installs.append((global_rules_source, gemini_home / "GEMINI.md"))
    if dsh_home is not None and dsh_home != codex_home:
        rules_installs.append((dsh_rules_source, dsh_home / "AGENTS.md"))

    skill_dirs = sorted(path for path in skills_source.iterdir() if path.is_dir())
    current_skill_names = {skill_dir.name for skill_dir in skill_dirs}
    previous_manifests = {
        target_home: load_manifest(target_home / MANIFEST_NAME)
        for target_home in skills_homes
    }
    skills_targets = [target_home / "skills" for target_home in skills_homes]
    for target in skills_targets:
        validate_skills_target(target)

    print(
        f"重要提示：真实安装会整体替换 {'、'.join(map(str, skills_targets))} 中的同名 Skill，"
        "不会合并目录，也不会保留目标同名 Skill 目录中的额外文件。"
        "同时会删除本脚本上次安装过、但当前 profile/skills 中已不存在的 Skill。"
    )
    for rules_source, rules_target in rules_installs:
        print(f"重要提示：仓库中的 profile/{rules_source.name} 会覆盖安装为 {rules_target}。")
    if not args.dry_run:
        confirm_install(args.yes)

    for rules_source, rules_target in rules_installs:
        copy_file(rules_source, rules_target, args.dry_run)

    for target_home, previous_manifest in previous_manifests.items():
        skills_target = target_home / "skills"
        for skill_dir in skill_dirs:
            replace_directory(skill_dir, skills_target / skill_dir.name, args.dry_run)

        for skill_name in sorted(previous_manifest["skills"] - current_skill_names):
            remove_installed_skill(skill_name, skills_target, args.dry_run)

        write_manifest(target_home / MANIFEST_NAME, current_skill_names, previous_manifest, args.dry_run)

    if args.dry_run:
        print(f"Dry run completed for {', '.join(map(str, install_homes))}")
    else:
        rules_summary = ", ".join(
            f"profile/{source.name} -> {target}" for source, target in rules_installs
        )
        summary = [rules_summary] if rules_summary else []
        summary.append(f"skills -> {', '.join(map(str, skills_targets))}")
        print(f"Profile installed: {', '.join(summary)}")


if __name__ == "__main__":
    main()
