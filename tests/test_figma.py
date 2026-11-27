from pr_forge.figma import format_pruned_tree, prune_figma_node


def test_prune_figma_node_strips_noise_and_formats_tree():
    raw_node = {
        "id": "1:2",
        "name": "Card",
        "type": "FRAME",
        "layoutMode": "VERTICAL",
        "itemSpacing": 12,
        "paddingTop": 16,
        "paddingRight": 16,
        "paddingBottom": 16,
        "paddingLeft": 16,
        "cornerRadius": 16,
        "absoluteBoundingBox": {"x": 0, "y": 0, "width": 320, "height": 180},
        "fills": [{"type": "SOLID", "visible": True, "color": {"r": 1.0, "g": 0.0, "b": 0.0, "a": 1.0}}],
        "fillGeometry": [{"path": "M0 0 L100 100 " * 50}],
        "children": [
            {
                "id": "1:3",
                "name": "Title",
                "type": "TEXT",
                "characters": "Workout",
                "style": {"fontFamily": "SF Pro", "fontSize": 20, "fontWeight": 700},
            },
            {
                "id": "1:4",
                "name": "HiddenLayer",
                "type": "RECTANGLE",
                "visible": False,
            },
        ],
    }

    pruned = prune_figma_node(raw_node)
    assert "fillGeometry" not in pruned
    assert pruned["size"] == "320x180"
    assert pruned["fills"] == ["#FF0000"]
    assert len(pruned["children"]) == 1
    assert pruned["children"][0]["text"] == "Workout"

    lines = format_pruned_tree(pruned)
    text = "\n".join(lines)
    assert "VERTICAL gap=12" in text
    assert "r=16" in text
    assert 'text="Workout"' in text
