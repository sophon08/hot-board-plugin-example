#!/usr/bin/env node
/** 小冒险示例：stdio JSON-RPC，只用 Node 内置模块。 */
import { randomInt } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { normalize, resolve, sep } from "node:path";

const ROOT = import.meta.dirname;
const SIDES = new Set([4, 6, 8, 10, 12, 20, 100]);

const SCENES = {
  gate: { title: "村口石门", asset: "scenes/gate.png", alt: "夜色中的村口石门" },
  cave: { title: "山腰洞窟", asset: "scenes/cave.png", alt: "山腰裂开的窄洞窟" },
  shrine: { title: "林间神社", asset: "scenes/shrine.png", alt: "林间空地上的小神社" },
};

const SCENE_LIST = Object.keys(SCENES).join("、");

function send(msg) {
  process.stdout.write(`${JSON.stringify(msg)}\n`);
}

function roll(raw) {
  const m = /^(\d+)d(\d+)([+-]\d+)?$/.exec(String(raw ?? "").replace(/\s+/g, ""));
  if (!m) return null;
  const count = Number(m[1]);
  const sides = Number(m[2]);
  const modifier = m[3] ? Number(m[3]) : 0;
  if (count < 1 || count > 20 || !SIDES.has(sides) || modifier < -100 || modifier > 100) return null;
  const rolls = [];
  for (let i = 0; i < count; i += 1) rolls.push(randomInt(1, sides + 1));
  const total = rolls.reduce((sum, n) => sum + n, 0) + modifier;
  const notation = `${count}d${sides}${modifier === 0 ? "" : modifier > 0 ? `+${modifier}` : String(modifier)}`;
  return { notation, rolls, modifier, total, sides };
}

/** 给模型看的结果。玩家听到的是口语，卡片里的 notation 仍是表达式。 */
function spokenRoll(rolled) {
  const count = rolled.rolls.length;
  const head = count === 1 ? `掷了一个 ${rolled.sides} 面骰子` : `掷了 ${count} 个 ${rolled.sides} 面骰子`;
  const body = `${head}，点数是 ${rolled.rolls.join("、")}`;
  if (rolled.modifier === 0) return count === 1 ? `${body}。` : `${body}，合计 ${rolled.total}。`;
  const adjust = rolled.modifier > 0 ? `再加 ${rolled.modifier}` : `再减 ${-rolled.modifier}`;
  return `${body}，${adjust}，合计 ${rolled.total}。`;
}

function assetPath(raw) {
  if (typeof raw !== "string") return null;
  const rel = raw.trim().replace(/\\/g, "/");
  if (!rel || rel.startsWith("/") || rel.split("/").some((part) => part === "" || part === "." || part === "..")) return null;
  if (!/^[a-zA-Z0-9_./-]+$/.test(rel)) return null;
  const ext = rel.split(".").pop()?.toLowerCase() ?? "";
  if (!["png", "jpg", "jpeg", "webp", "gif"].includes(ext)) return null;
  const root = resolve(ROOT, "assets");
  const full = normalize(resolve(root, rel));
  if (full !== root && !full.startsWith(root + sep)) return null;
  if (!existsSync(full)) return null;
  return rel;
}

function sceneOf(raw) {
  if (typeof raw !== "string") return null;
  const id = raw.trim();
  if (!Object.prototype.hasOwnProperty.call(SCENES, id)) return null;
  return { id, ...SCENES[id] };
}

function readMaterial(id) {
  if (!/^[a-z][a-z0-9_]{0,31}$/.test(id)) return null;
  const root = resolve(ROOT, "materials");
  const full = normalize(resolve(root, "scenes", `${id}.txt`));
  if (full !== root && !full.startsWith(root + sep)) return null;
  if (!existsSync(full)) return null;
  const text = readFileSync(full, "utf8").replace(/^\uFEFF/, "").trim();
  return text ? text.slice(0, 4000) : null;
}

const CHOICE_OPTIONS = 6;
const CHOICE_LABEL = 80;
const CHOICE_VALUE = 200;
const CHOICE_PROMPT = 200;

function oneLine(raw, max) {
  if (typeof raw !== "string") return null;
  const text = raw.replace(/\s+/g, " ").trim();
  if (!text || text.length > max) return null;
  return text;
}

function showChoices(args) {
  const options = args?.options;
  if (!Array.isArray(options) || options.length < 1 || options.length > CHOICE_OPTIONS) {
    return { isError: true, text: `选项需要 1–${CHOICE_OPTIONS} 个。` };
  }
  let prompt = "";
  if (args?.prompt != null && args.prompt !== "") {
    prompt = oneLine(args.prompt, CHOICE_PROMPT);
    if (!prompt) return { isError: true, text: `prompt 需要是不超过 ${CHOICE_PROMPT} 字的文字。` };
  }
  const cleaned = [];
  for (let i = 0; i < options.length; i += 1) {
    const item = options[i];
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      return { isError: true, text: `第 ${i + 1} 个选项必须是对象。` };
    }
    const label = oneLine(item.label, CHOICE_LABEL);
    if (!label) return { isError: true, text: `第 ${i + 1} 个选项的 label 必填，且不超过 ${CHOICE_LABEL} 字。` };
    const row = { label };
    if (item.value != null && item.value !== "") {
      const value = oneLine(item.value, CHOICE_VALUE);
      if (!value) return { isError: true, text: `第 ${i + 1} 个选项的 value 需要是不超过 ${CHOICE_VALUE} 字的文字。` };
      if (value !== label) row.value = value;
    }
    cleaned.push(row);
  }
  const card = prompt ? { type: "choice", prompt, options: cleaned } : { type: "choice", options: cleaned };
  const head = prompt ? `${prompt}\n` : "";
  const lines = cleaned.map((opt) => (opt.value ? `${opt.label}（发出「${opt.value}」）` : opt.label));
  return { text: `${head}可点选项：${lines.join("、")}。用户也可以直接打字。`, card };
}

const TOOLS = [
  {
    name: "roll_dice",
    description: "用安全随机掷骰，并返回骰子卡片。notation 填表达式，例如 1d20、2d6+3，面数只接受 4、6、8、10、12、20、100。返回文字用口语。对玩家说「掷一个 20 面骰子」，不要说 1d20、d20 或 NdM。",
    inputSchema: {
      type: "object",
      properties: {
        notation: { type: "string", description: "骰子表达式，如 1d20 或 2d6+3" },
      },
      required: ["notation"],
      additionalProperties: false,
    },
  },
  {
    name: "show_scene",
    description: "按场景 id 显示预制图片。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。",
    inputSchema: {
      type: "object",
      properties: {
        scene: { type: "string", enum: ["gate", "cave", "shrine"], description: "场景 id：gate、cave、shrine" },
      },
      required: ["scene"],
      additionalProperties: false,
    },
  },
  {
    name: "read_scene",
    description: "按场景 id 读取一段场景文字。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。",
    inputSchema: {
      type: "object",
      properties: {
        scene: { type: "string", enum: ["gate", "cave", "shrine"], description: "场景 id：gate、cave、shrine" },
      },
      required: ["scene"],
      additionalProperties: false,
    },
  },
  {
    name: "show_choices",
    description: "把一组可点选项交给用户。用户仍可自己打字。label 是按钮文字，value 是点下去发出的那句话；不写 value 就发 label。",
    inputSchema: {
      type: "object",
      properties: {
        prompt: { type: "string", description: "可选提示，例如：接下来你打算做什么？" },
        options: {
          type: "array",
          description: "1–6 个选项。每项 label 必填，value 可选。",
          items: {
            type: "object",
            properties: {
              label: { type: "string", description: "按钮文字，最多 80 字" },
              value: { type: "string", description: "点下去发出的用户消息，最多 200 字。不写就发 label" },
            },
            required: ["label"],
            additionalProperties: false,
          },
        },
      },
      required: ["options"],
      additionalProperties: false,
    },
  },
];

function call(name, args) {
  if (name === "roll_dice") {
    const rolled = roll(args?.notation);
    if (!rolled) {
      return { isError: true, text: "notation 无法识别。写成 1d20、2d6+3 或 1d20-1：颗数 1–20，面数只能是 4、6、8、10、12、20、100，修正值 -100–100。" };
    }
    return {
      text: spokenRoll(rolled),
      card: { type: "dice", notation: rolled.notation, rolls: rolled.rolls, modifier: rolled.modifier, total: rolled.total },
    };
  }
  if (name === "show_scene") {
    const scene = sceneOf(args?.scene);
    if (!scene) return { isError: true, text: `没有这个场景。可用 ${SCENE_LIST}。` };
    const asset = assetPath(scene.asset);
    if (!asset) return { isError: true, text: "场景图片不在 assets 内。" };
    return { text: `${scene.title}\n图片 ${asset}。`, card: { type: "image", asset, alt: scene.alt } };
  }
  if (name === "read_scene") {
    const scene = sceneOf(args?.scene);
    if (!scene) return { isError: true, text: `没有这个场景。可用 ${SCENE_LIST}。` };
    const text = readMaterial(scene.id);
    if (!text) return { isError: true, text: "没有这段场景文字。" };
    return { text };
  }
  if (name === "show_choices") return showChoices(args);
  return { isError: true, text: `未知工具 ${name}` };
}

const rl = createInterface({ input: process.stdin });
rl.on("close", () => process.exit(0));
rl.on("line", (line) => {
  const text = line.trim();
  if (!text) return;
  let msg;
  try {
    msg = JSON.parse(text);
  } catch {
    return;
  }
  const { id, method } = msg;
  if (typeof method === "string" && method.startsWith("notifications/")) return;
  const reply = (result) => {
    if (id !== undefined) send({ jsonrpc: "2.0", id, result });
  };
  const fail = (message) => {
    if (id !== undefined) send({ jsonrpc: "2.0", id, error: { code: -32601, message } });
  };
  if (method === "initialize") {
    return reply({
      protocolVersion: "2025-06-18",
      capabilities: { tools: {} },
      serverInfo: { name: "adventure", version: "0.1.0" },
    });
  }
  if (method === "ping") return reply({});
  if (method === "tools/list") return reply({ tools: TOOLS });
  if (method === "tools/call") {
    const out = call(msg.params?.name, msg.params?.arguments ?? {});
    return reply({
      content: [{ type: "text", text: out.text }],
      isError: Boolean(out.isError),
      ...(out.card ? { card: out.card } : {}),
    });
  }
  return fail(`method not found: ${method}`);
});
