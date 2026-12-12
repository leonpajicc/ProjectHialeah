"""Compose native rain resources for the first-person standalone adapter."""
from uuid import UUID

from redland.geometry import Geometry
from redland.weather import rain_mesh


ADAPTER = "a9ea1ea0-4b51-4dbd-91c8-0000000000"
BANDS = [ADAPTER+f"{index:02x}" for index in range(0x51,0x54)]
WET, MESH, STREAKS = (ADAPTER+f"{index:02x}" for index in range(0x54,0x57))


def rows(data, entity):
    for resource in (data["sky_profiles"]["clear"],data["sky_profiles"]["rain"],WET,MESH,STREAKS):
        if resource not in data["resources"]:
            yield f"resource {resource}"
    for identifier in BANDS:
        pose = {"position":[0,-48,0], "rotation":[0,0,0,1], "scale":[1,1,1]}
        yield entity(identifier,pose,f"resource render_mesh {MESH} resource render_material {STREAKS}")


def install(assets, data):
    # Reuse the existing rain card mesh generator. The package can still be
    # staged without this camera-local VFX overlay in another project.
    geometry = Geometry()
    rain_mesh(geometry)
    geometry.write(assets/"meshes",lambda _: MESH)
    asphalt = data["named_materials"]["asphalt"]
    materials = assets/"materials"
    road = (materials/f"{asphalt}.vmat").read_text(encoding="utf-8")
    patch = materials/f"{WET}.vmat"
    wet_fields = {
        "id": f"id {WET}",
        "base_color": "base_color .66 .73 .77 1",
        "roughness": "roughness .34",
        "normal_scale": "normal_scale .43",
    }
    patch.write_text("\n".join(wet_fields.get(row.split()[0],row)
                               for row in road.splitlines())+"\n",encoding="utf-8")
    # The stained albedo and flat fallback textures carry through the same
    # stock blended shader as the thin rain cards used by Redland.
    plain = data["named_materials"]["painted ivory"]
    swatches = [row for row in (materials/f"{plain}.vmat").read_text().splitlines()
                if row.split()[0].endswith("_texture")]
    (materials/f"{STREAKS}.vmat").write_text(
        f'vice-render-material 5\nid {STREAKS}\nshader "shaders/vice_surface_v3.hlsl"\n'
        'vertex vice_surface_vs\nfragment vice_surface_fs\n'
        'base_color .15 .21 .24 .40\nmetallic 0\nroughness .79\nnormal_scale 0\n'
        'emissive_color .35 .43 .50\nemissive_intensity .9\n'
        'sampler linear linear linear repeat repeat repeat 1\n'+"\n".join(swatches)+"\n",encoding="utf-8")
    sun, = [row for row in data["entities"] if row["kind"]=="SUN"]
    roads = [row["id"] for row in data["entities"]
             if row["kind"]=="mesh" and row["components"].endswith(asphalt)]
    if not roads:
        raise ValueError("Weather requires an asphalt material binding")

    def cpp_id(identifier):
        return "EntityId{{"+", ".join(f"0x{value:02x}" for value in UUID(identifier).bytes)+"}}"

    def array(name,items):
        return f"inline constexpr std::array {name}{{"+", ".join(map(cpp_id,items))+"};"

    def decimal(value):
        return f"{value:.9e}F"

    constants = {"native_sun":sun["id"],"clear_sky":data["sky_profiles"]["clear"],
                 "rain_sky":data["sky_profiles"]["rain"],"dry_road":asphalt,"wet_road":WET}
    lines = ["#pragma once","#include <array>","namespace brickell_weather {",
             "using vice::runtime::module::EntityId;",
             *(f"inline constexpr auto {name} = {cpp_id(value)};" for name,value in constants.items()),
             array("roads",roads),array("bands",BANDS),
             "inline constexpr float sun_rotation[]{"+", ".join(map(decimal,sun["pose"]["rotation"]))+"};",
             "inline constexpr float sun_power = "+decimal(sun["pose"]["intensity"])+";",
             "}"]
    (assets/"weather_bindings.hpp").write_text("\n".join(lines)+"\n",encoding="utf-8")
