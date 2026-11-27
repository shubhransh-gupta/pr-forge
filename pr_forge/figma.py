"""
Token-pruned Figma design fetcher and summarizer.

Converts verbose Figma REST API trees into compact UI specs (hierarchy, layout,
spacing, corner radius, hex colors, typography, and copy) to minimize LLM tokens.
"""

from typing import Any, Dict, List, Optional
import requests

from .pr_parser import FigmaReference


def _rgba_to_hex(color: Dict[str, Any]) -> str:
    r = int(round(color.get("r", 0) * 255))
    g = int(round(color.get("g", 0) * 255))
    b = int(round(color.get("b", 0) * 255))
    a = color.get("a", 1.0)
    if a < 0.99:
        return f"#{r:02X}{g:02X}{b:02X}@{a:.2f}"
    return f"#{r:02X}{g:02X}{b:02X}"


def prune_figma_node(node: Dict[str, Any], depth: int = 0, max_depth: int = 5) -> Dict[str, Any]:
    """Strip vector/geometry noise and keep only UI-relevant layout and styling properties."""
    summary: Dict[str, Any] = {
        "name": node.get("name", ""),
        "type": node.get("type", ""),
    }

    if node.get("characters"):
        summary["text"] = node["characters"][:160]

    box = node.get("absoluteBoundingBox")
    if box:
        summary["size"] = f"{int(round(box.get('width', 0)))}x{int(round(box.get('height', 0)))}"

    if node.get("layoutMode") and node.get("layoutMode") != "NONE":
        summary["layout"] = {
            "axis": node["layoutMode"],
            "gap": node.get("itemSpacing", 0),
            "pad": [
                node.get("paddingTop", 0),
                node.get("paddingRight", 0),
                node.get("paddingBottom", 0),
                node.get("paddingLeft", 0),
            ],
        }

    if node.get("cornerRadius"):
        summary["radius"] = node["cornerRadius"]

    fills = [
        _rgba_to_hex(f["color"])
        for f in node.get("fills", [])
        if f.get("visible", True) and f.get("type") == "SOLID" and "color" in f
    ]
    if fills:
        summary["fills"] = fills[:2]

    style = node.get("style")
    if style and isinstance(style, dict):
        font_desc = f"{style.get('fontFamily', '')} {style.get('fontSize', '')}w{style.get('fontWeight', '')}".strip()
        if font_desc:
            summary["font"] = font_desc

    children = node.get("children") or []
    if children and depth < max_depth:
        summary["children"] = [
            prune_figma_node(c, depth + 1, max_depth)
            for c in children[:18]
            if c.get("visible", True)
        ]
    elif children:
        summary["children_count"] = len(children)

    return summary


def format_pruned_tree(node: Dict[str, Any], indent: int = 0) -> List[str]:
    """Format a pruned Figma node dictionary into ultra-compact indented lines."""
    pad = "  " * indent
    parts = [f"{pad}- {node.get('type')}: \"{node.get('name')}\""]
    meta: List[str] = []
    if "size" in node:
        meta.append(node["size"])
    if "layout" in node:
        lay = node["layout"]
        meta.append(f"{lay['axis']} gap={lay['gap']} pad={lay['pad']}")
    if "radius" in node:
        meta.append(f"r={node['radius']}")
    if "fills" in node:
        meta.append(f"fill={','.join(node['fills'])}")
    if "font" in node:
        meta.append(f"font=({node['font']})")
    if "text" in node:
        meta.append(f"text=\"{node['text']}\"")
    if "children_count" in node:
        meta.append(f"children={node['children_count']}")

    lines = [f"{parts[0]} ({'; '.join(meta)})" if meta else parts[0]]
    for child in node.get("children", []):
        lines.extend(format_pruned_tree(child, indent + 1))
    return lines


def resolve_figma_context(refs: List[FigmaReference], figma_token: Optional[str] = None) -> str:
    """Resolve Figma references into a compact text specification."""
    if not refs:
        return ""

    blocks: List[str] = []
    for ref in refs:
        if ref.inline_spec:
            blocks.append(f"[Figma Spec]\n{ref.inline_spec.strip()}")

        if not ref.file_key:
            continue

        if not figma_token:
            blocks.append(
                f"[Figma Reference] file={ref.file_key} node={ref.node_id or 'root'} "
                "(Set FIGMA_TOKEN to fetch live layout/tokens)"
            )
            continue

        headers = {"X-Figma-Token": figma_token}
        try:
            if ref.node_id:
                url = f"https://api.figma.com/v1/files/{ref.file_key}/nodes?ids={ref.node_id}&depth=5"
                resp = requests.get(url, headers=headers, timeout=20)
                resp.raise_for_status()
                nodes_map = resp.json().get("nodes", {})
                for nid, wrapper in nodes_map.items():
                    doc = wrapper.get("document")
                    if doc:
                        pruned = prune_figma_node(doc)
                        lines = format_pruned_tree(pruned)[:80]
                        blocks.append(f"[Figma Node {nid}]\n" + "\n".join(lines))
            else:
                url = f"https://api.figma.com/v1/files/{ref.file_key}?depth=3"
                resp = requests.get(url, headers=headers, timeout=20)
                resp.raise_for_status()
                doc = resp.json().get("document")
                if doc:
                    pruned = prune_figma_node(doc, max_depth=3)
                    lines = format_pruned_tree(pruned)[:80]
                    blocks.append(f"[Figma File {ref.file_key}]\n" + "\n".join(lines))
        except Exception as exc:
            blocks.append(f"[Figma Fetch Warning] file={ref.file_key}: {exc}")

    return "\n\n".join(blocks).strip()
