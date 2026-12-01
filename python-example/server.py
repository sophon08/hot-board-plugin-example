#!/usr/bin/env python3
"""小冒险的 Python 对照。主站只读仓库根目录的 plugin.json，不会加载这个目录。"""

import json
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIDES = {4, 6, 8, 10, 12, 20, 100}
EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SCENES = {
    "gate": {"title": "村口石门", "asset": "scenes/gate.png", "alt": "夜色中的村口石门"},
    "cave": {"title": "山腰洞窟", "asset": "scenes/cave.png", "alt": "山腰裂开的窄洞窟"},
    "shrine": {"title": "林间神社", "asset": "scenes/shrine.png", "alt": "林间空地上的小神社"},
}
SCENE_LIST = "、".join(SCENES)


def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def roll(raw):
    match = re.fullmatch(r"(\d+)d(\d+)([+-]\d+)?", re.sub(r"\s+", "", str(raw or "")))
    if not match:
        return None
    count = int(match.group(1))
    sides = int(match.group(2))
    modifier = int(match.group(3)) if match.group(3) else 0
    if not 1 <= count <= 20 or sides not in SIDES or not -100 <= modifier <= 100:
        return None
    rolls = [secrets.randbelow(sides) + 1 for _ in range(count)]
    total = sum(rolls) + modifier
    notation = f"{count}d{sides}" + ("" if modifier == 0 else f"{modifier:+d}")
    return {"notation": notation, "rolls": rolls, "modifier": modifier, "total": total}


def asset_path(raw):
    if not isinstance(raw, str):
        return None
    rel = raw.strip().replace("\\", "/")
    if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):
        return None
    if not all(ch.isalnum() or ch in "._/-" for ch in rel):
        return None
    path = (ROOT / "assets" / rel).resolve()
    root = (ROOT / "assets").resolve()
    if path != root and root not in path.parents:
        return None
    if path.suffix.lower() not in EXTS or not path.is_file():
        return None
    return rel


def scene_of(raw):
    if not isinstance(raw, str):
        return None
    scene_id = raw.strip()
    row = SCENES.get(scene_id)
    if not row:
        return None
    return {"id": scene_id, **row}


def read_material(scene_id):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", scene_id):
        return None
    root = (ROOT / "materials").resolve()
    path = (root / "scenes" / f"{scene_id}.txt").resolve()
    if path != root and root not in path.parents:
        return None
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8").lstrip("\ufeff").strip()
    return text[:4000] if text else None


TOOLS = [
    {
        "name": "roll_dice",
        "description": "用安全随机掷骰。notation 例如 1d20、2d6+3。面数只接受 4、6、8、10、12、20、100。",
        "inputSchema": {
            "type": "object",
            "properties": {"notation": {"type": "string", "description": "骰子表达式，如 1d20 或 2d6+3"}},
            "required": ["notation"],
            "additionalProperties": False,
        },
    },
    {
        "name": "show_scene",
        "description": "按场景 id 显示预制图片。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene": {
                    "type": "string",
                    "enum": ["gate", "cave", "shrine"],
                    "description": "场景 id：gate、cave、shrine",
                }
            },
            "required": ["scene"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_scene",
        "description": "按场景 id 读取一段场景文字。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene": {
                    "type": "string",
                    "enum": ["gate", "cave", "shrine"],
                    "description": "场景 id：gate、cave、shrine",
                }
            },
            "required": ["scene"],
            "additionalProperties": False,
        },
    },
]


def call(name, args):
    args = args or {}
    if name == "roll_dice":
        rolled = roll(args.get("notation"))
        if not rolled:
            return {
                "isError": True,
                "text": "notation 无法识别。请用 NdM、NdM+K 或 NdM-K，N 为 1–20，M 为 4、6、8、10、12、20、100，修正值为 -100–100。",
            }
        mod = ""
        if rolled["modifier"] > 0:
            mod = f"，修正 +{rolled['modifier']}"
        elif rolled["modifier"] < 0:
            mod = f"，修正 {rolled['modifier']}"
        faces = "、".join(str(n) for n in rolled["rolls"])
        return {
            "text": f"{rolled['notation']} 掷出 {faces}，合计 {rolled['total']}{mod}。",
            "card": {"type": "dice", **rolled},
        }
    if name == "show_scene":
        scene = scene_of(args.get("scene"))
        if not scene:
            return {"isError": True, "text": f"没有这个场景。可用 {SCENE_LIST}。"}
        asset = asset_path(scene["asset"])
        if not asset:
            return {"isError": True, "text": "场景图片不在 assets 内。"}
        return {
            "text": f"{scene['title']}\n图片 {asset}。",
            "card": {"type": "image", "asset": asset, "alt": scene["alt"]},
        }
    if name == "read_scene":
        scene = scene_of(args.get("scene"))
        if not scene:
            return {"isError": True, "text": f"没有这个场景。可用 {SCENE_LIST}。"}
        text = read_material(scene["id"])
        if not text:
            return {"isError": True, "text": "没有这段场景文字。"}
        return {"text": text}
    return {"isError": True, "text": f"未知工具 {name}"}


def main():
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            msg = json.loads(text)
        except json.JSONDecodeError:
            continue
        method = msg.get("method")
        msg_id = msg.get("id", None)
        if isinstance(method, str) and method.startswith("notifications/"):
            continue

        def reply(result, msg_id=msg_id):
            if msg_id is not None:
                send({"jsonrpc": "2.0", "id": msg_id, "result": result})

        def fail(message, msg_id=msg_id):
            if msg_id is not None:
                send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": message}})

        if method == "initialize":
            reply(
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "adventure-py", "version": "0.1.0"},
                }
            )
        elif method == "ping":
            reply({})
        elif method == "tools/list":
            reply({"tools": TOOLS})
        elif method == "tools/call":
            params = msg.get("params") or {}
            out = call(params.get("name"), params.get("arguments") or {})
            result = {"content": [{"type": "text", "text": out["text"]}], "isError": bool(out.get("isError"))}
            if out.get("card"):
                result["card"] = out["card"]
            reply(result)
        else:
            fail(f"method not found: {method}")


if __name__ == "__main__":
    main()
