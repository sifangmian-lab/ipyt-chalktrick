import com.comsol.model.*;
import com.comsol.model.util.*;
import java.io.*;
import java.util.*;

public class CheckV4R4Springs {
  static String root = "D:/vibelab/iypt/";
  static String bladeDir = root + "assets/实验装置/chalk-apparatus-v4r4/04_etch_edm_sus301_blades/";
  static String out = root + "simulations/FEA_v4r4_springs_2026-12-28/";

  public static void main(String[] args) throws Exception {
    String[] paths = new String[]{
        bladeDir + "S01_blade_X_routeA_SUS301EH_0p15mm_qty4.step",
        bladeDir + "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4.step",
        bladeDir + "S03_blade_theta_routeA_SUS301EH_0p20mm_qty6.step",
        bladeDir + "S04_blade_X_routeB_SUS301EH_0p15mm_qty6.step",
        bladeDir + "S05_blade_Y_routeB_SUS301EH_0p30mm_qty4.step",
        bladeDir + "S06_blade_theta_routeB_SUS301EH_0p15mm_qty8.step"
    };

    Map<String, Double> targets = new LinkedHashMap<>();
    targets.put("S01", 150.9);
    targets.put("S02", 6185.8);
    targets.put("S03", 0.1839);
    targets.put("S04", 220.0);
    targets.put("S05", 1200.0);
    targets.put("S06", 0.0554);

    List<String> csvLines = new ArrayList<>();
    csvLines.add("id,file,unit,target,K_coarse,K_fine,error_pct,mesh_delta_pct,U_fine_J,peak_MPa,min_quality");

    for (String path : paths) {
      String fname = new File(path).getName();
      String id = fname.split("_")[0];
      boolean rot = id.matches("S0[36]");
      boolean horizontal = id.matches("S0[14]");
      double L = rot ? 15.0 : (horizontal ? 48.0 : 50.0);
      int nBlades = rot ? 4 : 2;
      double q = rot ? (Math.PI / 30.0) : (horizontal ? 0.003 : 0.002);
      double target = targets.get(id);
      String unit = rot ? "Nm/rad" : "N/m";

      double kCoarse = 0.0, kFine = 0.0, uFine = 0.0, vmFine = 0.0, qFine = 0.0;

      for (int level = 0; level < 2; level++) {
        Model m = ModelUtil.create("Model");
        try {
          var c = m.component().create("comp1", true);
          var g = c.geom().create("geom1", 3);
          g.lengthUnit("mm");
          g.create("imp", "Import").set("filename", path);
          var block = g.create("cutbox", "Block");
          block.set("base", "center");
          block.set("size", new double[]{L, 30.0, 2.0});
          g.create("span", "Intersection").selection("input").set("imp", "cutbox");
          g.run();
          double[] bb = g.getBoundingBox();
          double h = bb[5] - 0.0025;

          var mat = c.material().create("mat1", "Common");
          mat.label("SUS301-EH");
          var p = mat.propertyGroup("def");
          p.set("youngsmodulus", "197[GPa]");
          p.set("poissonsratio", "0.29");
          p.set("density", "7900[kg/m^3]");

          var sol = c.physics().create("solid", "SolidMechanics", "geom1");
          for (int i = 0; i < 2; i++) {
            String tag = "end" + i;
            var sel = c.selection().create(tag, "Box");
            sel.set("entitydim", 2);
            sel.set("condition", "inside");
            double pos = (i - 0.5) * L;
            sel.set("xmin", pos - 0.01);
            sel.set("xmax", pos + 0.01);
            int[] ents = sel.entities(2);
            System.out.println(id + " L" + level + " " + tag + " " + Arrays.toString(ents));
            if (ents.length == 0) {
              throw new Exception("Empty boundary selection for " + id + " " + tag);
            }
            var f = sol.create(tag, i == 0 ? "Fixed" : "Displacement2", 2);
            f.selection().named(tag);
            if (i == 1) {
              f.set("Direction", new int[]{1, 1, 1});
              f.set("U0", new String[]{
                  rot ? "(z-(" + h + "[mm]/2))*pi/30" : "0",
                  "0",
                  rot ? "-x*pi/30" : (horizontal ? "3[mm]" : "2[mm]")
              });
            }
          }

          var mesh = c.mesh().create("mesh1");
          mesh.autoMeshSize(level == 0 ? 5 : 3);
          var size = mesh.feature("size");
          size.set("custom", "on");
          size.set("hmax", level == 0 ? "1.2" : "0.65");
          size.set("hmin", "0.08");
          var sw = mesh.create("sw", "Sweep");
          sw.create("dis", "Distribution").set("numelem", level + 2);
          mesh.run();
          double minQ = mesh.getMinQuality();

          m.study().create("std1").create("stat", "Stationary");
          m.study("std1").run();

          var en = m.result().numerical().create("energy", "IntVolume");
          en.selection().all();
          en.set("expr", "solid.Ws");
          double uJ = en.getReal()[0][0];

          var vm = m.result().numerical().create("peak", "MaxVolume");
          vm.selection().all();
          vm.set("expr", "solid.mises");
          double vmPa = vm.getReal()[0][0];

          double kVal = 2.0 * nBlades * uJ / (q * q);
          System.out.println("DATA " + id + " L" + level + " U=" + uJ + " K=" + kVal + " VM_MPa=" + (vmPa / 1e6) + " minQ=" + minQ);
          if (level == 0) {
            kCoarse = kVal;
          } else {
            kFine = kVal;
            uFine = uJ;
            vmFine = vmPa / 1e6;
            qFine = minQ;
            m.save(out + "check_v4r4_" + id + ".mph");
          }
        } finally {
          ModelUtil.remove("Model");
        }
      }

      double errPct = (kFine - target) / target * 100.0;
      double meshDeltaPct = (kFine - kCoarse) / kCoarse * 100.0;
      csvLines.add(String.format(Locale.US, "%s,%s,%s,%.6f,%.6f,%.6f,%.4f,%.4f,%.8e,%.3f,%.6f",
          id, fname, unit, target, kCoarse, kFine, errPct, meshDeltaPct, uFine, vmFine, qFine));
    }

    System.out.println("=== V4R4 SPRINGS CSV BEGIN ===");
    for (String ln : csvLines) {
      System.out.println(ln);
    }
    System.out.println("=== V4R4 SPRINGS CSV END ===");
  }
}
