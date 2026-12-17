"""Render-only sail form for the mapped Brickell canopy review.

The two authored arch bands share one mathematical roof and cloth profile.
No navigation, collision, or scene lighting uses this module.
"""

from dataclasses import dataclass
from math import ceil, cos, pi, sin


@dataclass(frozen=True)
class Span:
    vertical: bool
    start: float
    end: float
    centre: float
    width: float
    phase: float

    def point(self, along, across, z):
        offset = across*self.width/2
        return (self.centre-offset, along, z) if self.vertical else (along, self.centre+offset, z)


SPANS = (Span(False,-3,190,38.6,22.6,.10), Span(True,50,171,120,25,.63))
SPAN_SECTIONS = 16
CHORD_SECTIONS = 5


def station_centers(span):
    count = ceil((span.end-span.start)/3.6)
    pitch = (span.end-span.start)/count
    return tuple(span.start+(i+.5)*pitch for i in range(count))


def roof_height(span, along, across):
    t = (along-span.start)/(span.end-span.start)
    # Lift one terminal more than the other and keep broad midspan dips.
    # The sill-side planes are allowed to be different heights.
    wave = .44*sin(2*pi*(1.62*t+span.phase)) + .26*cos(2*pi*(3.2*t+span.phase))
    ends = .82*(1-t)**9 + 1.20*t**9
    arch = .36*across**2 + .27*across*cos(2*pi*t+span.phase)
    return 19.05+wave+ends+arch


def roof_point(span, along, across):
    return span.point(along, across, roof_height(span,along,across))


def blade_point(span, station, across, chord, skin=0):
    arch = max(0.0, 1-across*across)
    t = (station-span.start)/(span.end-span.start)
    # A single lightly twisted airfoil from attachment to attachment;
    # give the taut leading edge and the lower trailing edge their own lay.
    phase = 2*pi*(2.8*t+span.phase)
    sweep = .48*across + (.67+.13*sin(phase))*arch
    chord_width = 1.25+(.98+.10*cos(phase))*arch
    along = station+sweep+(chord-.5)*chord_width
    sag = (.94+.21*sin(phase+.7))*arch**.65
    roll = .22*sin(pi*chord)*arch
    twist = (.29*across+.09*cos(phase))*(chord-.5)
    z = roof_height(span,along,across)-.31-sag-.24*chord-roll+twist+skin
    return span.point(along,across,z)


def blade_mesh(span, station):
    """One closed thin sheet. All chord cells share vertices across the span."""
    stride = CHORD_SECTIONS+1
    count = (SPAN_SECTIONS+1)*stride
    thickness = .036
    vertices = tuple(
        blade_point(span,station,2*i/SPAN_SECTIONS-1,j/CHORD_SECTIONS,skin)
        for skin in (.5*thickness,-.5*thickness)
        for i in range(SPAN_SECTIONS+1)
        for j in range(CHORD_SECTIONS+1)
    )
    top = tuple((i*stride+j, i*stride+j+1, (i+1)*stride+j+1, (i+1)*stride+j)
                for i in range(SPAN_SECTIONS) for j in range(CHORD_SECTIONS))
    bottom = tuple(tuple(i+count for i in reversed(face)) for face in top)
    # The boundary loops share every top/bottom edge, rather than using
    # overlapping sealed quads or cylinder seams at each subdivision.
    perimeter = (
        tuple(range(stride))
        + tuple(i*stride+CHORD_SECTIONS for i in range(1,SPAN_SECTIONS+1))
        + tuple(SPAN_SECTIONS*stride+j for j in range(CHORD_SECTIONS-1,-1,-1))
        + tuple(i*stride for i in range(SPAN_SECTIONS-1,0,-1))
    )
    hem = tuple((b,a,a+count,b+count) for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]))
    return vertices, top+bottom+hem


def divisions(span, pitch):
    count = ceil((span.end-span.start)/pitch)
    return tuple(span.start+(span.end-span.start)*i/count for i in range(count+1))
