"""Record Cycles lighting terms and visible Principled inputs for the Redland review."""

import bpy


def enable_lighting_passes(scene):
    layer = scene.view_layers[0]
    for channel in (
        "normal", "z", "shadow", "ambient_occlusion", "emit", "environment",
        "diffuse_direct", "diffuse_indirect", "diffuse_color",
        "glossy_direct", "glossy_indirect", "glossy_color",
        "transmission_direct", "transmission_indirect", "transmission_color",
    ):
        setattr(layer, f"use_pass_{channel}", True)

    inputs = (
        ("PrincipledBaseColor", "COLOR", "Base Color", "Color"),
        ("PrincipledRoughness", "VALUE", "Roughness", "Value"),
        ("PrincipledMetallic", "VALUE", "Metallic", "Value"),
    )
    for name, kind, _, _ in inputs:
        entry = next((aov for aov in layer.aovs if aov.name == name), None)
        if entry is None:
            entry = layer.aovs.add()
            entry.name = name
        entry.type = kind

    for material in bpy.data.materials:
        if not material.users or not material.use_nodes or material.node_tree is None:
            continue
        tree = material.node_tree
        choices = [node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"]
        if len(choices) != 1:
            continue
        shader = choices[0]
        for name, _, source, target in inputs:
            node = next((node for node in tree.nodes
                         if node.type == "OUTPUT_AOV" and node.aov_name == name), None)
            if node is None:
                node = tree.nodes.new("ShaderNodeOutputAOV")
                node.aov_name = name
            authored = shader.inputs[source]
            if authored.is_linked:
                tree.links.new(authored.links[0].from_socket, node.inputs[target])
            else:
                node.inputs[target].default_value = authored.default_value
