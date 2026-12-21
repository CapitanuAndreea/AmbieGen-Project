import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--experiment", required=True, help="folder created by run_experiment.py")
    parser.add_argument("--run", default="run0")
    parser.add_argument("--scenario", type=int, default=0)
    parser.add_argument("--save", help="save a .gif animation or a .png image instead of opening a window")
    args = parser.parse_args()
    if args.save:
        os.environ["MPLBACKEND"] = "Agg"

    sys.path.insert(0, str(ROOT))
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter
    from shapely.geometry import LineString, Point
    import config as cf
    from ambiegen.utils.car_road import Map
    from ambiegen.utils.vehicle_evaluate import evaluate_scenario, interpolate_road

    exp_dir = Path(args.experiment)
    if not exp_dir.is_absolute():
        exp_dir = ROOT / exp_dir
    meta = json.loads((exp_dir / "experiment.json").read_text(encoding="utf-8"))
    tcs = json.loads(next(exp_dir.glob("*_tcs_*/*-tcs.json")).read_text(encoding="utf-8"))
    states = tcs[args.run][str(args.scenario)]
    cf.vehicle_env.update(meta["vehicle_env"])
    threshold = meta["critical_deviation"]

    # Same steps as VehicleSolution.eval_fitness()
    road_points, _ = Map(cf.vehicle_env["map_size"]).get_points_from_states(states)
    lane_center = interpolate_road(road_points)
    fitness, (car_x, car_y) = evaluate_scenario(lane_center)
    deviation = -fitness
    verdict = "PASS" if deviation < threshold else "FAIL"

    print(f"{meta['profile']} / {meta['algorithm']} / seed {meta['seed']} / {args.run} / scenario {args.scenario}")
    print(f"Road: {len(states)} segments {states}")
    print(f"Max deviation from lane center: {deviation:.2f} (limit {threshold:g}) -> {verdict}")

    center = LineString(lane_center)
    worst = max(range(len(car_x)), key=lambda i: center.distance(Point(car_x[i], car_y[i])))

    fig, ax = plt.subplots(figsize=(7, 7))
    road = center.buffer(8.0, cap_style=2, join_style=2)
    ax.fill(*road.exterior.xy, color="lightgray", ec="dimgray", label="Road")
    ax.plot(*zip(*lane_center), "y--", lw=2, label="Lane center")
    trail, = ax.plot([], [], "b-", lw=2, label="Car path")
    car, = ax.plot([], [], "bo", ms=10)
    ax.plot(car_x[worst], car_y[worst], "rx", ms=14, mew=3, label="Max deviation")
    minx, miny, maxx, maxy = road.bounds
    ax.set_xlim(minx - 10, maxx + 10)
    ax.set_ylim(miny - 10, maxy + 10)
    ax.set_aspect("equal")
    ax.legend(loc="best")
    ax.set_title(f"{meta['profile']} / {meta['algorithm']}: deviation {deviation:.2f} -> {verdict}",
                 color="green" if verdict == "PASS" else "red", fontsize=14)

    def draw(i):
        trail.set_data(car_x[:i + 1], car_y[:i + 1])
        car.set_data([car_x[i]], [car_y[i]])
        return trail, car

    anim = FuncAnimation(fig, draw, frames=len(car_x), interval=120, blit=True, repeat=False)
    if args.save and args.save.endswith(".png"):  # static image of the whole path
        draw(len(car_x) - 1)
        fig.savefig(args.save, dpi=150, bbox_inches="tight")
        print(f"Saved {args.save}")
    elif args.save:
        anim.save(args.save, writer=PillowWriter(fps=8))
        print(f"Saved {args.save}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
