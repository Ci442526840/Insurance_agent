#!/usr/bin/env python3
"""安心保部署配置向导：一键启用 SiliconFlow 向量模型。

用法（Windows 本地 / Linux 服务器均可，仅依赖 Python 标准库）：
    python deploy/configure.py --siliconflow-key 你的Key（pk- 或 sk- 开头均可）

交互模式（不传 key 时按提示输入，输入不回显）：
    python deploy/configure.py

预演模式（只显示将修改的键，不写文件、自动脱敏）：
    python deploy/configure.py --dry-run

脚本做三件事：
    1. 生成/更新 agent-service/.env —— 启用 BAAI/bge-m3 云端向量；
    2. 写入 deploy/milvus/user.yaml —— 配置 Milvus 服务端重排模型 Key；
    3. 生成/更新 deploy/.env —— 基础设施密码与端口。

已有配置会被保留：脚本只覆盖向量相关键与显式传入的键，不改动你的 LLM 密钥、
JWT 密钥、数据库密码（除非显式传参）。可重复运行，结果幂等。
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENT_ENV_EXAMPLE = ROOT / "agent-service" / ".env.example"
AGENT_ENV = ROOT / "agent-service" / ".env"
DEPLOY_ENV_EXAMPLE = ROOT / "deploy" / ".env.example"
DEPLOY_ENV = ROOT / "deploy" / ".env"
MILVUS_USER_YAML = ROOT / "deploy" / "milvus" / "user.yaml"

SILICONFLOW_BASE_URL = "https://api.siliconflow.cn/v1"
EMBEDDING_MODEL = "BAAI/bge-m3"
EMBEDDING_DIMENSIONS = "1024"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"

ENV_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=")


def mask(value: str) -> str:
    """脱敏显示密钥，避免日志/终端泄露。"""
    value = value.strip()
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}****{value[-4:]}"


def read_env(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def merge_env(lines: list[str], updates: dict[str, str]) -> tuple[list[str], list[str]]:
    """把 updates 合并进 env 行列表，返回 (新行, 变更的键)。保留注释与顺序。"""
    seen: set[str] = set()
    changed: list[str] = []
    out: list[str] = []

    for line in lines:
        match = ENV_KEY_RE.match(line)
        if match and match.group(1) in updates:
            key = match.group(1)
            new_value = updates[key]
            out.append(f"{key}={new_value}")
            seen.add(key)
            changed.append(key)
        else:
            out.append(line)

    for key, value in updates.items():
        if key not in seen:
            out.append(f"{key}={value}")
            changed.append(key)

    return out, changed


def write_env(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    if os.name == "posix":
        path.chmod(0o600)


def update_yaml_apikey(path: Path, apikey: str, dry_run: bool) -> bool:
    """替换 user.yaml 中 credential.siliconflow_apikey.apikey 的值。

    真实 user.yaml 含密钥、已被 .gitignore 忽略，新克隆的仓库中不存在。
    此时自动从 user.yaml.example 模板生成，保证全新服务器一键可用。
    """
    # 模板固定在项目内，不依赖传入文件名（缩进重建等分支都要用它）。
    template = ROOT / "deploy" / "milvus" / "user.yaml.example"

    # Docker 挂载宿主机不存在的路径时会自动创建同名空目录。若上一步曾注释掉
    # user.yaml 挂载、恢复挂载后未生成文件就 up，user.yaml 就会变成目录，
    # 直接 read_text() 会抛 IsADirectoryError。这里显式识别并清理。
    if path.is_dir():
        if dry_run:
            print(f"[预演] {path.relative_to(ROOT)} 是目录（Docker 挂载误建），需删除后从模板生成")
            return True
        try:
            path.rmdir()  # 仅空目录可删，非空则不冒险
        except OSError:
            print(
                f"[错误] {path.relative_to(ROOT)} 是非空目录，请确认内容后手动删除：\n"
                f"       rm -rf {path}",
                file=sys.stderr,
            )
            return False
        print(f"[已清理] {path.relative_to(ROOT)}: 移除 Docker 挂载误建的空目录")

    need_template = not path.exists()
    if not need_template:
        text = path.read_text(encoding="utf-8")
        # 顶格 apikey 说明缩进丢失（手工误写/粘贴丢空格），Milvus 解析不到凭据。
        # 直接按模板重建，避免只替换 key 却留下错误层级。
        if re.search(r"(?m)^apikey\s*:", text):
            need_template = True
            print(f"[已修正] {path.relative_to(ROOT)}: 缩进错误，将从模板重建")

    if need_template:
        if not template.exists():
            print(f"[警告] 未找到 {path.relative_to(ROOT)} 或其模板 {template.relative_to(ROOT)}")
            return False
        if dry_run:
            print(f"[预演] 将从模板生成 {path.relative_to(ROOT)} 并写入重排 Key ({mask(apikey)})")
            return True
        text = template.read_text(encoding="utf-8")
    pattern = re.compile(r"(?m)^(\s*apikey:\s*)(.*?)\s*$")
    match = pattern.search(text)
    if not match:
        print(f"[警告] {path.relative_to(ROOT)} 中未找到 apikey 字段，请手工填写")
        return False
    old = match.group(2).strip().strip('"\'')
    if old == apikey:
        print(f"[无需修改] Milvus 重排 Key 已是当前值 ({mask(apikey)})")
        return True
    new_text = text[: match.start()] + f'{match.group(1)}"{apikey}"' + text[match.end() :]
    if dry_run:
        print(f"[预演] {path.relative_to(ROOT)}: apikey {mask(old)} -> {mask(apikey)}")
    else:
        path.write_text(new_text, encoding="utf-8")
        if os.name == "posix":
            path.chmod(0o600)
        print(f"[已写入] {path.relative_to(ROOT)}: 重排 Key ({mask(apikey)})")
    return True


def prompt_secret(label: str, env_var: str, required: bool = True) -> str:
    """优先读命令行/环境变量，否则交互输入（不回显）。"""
    value = os.environ.get(env_var, "").strip()
    if value:
        return value
    if not sys.stdin.isatty():
        if required:
            print(f"[错误] 非交互环境请传入 --{env_var.lower().replace('_', '-')} 或设置 {env_var}", file=sys.stderr)
            sys.exit(2)
        return ""
    if required:
        return getpass.getpass(f"请输入{label}（输入不回显）: ").strip()
    return input(f"请输入{label}（可留空）: ").strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="一键配置安心保 SiliconFlow 向量模型",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--siliconflow-key", help="SiliconFlow API Key；也可用环境变量 SILICONFLOW_KEY")
    parser.add_argument("--jwt-secret", help="JWT 签名密钥；不传则保留现有值")
    parser.add_argument("--db-password", help="PostgreSQL 密码；不传则保留现有值")
    parser.add_argument("--minio-password", help="MinIO 密码；不传则保留现有值")
    parser.add_argument("--dry-run", action="store_true", help="只预演，不写任何文件")
    return parser


def main() -> int:
    args = build_parser().parse_args()

    sf_key = (args.siliconflow_key or prompt_secret("SiliconFlow API Key", "SILICONFLOW_KEY")).strip()
    # 不校验 Key 前缀：SiliconFlow 的 Key 以 pk- 或 sk- 开头均可能出现，以控制台实际值为准。

    # ---------- 1. 后端 env ----------
    base_lines = read_env(AGENT_ENV_EXAMPLE) or read_env(AGENT_ENV)
    agent_lines = read_env(AGENT_ENV) or base_lines
    agent_updates = {
        "EMBEDDING_PROVIDER": "openai",
        "EMBEDDING_BASE_URL": SILICONFLOW_BASE_URL,
        "EMBEDDING_API_KEY": sf_key,
        "EMBEDDING_MODEL": EMBEDDING_MODEL,
        "EMBEDDING_DIMENSIONS": EMBEDDING_DIMENSIONS,
        "SILICONFLOW_API_KEY": sf_key,
    }
    if args.jwt_secret:
        agent_updates["JWT_SECRET"] = args.jwt_secret
    agent_new, agent_changed = merge_env(agent_lines, agent_updates)
    if args.dry_run:
        print(f"[预演] {AGENT_ENV.relative_to(ROOT)} 将更新: {', '.join(agent_changed)}")
        print(f"       EMBEDDING_API_KEY={mask(sf_key)}   EMBEDDING_MODEL={EMBEDDING_MODEL}")
    else:
        write_env(AGENT_ENV, agent_new)
        print(f"[已写入] {AGENT_ENV.relative_to(ROOT)}: 向量模型已切换为 {EMBEDDING_MODEL}")

    # ---------- 2. Milvus 重排 Key ----------
    update_yaml_apikey(MILVUS_USER_YAML, sf_key, args.dry_run)
    print(f"       重排模型: {RERANK_MODEL}（由 Milvus 服务端调用）")

    # ---------- 3. 基础设施 env ----------
    deploy_lines = read_env(DEPLOY_ENV) or read_env(DEPLOY_ENV_EXAMPLE)
    deploy_updates: dict[str, str] = {}
    if args.db_password:
        deploy_updates["POSTGRES_PASSWORD"] = args.db_password
    if args.minio_password:
        deploy_updates["MINIO_ROOT_PASSWORD"] = args.minio_password
    if deploy_updates:
        deploy_new, deploy_changed = merge_env(deploy_lines, deploy_updates)
        if args.dry_run:
            print(f"[预演] {DEPLOY_ENV.relative_to(ROOT)} 将更新: {', '.join(deploy_changed)}")
        else:
            write_env(DEPLOY_ENV, deploy_new)
            print(f"[已写入] {DEPLOY_ENV.relative_to(ROOT)}: {', '.join(deploy_changed)}")
    elif not DEPLOY_ENV.exists():
        if args.dry_run:
            print(f"[预演] 将从模板生成 {DEPLOY_ENV.relative_to(ROOT)}")
        else:
            write_env(DEPLOY_ENV, read_env(DEPLOY_ENV_EXAMPLE))
            print(f"[已生成] {DEPLOY_ENV.relative_to(ROOT)}（请按实际情况修改密码）")

    # ---------- 收尾提示 ----------
    print("\n下一步：")
    print("  1) 确认 agent-service/.env 中 LLM（DASHSCOPE_*）与 JWT_SECRET 已配置；")
    print("  2) docker compose -f deploy/docker-compose.yml up -d --build；")
    print("  3) 重建向量索引：docker compose -f deploy/docker-compose.yml exec agent-service \\")
    print("       /opt/venv/bin/python scripts/ingest_rag.py")
    print("  注意：切换向量模型后必须重建索引，不同模型的向量空间不能混用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
