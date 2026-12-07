"""Editable café fit-out, based on an original plan."""
from math import cos, sin, tau

from geometry import Assembly


def cafe(model):
    art = model.batch("Café", "Limestone café shell and open storefront")
    model.solid(art,"Café rear wall",(19.75,2.75,2.04),(.34,15.5,4.08),"plaster")
    model.solid(art,"Café south return",(13,-4.85,2.04),(13.6,.27,4.08),"plaster")
    model.solid(art,"Café north return",(13,10.35,2.04),(13.6,.30,4.08),"plaster")
    art.box((13,2.75,.022),(13.55,15.4,.045),"terrazzo")
    art.box((13,2.75,3.93),(13.3,15.4,.12),"plaster")
    for a,b in ((-4.85,-1.75),(1.59,10.35)):
        middle = (a+b)/2
        model.collider(f"Café glazed frontage {a}",(6.22,middle,1.70),(.16,b-a,3.40))
        count = round((b-a)/1.5)
        for i in range(count):
            y = a + i*(b-a)/count
            art.box((6.24,y,1.76),(.144,.050,3.52),"bronze")
            edge = y+(b-a)/count
            art.box((6.24, (y+edge)/2,.12+2.99/2),(.016,edge-y-.052,2.99),"store glass")
    for y in (-1.75,1.59,10.35):
        art.box((6.24,y,1.75),(.145,.061,3.50),"bronze")
    art.box((6.24,2.75,3.52),(.21,15.15,.76),"walnut")
    art.box((6.15,2.75,3.16),(.045,15.15,.035),"light strip")
    model.label("Café","CALIZA", (6.12,-.10,3.48), .46, (1.5707963,0,-1.5707963), "light strip")
    model.label("Café","COFFEE   /   BAKERY", (6.12,-.10,3.23), .12,
                (1.5707963,0,-1.5707963), "painted ivory")

    art = model.batch("Café", "Fluted coffee bar, shelving and equipment")
    model.collider("Café main counter", (16.53,2.35,.50), (1.1,7.10,1.0))
    art.round_box((16.53,2.35,.47),(1.05,7.11,.94),.20,"walnut")
    art.round_box((16.53,2.35,.98),(1.18,7.27,.080),.22,"honed green")
    for index in range(72):
        y = -.98+index*.094
        art.cylinder((15.997,y,.49),.022,.864,"walnut",8)
    art.box((16.10,2.42,.13),(.09,6.57,.035),"bronze")
    art.round_box((16.54,2.72,1.18),(.55,1.16,.41),.09,"steel")
    art.round_box((16.31,2.72,1.05),(.38,1.08,.065),.06,"bronze")
    for y in (2.43,2.72,3.01):
        art.cylinder((16.00,y,1.125),.038,.10,"painted ivory",16,top=.045)
        art.line(((16.32,y,1.25),(16.00,y,1.25)),.019,"steel")
    for y in (1.63,3.67):
        art.cylinder((16.61,y,1.21),.113,.40,"bronze")
        art.cylinder((16.61,y,1.52),.094,.23,"canopy glass",16,top=.11)
    art.box((18.89,3.1,1.62),(.08,9.9,2.73),"honed green")
    for z in (.92,1.46,2.0,2.54):
        art.box((18.65,3.1,z),(.52,9.93,.055),"walnut")
        art.box((18.43,3.1,z-.01),(.035,9.93,.020),"light strip")
    for i in range(24):
        y = -1.67+i*.41
        z = 1.60 + .54*(i%3)
        art.cylinder((18.58,y,z),.066,.23,("painted ivory","honed green","bronze")[i%3],12,.053)
        art.cylinder((18.58,y,z+.12),.057,.027,"walnut",12)
    for i in range(6):
        y = -.68+i*1.18
        art.line(((16.52,y,3.89),(16.52,y,2.44)),.012,"bronze")
        art.cylinder((16.52,y,2.38),.225,.20,"bronze",24,top=.06)
        art.cylinder((16.52,y,2.27),.159,.027,"light strip",20)
    model.label("Café","ESPRESSO     FILTER     PASTRY", (18.33,2.9,3.20), .22,
                (1.5707963,0,-1.5707963), "light strip")

    art = model.batch("Café", "Banquette with stone tables and upholstered seating")
    art.round_box((10.74,9.58,.25),(9,.86,.48),.18,"walnut")
    art.round_box((10.74,9.56,.55),(9,.86,.15),.19,"leather")
    art.round_box((10.74,9.93,.86),(9,.28,.64),.11,"leather")
    for i in range(4):
        x = 8.36+i*1.82
        table(model, x,8.22)
        seat(model, x,7.40,0)
    for x,y in ((9.11,-2.63),(12.11,-2.42),(10.65,4.17)):
        table(model,x,y)
        seat(model,x-.69,y,tau/4)
        seat(model,x+.69,y,-tau/4)

    for panel in range(5):
        x = 9.1+1.72*panel
        art.round_box((x,10.15,2.34),(1.35,.12,1.65),.05,"walnut")
        art.box((x,10.079,2.34),(1.25,.025,1.55),"plaster")
        for n in range(4):
            dot_x, dot_z = x-.31+n*.21,2.35+.31*(-1)**n
            art.line(((dot_x,10.066,dot_z),(dot_x,10.035,dot_z)),.16,
                     "honed green" if (panel+n)%3 else "bronze",24)
    model.planter("Café","Dining room planter",(12.5,6.1,0),(2.4,.95),0)
    for i in range(6):
        y = -4+i*2.8
        art.box((12.70,y,3.84),(11.0,.068,.10),"bronze")
        art.box((11.44,y,3.79),(2.8,.037,.011),"light strip")
        if i%2 == 0:
            model.lamp(f"Café table wash {i}",(11.26,y,3.52),(1,.86,.69),7.2,8.0)
    for i,y in enumerate((-.6,2.43,5.35)):
        model.lamp(f"Café bar pool {i}",(16.37,y,2.14),(1,.79,.57),2.2,4.8)
    model.lamp("Café side fill",(14.35,8.3,3.55),(1,.89,.74),4.0,7.0)


def table(model,x,y):
    def build():
        art = Assembly("Bistro table")
        art.cylinder((0,0,.038),.306,.075,"bronze",24)
        art.cylinder((0,0,.37),.043,.66,"bronze",12)
        art.cylinder((0,0,.744),.411,.062,"honed green",28)
        art.cylinder((0,0,.716),.408,.014,"bronze",28)
        art.cylinder((.11,.08,.792),.078,.019,"painted ivory",20)
        art.cylinder((.11,.08,.828),.038,.065,"painted ivory",18,top=.044)
        art.line([(.11,.119+.044*cos(i*tau/12),.835+.033*sin(i*tau/12))
                  for i in range(13)],.007,"painted ivory",5)
        return art
    model.place("Café","Bistro table",(x,y,0),build)
    model.collider(f"Bistro table {x}/{y}",(x,y,.39),(.78,.78,.78))


def seat(model,x,y,angle):
    def build():
        art = Assembly("Cane-back dining chair")
        art.round_box((0,0,.46),(.50,.53,.12),.105,"leather")
        for dx in (-.184,.184):
            for dy in (-.186,.186):
                art.line(((dx*1.19,dy*1.08,.01),(dx,dy,.48)),.021,"walnut",8)
            art.line(((dx,.19,.43),(dx,.25,.86)),.026,"walnut",8)
        art.line(((-.193,.25,.86),(-.13,.27,.92),(.13,.27,.92),(.193,.25,.86)),
                 .034,"walnut",8)
        for i in range(11):
            x = -.164+i*.033
            art.line(((x,.212,.59),(x,.253,.889)),.009,"fabric",4)
        return art
    model.place("Café","Cane-back dining chair",(x,y,0),build,angle)
