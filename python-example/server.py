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
    return {"notation": notation, "rolls": rolls, "modifier": modifier, "total": total, "sides": sides}


def spoken_roll(rolled):
    """给模型看的结果。玩家听到的是口语，卡片里的 notation 仍是表达式。"""
    count = len(rolled["rolls"])
    sides = rolled["sides"]
    head = f"掷了一个 {sides} 面骰子" if count == 1 else f"掷了 {count} 个 {sides} 面骰子"
    body = f"{head}，点数是 {'、'.join(str(n) for n in rolled['rolls'])}"
    modifier = rolled["modifier"]
    if modifier == 0:
        return f"{body}。" if count == 1 else f"{body}，合计 {rolled['total']}。"
    adjust = f"再加 {modifier}" if modifier > 0 else f"再减 {-modifier}"
    return f"{body}，{adjust}，合计 {rolled['total']}。"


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


CHOICE_OPTIONS = 6
CHOICE_LABEL = 80
CHOICE_VALUE = 200
CHOICE_PROMPT = 200


def one_line(raw, limit):
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.split())
    if not text or len(text) > limit:
        return None
    return text


def show_choices(args):
    args = args or {}
    options = args.get("options")
    if not isinstance(options, list) or not 1 <= len(options) <= CHOICE_OPTIONS:
        return {"isError": True, "text": f"选项需要 1–{CHOICE_OPTIONS} 个。"}
    prompt = ""
    if args.get("prompt") not in (None, ""):
        prompt = one_line(args.get("prompt"), CHOICE_PROMPT)
        if not prompt:
            return {"isError": True, "text": f"prompt 需要是不超过 {CHOICE_PROMPT} 字的文字。"}
    cleaned = []
    for index, item in enumerate(options, start=1):
        if not isinstance(item, dict):
            return {"isError": True, "text": f"第 {index} 个选项必须是对象。"}
        label = one_line(item.get("label"), CHOICE_LABEL)
        if not label:
            return {"isError": True, "text": f"第 {index} 个选项的 label 必填，且不超过 {CHOICE_LABEL} 字。"}
        row = {"label": label}
        if item.get("value") not in (None, ""):
            value = one_line(item.get("value"), CHOICE_VALUE)
            if not value:
                return {"isError": True, "text": f"第 {index} 个选项的 value 需要是不超过 {CHOICE_VALUE} 字的文字。"}
            if value != label:
                row["value"] = value
        cleaned.append(row)
    card = {"type": "choice", "prompt": prompt, "options": cleaned} if prompt else {"type": "choice", "options": cleaned}
    head = f"{prompt}\n" if prompt else ""
    lines = [f"{opt['label']}（发出「{opt['value']}」）" if opt.get("value") else opt["label"] for opt in cleaned]
    return {"text": f"{head}可点选项：{'、'.join(lines)}。用户也可以直接打字。", "card": card}


TOOLS = [
    {
        "name": "roll_dice",
        "description": "用安全随机掷骰，并返回骰子卡片。notation 填表达式，例如 1d20、2d6+3，面数只接受 4、6、8、10、12、20、100。返回文字用口语。对玩家说「掷一个 20 面骰子」，不要说 1d20、d20 或 NdM。",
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
    {
        "name": "show_choices",
        "description": "把一组可点选项交给用户。用户仍可自己打字。label 是按钮文字，value 是点下去发出的那句话；不写 value 就发 label。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "可选提示，例如：接下来你打算做什么？"},
                "options": {
                    "type": "array",
                    "description": "1–6 个选项。每项 label 必填，value 可选。",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string", "description": "按钮文字，最多 80 字"},
                            "value": {"type": "string", "description": "点下去发出的用户消息，最多 200 字。不写就发 label"},
                        },
                        "required": ["label"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["options"],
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
                "text": "notation 无法识别。写成 1d20、2d6+3 或 1d20-1：颗数 1–20，面数只能是 4、6、8、10、12、20、100，修正值 -100–100。",
            }
        return {
            "text": spoken_roll(rolled),
            "card": {
                "type": "dice",
                "notation": rolled["notation"],
                "rolls": rolled["rolls"],
                "modifier": rolled["modifier"],
                "total": rolled["total"],
            },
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
    if name == "show_choices":
        return show_choices(args)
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
