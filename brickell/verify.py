"""Run native first-person traversal and collect warmed frame telemetry for Brickell."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import shutil
import subprocess
import tempfile

from PIL import Image, ImageStat

from .looks import LOOKS
from .package import hialeah_world, read


SIZE = (1280,720)
WARMUP = 24
A, D, S, W = 16, 19, 34, 38
CLEAR, RAIN = 43, 48
MEASUREMENTS = (
    "render_ms","gpu_ms","process_peak_rss_bytes","metal_allocated_bytes","geometry_bytes",
    "texture_bytes","ray_scene_bytes","geometry_resources","texture_resources",
    "resident_instances","legacy_color_draws","hiz_objects","frustum_objects","cluster_candidates",
)


def controls(segments, camera=None):
    events = []
    for start, stop, key in segments:
        events.extend([(start,f"key {key} 1"),(stop,f"key {key} 0")])
    if camera:
        tick, dx,dy = camera
        events.append((tick,f"mouse {dx} {dy}"))
    return "".join(f"{tick} {text}\n" for tick,text in sorted(events))


ROUTES = {
    "cafe": {"tape": controls([(0,436,W),(455,798,D)],(819,570,54)),
             "frames": 8, "destination": ((7.5,9.5),(1.39,1.75),(-1.1,1.0))},
    "bridge": {"tape": controls([(0,640,W),(649,810,A),(819,1490,W),(1500,1651,D)],
                                 (1662,1535,-24)),
               "frames": 15, "destination": ((-.8,1.1),(5.70,6.05),(-20.7,-18.9))},
}


def capture(binary, build, folder, frames, *, tape=None, ticks_per_frame=120, timing=False):
    folder.mkdir()
    command = [binary,build["runtime_manifest"],build["runtime_content_root"],folder,
               *map(str,SIZE),str(WARMUP),str(frames),"0","1","0"]
    if tape:
        command.extend(["--gameplay",tape,str(ticks_per_frame)])
    if timing:
        command.append("--timing-only")
    subprocess.run(command,check=True)
    with (folder/"frames.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != frames:
        raise ValueError(f"Expected {frames} frames at {folder}, got {len(rows)}")
    return rows


def view(folder, frame, output):
    with Image.open(folder/f"{frame}-display.ppm") as picture:
        picture.save(output,quality=92,optimize=True)


def metrics(rows):
    output = {}
    for name in MEASUREMENTS:
        series = sorted(float(row[name]) for row in rows if row.get(name))
        if series:
            output[name] = {"median": statistics.median(series),
                            "p95": series[(95*len(series)+99)//100-1],
                            "range": [series[0],series[-1]]}
    return output


def captures_under_other_skies(binary, cooker, build, bundle, scratch, output):
    data = read(bundle/"district.json")
    original_content = Path(build["runtime_content_root"])
    relative_world = Path(build["project_id"])/"worlds"/"brickell.vworldc"
    content = scratch/"content"
    variant = {**build,"runtime_content_root":content}
    for path in original_content.rglob("*"):
        target = content/path.relative_to(original_content)
        if path.is_dir():
            target.mkdir(parents=True,exist_ok=True)
        elif path.relative_to(original_content) != relative_world:
            target.parent.mkdir(parents=True,exist_ok=True)
            try:
                os.link(path,target)
            except OSError:
                shutil.copy2(path,target)
    named = {}
    for look in LOOKS:
        if look in ("clear","rain"):
            continue
        hialeah_world(data,scratch,"Arrival",look)
        cooked = content/relative_world
        cooked.unlink(missing_ok=True)
        subprocess.run([cooker,"--input",scratch/"worlds"/"brickell.vworld",
                        "--output",cooked],check=True,stdout=subprocess.DEVNULL)
        folder = scratch/look
        capture(binary,variant,folder,1)
        file = "native-"+look+".jpg"
        view(folder,0,output/file)
        named[look] = file
    return named


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build",type=Path,required=True)
    parser.add_argument("--capture",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--world-cooker",type=Path)
    parser.add_argument("--bundle",type=Path)
    args = parser.parse_args()
    if bool(args.world_cooker) != bool(args.bundle):
        parser.error("Use --world-cooker and --bundle together for additional lighting captures.")
    package = json.loads(args.build.read_text())
    if not package.get("ok") or package["data"]["game_target"] != "hialeah-brickell":
        raise ValueError("Expected a successful project build for Brickell")
    build = package["data"]
    args.output.mkdir(parents=True)
    report = {"resolution": list(SIZE),"warmup_frames_per_capture": WARMUP,
              "hardware": platform.machine(),"os": platform.platform(),
              "capture_sha256": hashlib.sha256(args.capture.read_bytes()).hexdigest(),
              "build_counts": build["counts"],"views": {}}
    failures = []
    # Preserve only useful still frames and CSV data. Raw HDR streams are temporary.
    with tempfile.TemporaryDirectory(prefix=".captures-",dir=args.output) as name:
        scratch = Path(name)
        arrival = scratch/"arrival"
        capture(args.capture,build,arrival,1)
        view(arrival,0,args.output/"native-arrival.jpg")
        timing_folder = scratch/"steady"
        timing = capture(args.capture,build,timing_folder,90,timing=True)
        shutil.copyfile(timing_folder/"frames.csv",args.output/"arrival-frames.csv")
        report["views"]["arrival"] = {"samples": len(timing),"metrics": metrics(timing)}
        for name, route in ROUTES.items():
            tape = args.output/f"{name}.input"
            tape.write_text(route["tape"],encoding="utf-8")
            folder = scratch/name
            rows = capture(args.capture,build,folder,route["frames"],tape=tape)
            position = [float(rows[-1][f"camera_{axis}"]) for axis in "xyz"]
            shutil.copyfile(folder/"frames.csv",args.output/f"{name}-frames.csv")
            view(folder,len(rows)-1,args.output/f"native-{name}.jpg")
            report["views"][name] = {"camera_end": position,"camera_destination": route["destination"],
                                      "world_ticks": int(rows[-1]["world_ticks"]),
                                      "samples": len(rows),"metrics": metrics(rows)}
            if any(not start <= value <= stop for value,(start,stop) in zip(position,route["destination"])):
                failures.append(f"{name} stopped at {position}, expected {route['destination']}")
        weather_tape = args.output/"weather.input"
        weather_tape.write_text(controls([(0,205,S),(240,241,RAIN),(765,766,CLEAR)]),encoding="utf-8")
        weather_folder = scratch/"weather"
        weather_rows = capture(args.capture,build,weather_folder,10,tape=weather_tape)
        weather_frames = {"rain": 5,"restored": 9}
        sky_values = {}
        for name,index in weather_frames.items():
            view(weather_folder,index,args.output/f"native-{name}.jpg")
            with Image.open(weather_folder/f"{index}-display.ppm") as image:
                sky_values[name] = ImageStat.Stat(image.crop((581,280,613,303)).convert("L")).mean[0]
        if sky_values["restored"] < sky_values["rain"]+8:
            failures.append(f"Rain-to-clear replay did not restore a brighter sky region: {sky_values}")
        report["weather"] = {"frame_index": weather_frames,"sky_sample_luminance": sky_values,
                             "sky_sample_box": [581,280,613,303]}
        shutil.copyfile(weather_folder/"frames.csv",args.output/"weather-frames.csv")
        if args.bundle:
            report["fixed_lighting_views"] = captures_under_other_skies(
                args.capture,args.world_cooker,build,args.bundle,scratch,args.output)
    report["traversal_failures"] = failures
    (args.output/"native-report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",
                                               encoding="utf-8")
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
