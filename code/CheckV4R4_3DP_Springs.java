import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.*;

/**
 * COMSOL 6.4 3D打印版 S02 / S04 聚合物片簧刚度、应力、模态与横向刚度验证脚本
 * -------------------------------------------------------------------------
 * 对比 2 组原金属尺寸直打失效对照 + 5 组重新设计的聚合物片簧（PETG / SLA Taurus）。
 * 输出至 simulations/FEA_v4r4_3dp_S02_S04_2026-12-29/。
 */
public class CheckV4R4_3DP_Springs {
  static String root = "D:/vibelab/iypt/";
  static String steelDir = root + "assets/实验装置/chalk-apparatus-v4r4/04_etch_edm_sus301_blades/";
  static String p3dDir = root + "assets/实验装置/chalk-apparatus-v4r4/plan_b_3dp_xy/";
  static String out = root + "simulations/FEA_v4r4_3dp_S02_S04_2026-12-29/";

  static class CaseSpec {
    String id;
    String path;
    String matName;
    double eGPa;
    double nu;
    double rho;
    double yieldMPa;
    double L;
    double q;
    double target;
    boolean isX;
    boolean isRedesigned;
    boolean checkLateral;

    CaseSpec(String id, String path, String matName, double eGPa, double nu, double rho, double yieldMPa,
             double L, double q, double target, boolean isX, boolean isRedesigned, boolean checkLateral) {
      this.id = id;
      this.path = path;
      this.matName = matName;
      this.eGPa = eGPa;
      this.nu = nu;
      this.rho = rho;
      this.yieldMPa = yieldMPa;
      this.L = L;
      this.q = q;
      this.target = target;
      this.isX = isX;
      this.isRedesigned = isRedesigned;
      this.checkLateral = checkLateral;
    }
  }

  static void setupGeometryAndMaterial(Model m, CaseSpec cs) throws Exception {
    var c = m.component().create("comp1", true);
    var g = c.geom().create("geom1", 3);
    g.lengthUnit("mm");
    g.create("imp", "Import").set("filename", cs.path);
    var block = g.create("cutbox", "Block");
    block.set("base", "center");
    // 注意：必须大于最大板厚 2.40 mm（CheckV4R4Springs 中为 2.0 会截断厚片）
    block.set("size", new double[]{cs.L, 30.0, 10.0});
    g.create("span", "Intersection").selection("input").set("imp", "cutbox");
    g.run();

    var mat = c.material().create("mat1", "Common");
    mat.label(cs.matName);
    var p = mat.propertyGroup("def");
    p.set("youngsmodulus", cs.eGPa + "[GPa]");
    p.set("poissonsratio", Double.toString(cs.nu));
    p.set("density", cs.rho + "[kg/m^3]");
  }

  static void addEndBoxSelections(Model m, double L) throws Exception {
    var c = m.component("comp1");
    for (int i = 0; i < 2; i++) {
      String tag = "end" + i;
      var sel = c.selection().create(tag, "Box");
      sel.set("entitydim", 2);
      sel.set("condition", "inside");
      double pos = (i - 0.5) * L;
      sel.set("xmin", pos - 0.01);
      sel.set("xmax", pos + 0.01);
      int[] ents = sel.entities(2);
      if (ents.length == 0) {
        throw new Exception("Empty boundary selection for " + tag + " at x=" + pos);
      }
    }
  }

  static double buildSweptMesh(Model m, int level) {
    var c = m.component("comp1");
    var mesh = c.mesh().create("mesh1");
    mesh.autoMeshSize(level == 0 ? 5 : 3);
    var size = mesh.feature("size");
    size.set("custom", "on");
    size.set("hmax", level == 0 ? "1.2" : "0.65");
    size.set("hmin", "0.08");
    var sw = mesh.create("sw", "Sweep");
    sw.create("dis", "Distribution").set("numelem", level + 2);
    mesh.run();
    return mesh.getMinQuality();
  }

  static double solveEigenFreqHz(CaseSpec cs) throws Exception {
    Model m = ModelUtil.create("EigModel");
    try {
      setupGeometryAndMaterial(m, cs);
      var c = m.component("comp1");
      addEndBoxSelections(m, cs.L);
      var sol = c.physics().create("solid", "SolidMechanics", "geom1");
      var f0 = sol.create("fix0", "Fixed", 2);
      f0.selection().named("end0");
      var f1 = sol.create("fix1", "Fixed", 2);
      f1.selection().named("end1");

      buildSweptMesh(m, 1);

      var st = m.study().create("std1");
      var eig = st.create("eig", "Eigenfrequency");
      eig.set("neigsactive", true);
      eig.set("neigs", 3);
      eig.set("shiftactive", true);
      eig.set("shift", "0[Hz]");
      st.run();

      var ev = m.result().numerical().create("evf", "EvalGlobal");
      ev.set("expr", new String[]{"freq"});
      ev.set("unit", new String[]{"Hz"});
      double[][] vals = ev.getReal(true);
      double fmin = Double.POSITIVE_INFINITY;
      StringBuilder sb = new StringBuilder();
      for (int i = 0; i < vals.length; i++) {
        double fv = vals[i][0];
        if (i > 0) sb.append(", ");
        sb.append(String.format(Locale.US, "%.2f", fv));
        if (fv > 1.0 && fv < fmin) fmin = fv;
      }
      System.out.println("EIG " + cs.id + " modes_Hz=[" + sb + "] f1=" + String.format(Locale.US, "%.2f", fmin));
      return fmin;
    } finally {
      ModelUtil.remove("EigModel");
    }
  }

  static double solveLateralStiffnessNm(CaseSpec cs) throws Exception {
    Model m = ModelUtil.create("LatModel");
    try {
      setupGeometryAndMaterial(m, cs);
      var c = m.component("comp1");
      addEndBoxSelections(m, cs.L);
      var sol = c.physics().create("solid", "SolidMechanics", "geom1");
      var f0 = sol.create("fix0", "Fixed", 2);
      f0.selection().named("end0");
      var d1 = sol.create("disp1", "Displacement2", 2);
      d1.selection().named("end1");
      d1.set("Direction", new int[]{1, 1, 1});
      d1.set("U0", new String[]{"0", "0.5[mm]", "0"});

      buildSweptMesh(m, 1);

      m.study().create("std1").create("stat", "Stationary");
      m.study("std1").run();

      var en = m.result().numerical().create("energy", "IntVolume");
      en.selection().all();
      en.set("expr", "solid.Ws");
      double uJ = en.getReal()[0][0];
      double qLat = 0.0005;
      double kLat = 4.0 * uJ / (qLat * qLat);
      System.out.println("LAT " + cs.id + " U_lat=" + uJ + " K_lat=" + String.format(Locale.US, "%.2f", kLat) + " N/m");
      return kLat;
    } finally {
      ModelUtil.remove("LatModel");
    }
  }

  static String baseName(String p) {
    int idx = p.lastIndexOf('/');
    return idx >= 0 ? p.substring(idx + 1) : p;
  }

  public static void main(String[] args) throws Exception {
    List<CaseSpec> cases = List.of(
        new CaseSpec("S02_direct_PETG",
            steelDir + "S02_blade_Y_routeA_SUS301EH_0p50mm_qty4.step",
            "PETG", 2.0, 0.38, 1270.0, 48.0, 50.0, 0.002, 6185.8, false, false, false),
        new CaseSpec("S04_direct_PETG",
            steelDir + "S04_blade_X_routeB_SUS301EH_0p15mm_qty6.step",
            "PETG", 2.0, 0.38, 1270.0, 48.0, 48.0, 0.003, 220.0, true, false, false),
        new CaseSpec("S02_3DP_PETG_HighY",
            p3dDir + "S02_3DP_PETG_HighY_6186Nm_t2p40mm.step",
            "PETG", 2.0, 0.38, 1270.0, 48.0, 50.0, 0.002, 6185.8, false, true, false),
        new CaseSpec("S02_3DP_PETG_SoftY",
            p3dDir + "S02_3DP_PETG_SoftY_1800Nm_t1p60mm.step",
            "PETG", 2.0, 0.38, 1270.0, 48.0, 50.0, 0.002, 1800.0, false, true, false),
        new CaseSpec("S04_3DP_PETG_Solid",
            p3dDir + "S04_3DP_PETG_Solid_220Nm_t0p72mm.step",
            "PETG", 2.0, 0.38, 1270.0, 48.0, 48.0, 0.003, 220.0, true, true, true),
        new CaseSpec("S02_3DP_SLA_SoftY",
            p3dDir + "S02_3DP_SLA_SoftY_1800Nm_t1p50mm.step",
            "SLA_Taurus", 2.31, 0.38, 1130.0, 45.0, 50.0, 0.002, 1800.0, false, true, false),
        new CaseSpec("S04_3DP_SLA_Solid",
            p3dDir + "S04_3DP_SLA_Solid_220Nm_t0p70mm.step",
            "SLA_Taurus", 2.31, 0.38, 1130.0, 45.0, 48.0, 0.003, 220.0, true, true, true)
    );

    List<String> csvLines = new ArrayList<>();
    csvLines.add("id,material,E_GPa,yield_MPa,file,target_N_m,stroke_mm,K_coarse_N_m,K_fine_N_m,error_pct,mesh_delta_pct,U_fine_J,peak_MPa,safety_factor,f1_blade_Hz,K_lat_N_m,lat_ratio,min_quality");

    for (CaseSpec cs : cases) {
      double kCoarse = 0.0, kFine = 0.0, uFine = 0.0, vmFine = 0.0, qFine = 0.0;
      for (int level = 0; level < 2; level++) {
        Model m = ModelUtil.create("Model");
        try {
          setupGeometryAndMaterial(m, cs);
          var c = m.component("comp1");
          addEndBoxSelections(m, cs.L);
          var sol = c.physics().create("solid", "SolidMechanics", "geom1");
          for (int i = 0; i < 2; i++) {
            String tag = "end" + i;
            var f = sol.create(tag, i == 0 ? "Fixed" : "Displacement2", 2);
            f.selection().named(tag);
            if (i == 1) {
              f.set("Direction", new int[]{1, 1, 1});
              f.set("U0", new String[]{"0", "0", cs.isX ? "3[mm]" : "2[mm]"});
            }
          }
          double minQ = buildSweptMesh(m, level);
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

          double kVal = 4.0 * uJ / (cs.q * cs.q);
          System.out.println("DATA " + cs.id + " L" + level + " U=" + uJ + " K=" + kVal
              + " VM_MPa=" + (vmPa / 1e6) + " minQ=" + minQ);
          if (level == 0) {
            kCoarse = kVal;
          } else {
            kFine = kVal;
            uFine = uJ;
            vmFine = vmPa / 1e6;
            qFine = minQ;
            m.save(out + "check_3dp_" + cs.id + ".mph");
          }
        } finally {
          ModelUtil.remove("Model");
        }
      }

      double f1Hz = Double.NaN;
      double kLat = Double.NaN;
      double latRatio = Double.NaN;
      if (cs.isRedesigned) {
        f1Hz = solveEigenFreqHz(cs);
      }
      if (cs.checkLateral) {
        kLat = solveLateralStiffnessNm(cs);
        latRatio = kLat / kFine;
      }

      double errPct = (kFine - cs.target) / cs.target * 100.0;
      double meshDeltaPct = (kFine - kCoarse) / kCoarse * 100.0;
      double sf = cs.yieldMPa / vmFine;
      String f1Str = Double.isNaN(f1Hz) ? "" : String.format(Locale.US, "%.2f", f1Hz);
      String kLatStr = Double.isNaN(kLat) ? "" : String.format(Locale.US, "%.2f", kLat);
      String ratStr = Double.isNaN(latRatio) ? "" : String.format(Locale.US, "%.2f", latRatio);
      csvLines.add(String.format(Locale.US,
          "%s,%s,%.2f,%.1f,%s,%.2f,%.1f,%.4f,%.4f,%.4f,%.4f,%.8e,%.3f,%.2f,%s,%s,%s,%.6f",
          cs.id, cs.matName, cs.eGPa, cs.yieldMPa, baseName(cs.path),
          cs.target, cs.q * 1e3, kCoarse, kFine, errPct, meshDeltaPct,
          uFine, vmFine, sf, f1Str, kLatStr, ratStr, qFine));
    }

    System.out.println("=== 3DP SPRINGS CSV BEGIN ===");
    for (String ln : csvLines) {
      System.out.println(ln);
    }
    System.out.println("=== 3DP SPRINGS CSV END ===");
  }
}
