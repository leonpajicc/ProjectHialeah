"""Capture matching VICE lighting views and effect-isolation passes."""
import argparse
import csv
import json
import os
import pathlib
import statistics
import subprocess
import tempfile

import numpy as np
from PIL import Image

REGIONS = {
    "concrete soffit": (1030,28,1120,85),
    "shaded concrete column": (254,427,269,493),
    "sunlit paving": (704,610,780,649),
    "distant glazing": (637,226,684,267),
}
SETS = {
    "beauty": "", "no-gi": "gi", "no-reflections": "reflections",
    "no-ray-ao": "ao", "no-taa": "taa", "cascades": "ray-shadows",
    "no-reflection-history": "reflection-history", "no-gi-history": "gi-history",
    "no-local-probes": "local-probes",
    "no-blending": "blending", "raster-ibl": "gi,reflections,ao",
}
VIEWS = {"albedo":1,"normals":2,"orm":3,"direct-diffuse":4,"direct-specular":5,
         "shadow-visibility":6,"ray-diffuse-gi":7,"diffuse-environment":8,"ambient-occlusion":9,
         "specular-lighting":10,"depth":11,"indirect-diffuse":12,"reflection-buffer":13}


def picture(path):
    with Image.open(path) as img:
        return np.array(img,dtype=np.float32)


def linear(path):
    with path.open("rb") as stream:
        w,h,_ = map(int,stream.readline().split())
        return np.frombuffer(stream.read(), dtype="<f2").reshape(h,w,4).astype(np.float32)


def capture(binary, build, output, name, mode="", view=0, frames=12, warm=48, step="0"):
    with tempfile.TemporaryDirectory(prefix="isolation-",dir=output) as raw:
        folder = pathlib.Path(raw)
        environment = dict(os.environ,VICE_REFERENCE_DISABLE=mode)
        cmd = [binary,build["runtime_manifest"],build["runtime_content_root"],folder,1280,720,
               warm,frames,step,1,view]
        subprocess.run(list(map(str,cmd)),env=environment,check=True)
        if view:
            data = linear(folder/"0-raw.rgba16f")[:,:,:3]
            if view==2:
                data = .5 + .5 * data
            elif view==11:
                near,far=.07,230
                distance=near*far/np.maximum(far-np.clip(data,0,1)*(far-near),near)
                data = np.log2(1+distance)/np.log2(1+far)
            elif view in (4,5,7,8,10,12,13):
                data = (np.maximum(data,0)/(1+np.maximum(data,0)))**(1/2.2)
            color=np.rint(np.clip(data,0,1)*255).astype("uint8")
            Image.fromarray(color).save(output/f"{name}.png")
            return
        frames_rgb = np.stack([picture(folder/f"{i}-display.ppm") for i in range(frames)])
        Image.fromarray(frames_rgb[-1].astype("uint8")).save(output/f"{name}.png")
        stats={}
        t = frames_rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
        for region,(x0,y0,x1,y1) in REGIONS.items():
            crop=t[:,y0:y1,x0:x1]
            stats[region]={"temporal_std_levels": float(crop.std(0).mean()),
                           "gradient_4px_rms_levels": float(np.sqrt(np.mean(np.diff(crop[:,::4,::4],axis=2)**2))),
                           "mean_levels":float(crop.mean())}
        with (folder/"frames.csv").open() as csvfile:
            rows=list(csv.DictReader(csvfile))
        stats["render_ms"] = statistics.median(float(row["render_ms"]) for row in rows)
        if step!="0":
            for i in (0, len(frames_rgb)//2):
                Image.fromarray(frames_rgb[i].astype("uint8")).save(output/f"{name}-{i}.png")
            stats["frame_count"] = frames
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build",type=pathlib.Path,required=True)
    parser.add_argument("--capture",type=pathlib.Path,required=True)
    parser.add_argument("--output",type=pathlib.Path,required=True)
    parser.add_argument("passes",nargs="*",choices=(*SETS,*VIEWS,"motion"))
    args=parser.parse_args()
    build = json.loads(args.build.read_text())
    if not build.get("ok") or build["data"]["game_target"] != "hialeah-brickell":
        parser.error("Use the successful native build manifest for Brickell Arcade.")
    args.output.mkdir()
    report = {}
    for name in args.passes or (*SETS,*VIEWS,"motion"):
        print(name,flush=True)
        if name in VIEWS:
            capture(args.capture,build["data"],args.output,name,view=VIEWS[name],frames=1)
        elif name == "motion":
            report[name] = capture(args.capture,build["data"],args.output,name,frames=24,step=".035")
        else:
            report[name] = capture(args.capture,build["data"],args.output,name,SETS[name])
        (args.output/"metrics.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
