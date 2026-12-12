"""Original arcade composition. Exterior vocabulary follows the source register."""
from math import atan2, hypot, pi, sin, cos

from geometry import Assembly


def street(model):
    art = model.batch("Street", "Arrival, roadway and curbs")
    model.solid(art, "Road bed", (0,-16,-.43), (66,12,.62), "asphalt")
    model.solid(art, "Pavement along avenue", (0,-9,-.17), (66,5,.34), "granite")
    model.solid(art, "Arcade limestone paving", (0,11,-.22), (41,36,.44), "stone")
    for x in range(-20, 21):
        art.box((x,11,.0001), (.012,36,.001), "joint")
    for y in range(-7,30):
        art.box((0,y,.001), (41,.012,.001), "joint")
    for x in range(-31,33,4):
        art.box((x,-15,-.117), (2.2,.11,.006), "road paint")
        if abs(x) > 4:
            art.box((x,-11.15,-.06), (3.95,.31,.12), "granite")
    for x in range(-3,4):
        art.box((x*1.02,-16,-.116), (.52,9.2,.006), "road paint")
    for index, x in enumerate((-17, 17)):
        art.box((x,-10.95,-.10), (.90,.60,.045), "bronze")
        for bolt in range(9):
            art.box((x-.38+bolt*.09,-10.94,-.074), (.032,.40,.014), "joint")
        model.planter("Street", f"Entry grove {index+1}", (x,-6,0), (4.6,2.2), 2)
    # Sloped transition from the roadway into the pedestrian forecourt.
    art.quad(((-3.4,-12,-.12),(3.4,-12,-.12),(3.4,-11,0),(-3.4,-11,0)), "granite")
    model.collider("Curb ramp", (0,-11.49,-.118), (6.8,1.03,.12), (atan2(.12,1),0,0))
    for side in (-1,1):
        for y in (-6.5,6.5,19.5):
            x = side*19.95
            art.line(((x,y,0),(x,y,5.2),(x-side*.55,y,5.8),
                      (x-side*1.36,y,5.8)),.073,"bronze",10)
            art.box((x-side*1.38,y,5.80),(.56,.24,.13),"bronze")
            art.box((x-side*1.38,y,5.73),(.46,.18,.022),"light strip")



def ribbon(model):
    art = model.batch("Canopy", "Folded glass canopy and textile foils")
    columns = 8
    bays = 17

    def roof(s, t):
        y = -7 + 35*t
        half = 7.4 + .8*sin(t*pi*1.2)
        x = (s-.5)*2*half + .65*sin(t*2*pi)
        z = 12.4 + 1.45*sin(t*2*pi-.35) + 1.25*(s-.5) + 4.1*(s-.5)**2
        return x, y, z

    for section in range(bays):
        t0, t1 = section/bays, (section+1)/bays
        for col in range(columns):
            s0, s1 = col/columns, (col+1)/columns
            a,b,c,d = roof(s0,t0),roof(s1,t0),roof(s1,t1),roof(s0,t1)
            art.panel((a,b,c,d), .014, "canopy glass")
            art.line((a,b), .046, "steel", 4)
            art.line((a,d), .038, "steel", 4)
            art.line((a,c), .019, "steel", 4)
            if section == bays-1:
                art.line((d,c), .043, "steel", 4)
            if col == columns-1:
                art.line((b,c), .043, "steel", 4)

    for side in (0,1):
        art.line([roof(side,t/34) for t in range(35)], .14, "steel", 8)
        for n in (1,5,9,13,16):
            t = n/bays
            tip = roof(side,t)
            foot = ((1 if side else -1)*(8.3+.24*sin(n)),tip[1]-.75,8.35)
            art.line((foot,tip), .19, "steel", 10)
            art.line((foot,roof(.86 if side else .14,t-.035)), .104, "steel", 8)
            art.cylinder(foot, .29, .08, "bronze")

    for blade in range(9):
        edge, keel = [], []
        for index in range(33):
            t = index/32
            s = .075 + .103*blade
            longitudinal = .037 + t*.91 + .026*sin(.8*blade)
            x,y,z = roof(s + .055*sin(t*2*pi+blade*.65), longitudinal)
            depth = (.17 + 1.7*sin(pi*t)**.74) * (.55+.45*sin(pi*t+blade*.47)**2)
            edge.append((x,y,z-.29))
            keel.append((x+.38*sin(t*pi+blade*.38),y,z-.29-depth))
        for i in range(len(edge)-1):
            art.panel((edge[i],edge[i+1],keel[i+1],keel[i]), .012, "fabric")
        art.line(edge, .026, "steel")
        art.line(keel, .02, "fabric", 5)
        for station in (3,11,19,27):
            x,y,z = edge[station]
            art.line(((x,y,z), (x,y,z+.34)), .026, "steel", 5)


def balustrade(model, art, name, start, stop, slope=False):
    x,y,z = start
    xx,yy,zz = stop
    length = hypot(xx-x,yy-y)
    sections = max(1, round(length/1.36))
    for i in range(sections):
        t0, t1 = i/sections, (i+1)/sections
        a = (x+(xx-x)*t0, y+(yy-y)*t0, z+(zz-z)*t0)
        b = (x+(xx-x)*t1, y+(yy-y)*t1, z+(zz-z)*t1)
        art.panel(((*a[:2],a[2]+.15), (*b[:2],b[2]+.15), (*b[:2],b[2]+.98), (*a[:2],a[2]+.98)),
                  .018, "balustrade")
        art.line(((*a[:2],a[2]+.055),(*a[:2],a[2]+1.03)), .028, "bronze", 5)
    art.line(((x,y,z+1.08),(xx,yy,zz+1.08)), .045, "bronze")
    art.line(((x,y,z+.12),(xx,yy,zz+.12)), .035, "steel")
    # The physical guard follows the same endpoints, including the stair pitch.
    yaw = atan2(yy-y,xx-x)
    pitch = atan2(zz-z,length) if slope else 0
    model.collider(name, ((x+xx)/2,(y+yy)/2,(z+zz)/2+.53),
                   (hypot(length,zz-z),.16,1.0), (0,-pitch,yaw))


def terrace(model):
    for side in (-1,1):
        name = "West galleries" if side < 0 else "East galleries"
        art = model.batch(name, "Podium decks and channel set glazing")
        for level in (4.25,8.45):
            model.solid(art, f"{name} deck {level}", (side*12.8,11,level-.22),(14.8,35,.44), "stone")
            art.box((side*5.35,11,level-.22),(.105,35,.37), "bronze")
            art.box((side*5.28,11,level-.39),(.11,35,.035), "light strip")
            if level == 4.25:
                balustrade(model,art,f"{name} near rail",(side*5.30,-6.50,level),
                           (side*5.30,17.85,level))
                balustrade(model,art,f"{name} far rail",(side*5.30,22.20,level),
                           (side*5.30,28.50,level))
            else:
                balustrade(model,art,f"{name} long rail {level}",(side*5.30,-6.50,level),
                           (side*5.30,28.50,level))
            balustrade(model,art,f"{name} entry rail {level}",(side*5.36,-6.50,level),(side*20.15,-6.50,level))
        for y in (-5.9,2.9,11.7,20.5,28.0):
            model.solid(art,f"{name} column {y}",(side*6.05,y,4.15),(.54,.83,8.3),"granite")
            art.box((side*6.05,y,.14),(.59,.88,.28),"bronze")
        for bay in range(11):
            y = -5.0 + 3.15*bay
            for z in (6.25,10.47):
                art.box((side*13.9,y,z),(.13,3.1,3.87),"tower glass" if bay%4 != 1 else "tower blue")
                art.box((side*13.79,y-1.55,z),(.17,.041,3.99),"steel")
        model.solid(art,f"{name} interior wall",(side*13.95,11,6.30),(.20,35.0,4.10),"plaster")
        model.planter(name,f"{name} terrace planting",(side*8.7,24.5,4.25),(3.5,1.45),1)

    bridge_and_stair(model)
    model.planter("Circulation","Atrium planting island",(1.8,24,0),(5.8,2.7),2)
    model.planter("Circulation","Arrival planting island",(-5.1,-2.5,0),(3.2,1.8),1)


def bridge_and_stair(model, escalator_opening=None):
    art = model.batch("Circulation", "Open stair and link bridge")
    width, run, rise = 2.55, 8.84, 4.25
    cx, start, count = -3.92, 8.0, 26
    for i in range(count):
        z = rise*(i+1)/count
        y = start + run*(i+.5)/count
        art.box((cx,y,z-.085),(width,run/count+.008,.17),"granite")
        art.box((cx,y-run/count/2+.027,z+.002),(width-.055,.025,.009),"bronze")
        art.box((cx,y,z-.21),(1.57,run/count+.018,.11),"plaster")
    # Narrow enough to clear the rail, and smooth underfoot for the capsule.
    model.collider("Stair walking surface", (cx,start+run/2+.045,rise/2-.092),
                   (width-.03,hypot(run,rise),.20), (atan2(rise,run),0,0))
    for side in (-1,1):
        x = cx+side*1.23
        balustrade(model, art, f"Stair rail {side}", (x,start,0), (x,start+run,rise), True)
    model.solid(art,"Stair landing",(-3.91,18.46,4.08),(2.73,3.25,.34),"stone")
    model.solid(art,"Link bridge",(-.10,20.05,4.05),(10.74,4.2,.40),"stone")
    balustrade(model,art,"Bridge north rail",(-5.32,22.14,rise),(5.33,22.14,rise))
    if escalator_opening is None:
        balustrade(model,art,"Bridge south rail",(-2.56,17.97,rise),(5.33,17.97,rise))
    else:
        left, right = escalator_opening
        balustrade(model,art,"Bridge south rail west",(-2.56,17.97,rise),(left,17.97,rise))
        balustrade(model,art,"Bridge south rail east",(right,17.97,rise),(5.33,17.97,rise))
    balustrade(model,art,"Stair landing east rail",(-2.56,16.84,rise),(-2.56,17.97,rise))
    balustrade(model,art,"Stair landing west rail",(-5.27,16.84,rise),(-5.27,17.97,rise))

def skyline(model):
    # Deliberately different architectural massing for the three distant silhouettes.
    specs = (
        ("Setback residential", -17,30,18,14,31,3.3,1.38,"tower glass"),
        ("Office slab", 21,27,16,18,20,3.9,.34,"tower blue"),
        ("Slender hotel", 6,44,12.5,15,35,3.2,.83,"tower glass"),
    )
    for name,x,y,w,d,levels,interval,edge,material in specs:
        art = model.batch("Skyline",name)
        for level in range(levels):
            z = 9 + level*interval
            inset = (2.0 if level >= levels-4 else 0.0) if name != "Office slab" else 0.0
            shift = (-.75 if level >= 12 else 0) if name == "Office slab" else (.65 if level >= levels-4 else 0)
            xx, aw, ad = x+shift, w-inset, d-inset
            art.box((xx,y,z+interval*.47),(aw,ad,interval*.93),material)
            art.box((xx,y,z),(aw+edge,ad+edge,.16 if name != "Office slab" else .23),"granite")
            for j in range(1,10):
                u = (j/10-.5)*aw
                art.box((xx+u,y-ad/2-.025,z+interval*.48),(.046,.075,interval*.93),"steel")
                art.box((xx+u,y+ad/2+.025,z+interval*.48),(.046,.075,interval*.93),"steel")
            for j in range(1,7):
                u = (j/7-.5)*ad
                art.box((xx-aw/2-.025,y+u,z+interval*.48),(.075,.051,interval*.93),"steel")
                art.box((xx+aw/2+.025,y+u,z+interval*.48),(.075,.051,interval*.93),"steel")
        art.box((x,y,9+levels*interval+.6),(w-3,d-3,1.60),"bronze")


def context(model):
    art = model.batch("City context","Across-street office podium and transverse façades")
    art.box((0,-26,-.45),(85,15,.61),"asphalt")
    art.box((0,-22.7,-.12),(66,2.8,.24),"granite")
    for x,w,h in ((-22,17,32),(-5,16,25),(14.5,20.0,38),(31,11,21)):
        for level in range(round(h/3.3)):
            z = level*3.3 + 2
            art.box((x,-31.6,z),(w,13,3.16),"tower blue" if level%3 else "tower glass")
            art.box((x,-31.5,z-1.64),(w+.20,13.3,.21),"granite")
            for panel in range(round(w/1.42)+1):
                offset = (panel/max(1,round(w/1.42))-.5)*w
                art.box((x+offset,-25.04,z),(.052,.12,3.12),"steel")
        art.box((x,-25.02,3.54),(w+.17,.29,.45),"bronze")
        art.box((x,-25.01,3.01),(w*.82,.22,.034),"light strip")
    for x in (-13.5,-.25,11.7):
        model.planter("City context",f"Offsite streetscape {x}",(x,-22.9,0),(2.6,1.45),1)

    art = model.batch("City context","Rear public viaduct and palm court")
    art.box((0,40,-.45),(90,22,.66),"asphalt")
    art.box((0,34,0),(64,5.0,.15),"stone")
    for x in (-22,-9,5,19,29):
        art.box((x,34.8,4.45),(.85,1.2,8.90),"granite")
    for y in (33.9,35.4):
        art.box((0,y,8.96),(66,1.30,.65),"granite")
        art.box((0,y,9.33),(66,.22,.14),"steel")
    for x in (-12.9,14.5):
        model.planter("City context",f"Rear plaza grove {x}",(x,32.55,.07),(4.1,1.88),2)

    art = model.batch("West galleries","Ground-floor arcade wall, brick piers and benches")
    model.solid(art,"West arcade outer wall",(-17.6,10.10,1.95),(.42,33.3,3.9),"plaster")
    for y in (-5.42,2,9.8,17.5,25):
        art.box((-15.83,y,1.99),(.41,.92,3.98),"granite")
        art.round_box((-12.18,y,.33),(1.18,2.55,.42),.19,"stone")
        for i in range(9):
            art.box((-12.67+i*.12,y,.57),(.092,2.51,.055),"walnut")
        model.collider(f"West bench {y}",(-12.18,y,.30),(1.17,2.54,.60))
    for y in range(-3,27,3):
        art.box((-17.38,y,2.27),(.08,2.58,2.30),"bronze")
        art.box((-17.305,y,2.27),(.061,2.32,2.08),"honed green")
        for index in range(18):
            art.box((-17.24,y-1.07+index*.126,2.27),(.12,.025,2.08),"walnut")
    art = model.batch("Circulation","Soffit fins along the pedestrian galleries")
    for side in (-1,1):
        for index in range(68):
            y = -5.95+index*.50
            for z in (3.985,8.185):
                art.box((side*7.9,y,z), (5.03,.059,.090), "walnut")
    model.label("West galleries","BRICKELL   /   ARCADE",(-6.42,-6.47,3.82),.36,
                (pi/2,0,0),"light strip")
