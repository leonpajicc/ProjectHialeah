"""Portable public escalator metadata and the Hialeah module bindings."""
from uuid import UUID


def compose(profiles, steps):
    tracks = []
    for name, profile in sorted(profiles.items()):
        x, bottom, incline, top, exit_north, rise, speed, direction, width = profile
        slots = steps.get(name, {})
        if sorted(slots) != list(range(len(slots))) or not slots:
            raise ValueError(f"Incomplete escalator step belt: {name}")
        if not (bottom < incline < top < exit_north and rise > 0 and speed > 0
                and width > 0 and direction in (-1, 1)):
            raise ValueError(f"Invalid escalator profile: {name}")
        tracks.append({
            "name": name, "center_east_m": x, "north_path_m": [bottom, incline, top, exit_north],
            "rise_m": rise, "speed_mps": speed, "direction": direction, "tread_width_m": width,
            "step_entities": [slots[i] for i in range(len(slots))],
        })
    if set(steps) != set(profiles):
        raise ValueError("Escalator tracks and step belts do not match")
    return tracks


def install(assets, district):
    lines = ["#pragma once", "#include <array>", "#include <span>",
             "namespace brickell_escalators {",
             "using vice::runtime::module::EntityId;",
             "struct Track {",
             "    double east, bottom, incline, top, exit_north, rise, speed, direction, width;",
             "    std::span<const EntityId> steps;",
             "};"]
    rows = []
    for index, track in enumerate(district.get("escalators", [])):
        name = f"steps_{index}"
        lines.append(f"inline constexpr std::array {name}{{")
        for identifier in track["step_entities"]:
            values = ", ".join(f"0x{byte:02x}" for byte in UUID(identifier).bytes)
            lines.append("    EntityId{{" + values + "}},")
        lines.append("};")
        values = [track["center_east_m"], *track["north_path_m"], track["rise_m"], track["speed_mps"],
                  track["direction"], track["tread_width_m"]]
        rows.append("    Track{" + ", ".join(f"{value:.9g}" for value in values) + f", {name}" + "},")
    lines += [f"inline constexpr std::array<Track, {len(rows)}> tracks{{", *rows, "};", "}"]
    (assets / "escalator_bindings.hpp").write_text("\n".join(lines) + "\n", encoding="utf-8")
