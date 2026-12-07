"""Original HDR sky palettes and directional-light presets for review."""
from math import cos, radians, sin

# Zenith, horizon and below-horizon ambient radiance, then sun elevation, yaw, tint and power.
LOOKS = {
    "clear": ((.20,.37,.69),(.82,.90,.96),(.12,.14,.15),None),
    "sunrise": ((.10,.23,.52),(.95,.54,.30),(.11,.09,.13),(8,-128,(1,.56,.29),1.75)),
    "sunset": ((.095,.16,.37),(1.1,.39,.16),(.085,.064,.086),(5,72,(1,.39,.18),2.6)),
    "overcast": ((.42,.46,.52),(.64,.67,.71),(.130,.12,.12),(50,-30,(.87,.95,1),.35)),
    "rain": ((.23,.265,.31),(.39,.43,.46),(.078,.091,.10),(51,-30,(.89,.94,1),.17)),
    "night": ((.009,.017,.045),(.050,.058,.092),(.023,.022,.03),(0,0,(.65,.74,1),0)),
}


def sun_pose(yaw, elevation):
    yaw = radians(yaw)*.5
    pitch = radians(-elevation)*.5
    return [cos(yaw)*sin(pitch),sin(yaw)*cos(pitch),-sin(yaw)*sin(pitch),cos(yaw)*cos(pitch)]
