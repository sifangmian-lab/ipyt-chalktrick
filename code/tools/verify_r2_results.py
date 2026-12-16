"""Postprocess COMSOL batch stdout. Run from repository root."""
from pathlib import Path
import csv
import math
from zipfile import is_zipfile

base = Path("simulations/FEA_v4r2_2026-12-16")
data = {}
for run in ("results", "check", "test"):
    for line in (base / (run + ".txt")).read_text(encoding="utf-8-sig").splitlines():
        fields = line.split()
        if line.startswith("MESH "):
            quality = float(fields[2])
        if line.startswith("DATA "):
            _, part, level, energy, peak = fields
            data[run, part, int(level)] = float(energy), float(peak)/1e6, quality

with (base/"springs.csv").open("w", newline="") as out:
    w = csv.writer(out)
    w.writerow("id,unit,target,K,error_pct,t_min_K,t_max_K,nominal_t_for_target_mm,peak_MPa,mesh_delta_pct,tet_delta_pct,min_quality".split(","))
    for i, (target, t, q, count) in enumerate(zip(
        [150.9,6185.8,.1839,220,1200,.0554], [.15,.5,.2,.15,.3,.15],
        [.003,.002,math.pi/30]*2, [2,2,4]*2), 1):
        part = f"S{i:02}"
        U, peak, quality = data["check",part,1]
        k = 2*count*U/q**2
        delta = [100*(data[r,part,l][0]/U-1) for r,l in [("check",0),("results",1)]]
        assert max(map(abs, delta)) < 1
        w.writerow([part,"Nm/rad" if count==4 else "N/m"] + [f"{v:.7g}" for v in (
            target,k,100*(k/target-1),k*(1-.005/t)**3,k*(1+.005/t)**3,
            t*(target/k)**(1/3),peak,*delta,quality)])

models = {}
for (run, part, level), values in sorted(data.items(), key=lambda item: (["results","check","test"].index(item[0][0]),item[0][2])):
    if run=="check" and part in ("P04A","P04B"):
        continue
    name = ("" if run=="results" else run+"_")+part+".mph"
    models[part] = (name,*values)
assert len(models)==22
with (base/"models.csv").open("w", newline="") as out:
    w = csv.writer(out)
    w.writerow(["id","model","energy_J","peak_MPa","min_quality"])
    for part, row in sorted(models.items()):
        assert is_zipfile(base/row[0]), row[0]
        w.writerow([part,*row])
