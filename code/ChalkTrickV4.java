import com.comsol.model.Model;
import com.comsol.model.ModelNode;
import com.comsol.model.SolverFeature;
import com.comsol.model.util.ModelUtil;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Flexible chalk, moving board, unilateral surface contact and compliant grip. */
public class ChalkTrickV4 {
    private static final double LENGTH = 0.08;
    private static final double RADIUS = 0.0035;
    private static final double DENSITY = 2300;
    private static final double GRAVITY = 9.8;
    private static final double[] ZETA = {1, 1, .97, .97, 2.0/3, 2.0/3, 1.0/3, 1.0/3};
    private static final String[] DYNAMIC_STATES = {"qcx", "qcy", "qtheta", "qbend", "qux", "quy", "qomega", "qubend"};

    private static final int ANGLE = 0;
    private static final int SPEED = 1;
    private static final int PRELOAD = 2;
    private static final int KX = 3;
    private static final int KY = 4;
    private static final int KT = 5;
    private static final int YOUNG = 6;
    private static final int KN = 7;
    private static final int CX = 8;
    private static final int CY = 9;
    private static final int CT = 10;
    private static final int FLEX_DAMPING = 11;
    private static final int CN = 12;
    private static final int MUS = 13;
    private static final int MUK = 14;
    private static final int VS = 15;
    private static final int SLIP_LENGTH = 16;

    private static final int REF_BEND = 0;
    private static final int REF_YC = 1;
    private static final int REF_GRIP_X = 2;
    private static final int REF_GRIP_Y = 3;
    private static final int REF_GRIP_THETA = 4;
    private static final int REF_FORCE_X = 5;
    private static final int REF_FORCE_Y = 6;
    private static final int REF_TORQUE = 7;
    private static final int REF_BRISTLE = 8;
    private static final int REF_RIM = 9;

    // Cases 695 and 1386 were shortlisted by the contact-cycle screening criteria.
    private static final double[] MAIN = {.842625741616, .489486287753, .462917782107,
        124.35074145, 7719.53103034, .183384968868, 3384862085.21, 131141.623264, .02710375116,
        .171716208989, 2.33450721544e-5, .0429705658451, 1.47366158878, .730022676154,
        .528074930496, .011534942815, 9.24965351793e-5};
    private static final double[] LOW = {-.167396370541, .137911205451, .331690098029,
        245.584059137, 1226.6567519, .0537356505493, 1376584989.31, 222119.800672, .0863001342649,
        .0564100225618, 1.01546764263e-5, .0203307232443, .144803450099, .659763580575,
        .542819722259, .0457371767294, 7.63429833489e-5};

    public static void main(String[] args) throws IOException {
        solve("stable", MAIN, .005, .48, 2.4e-5, 8e-6, 1e-7, true, true, 0);
        solve("refined", MAIN, .005, .48, 1.2e-5, 3e-6, 1e-9, false, true, 0);
        solve("perturbed", MAIN, -.015, .48, 2.4e-5, 8e-6, 1e-7, false, true, 0);
        solve("lower_speed", LOW, .005, .48, 2.4e-5, 8e-6, 1e-7, true, true, 0);
        solve("rigid_control", MAIN, .005, .48, 2.4e-5, 8e-6, 1e-7, false, false, 0);
        solve("beveled_sidewall", MAIN, .005, .48, 2.4e-5, 8e-6, 1e-7, true, true, .0022);
    }

    private static double shape(double s) { return .5 * s * s * (3 - s) + .15 - 1.05 * s; }
    private static double slope(double s) { return (3 * s - 1.5 * s * s - 1.05) / LENGTH; }

    private static double offset(double inset, int i) {
        double radius = RADIUS - (i < 2 ? inset : 0);
        return i % 2 == 0 ? -radius : radius;
    }

    private static double[] point(double s, double offset, double angle, double q) {
        double b = slope(s), sine = Math.sin(angle), cosine = Math.cos(angle);
        double sa = Math.sin(q * b), ca = Math.cos(q * b);
        double along = (s - .5) * LENGTH - offset * sa, across = q * shape(s) + offset * ca;
        double aq = -offset * ca * b, bq = shape(s) - offset * sa * b;
        return new double[]{along * sine + across * cosine, -along * cosine + across * sine,
                         aq * sine + bq * cosine, -aq * cosine + bq * sine};
    }

    private static double[] equilibrium(double[] p, boolean flexible, double inset) {
        double mass = DENSITY * Math.PI * RADIUS * RADIUS * LENGTH;
        double kb = 3 * p[YOUNG] * Math.PI * Math.pow(RADIUS, 4) / (4 * Math.pow(LENGTH, 3));
        double p0 = p[PRELOAD] / p[KN];
        double activity = p0 / (p0 + 2e-6);
        double mu = p[MUK] + (p[MUS] - p[MUK]) * Math.exp(-Math.pow(p[SPEED] / p[VS], 2));
        double sigma = (activity * p[SPEED] / p[SLIP_LENGTH]) /
            (activity * p[SPEED] / (p[SLIP_LENGTH] * mu) + (1 - activity) / .0005);
        double sx = p[PRELOAD] * sigma, sy = mass * GRAVITY - p[PRELOAD];
        double q = 0, torque = 0;
        int index = p[ANGLE] >= 0 ? 0 : 1;
        for (int i = 0; i < ZETA.length; i++) {
            if (point(ZETA[i], offset(inset, i), p[ANGLE], q)[1] < point(ZETA[index], offset(inset, index), p[ANGLE], q)[1]) {
                index = i;
            }
        }
        for (int i = 0; i < 12; i++) {
            double[] h = point(0, 0, p[ANGLE], q);
            double[] tip = point(ZETA[index], offset(inset, index), p[ANGLE], q);
            torque = h[1] * sx - h[0] * sy - tip[1] * sx - tip[0] * p[PRELOAD];
            if (flexible) {
                q = (h[2] * sx + h[3] * sy - tip[2] * sx + tip[3] * p[PRELOAD] + slope(0) * torque) / kb;
            }
        }
        double[] h = point(0, 0, p[ANGLE], q), tip = point(ZETA[index], offset(inset, index), p[ANGLE], q);
        double yc = -tip[1] - p0;
        for (int i = 0; i < ZETA.length; i++) {
            if (i != index && yc + point(ZETA[i], offset(inset, i), p[ANGLE], q)[1] < 0) {
                throw new IllegalArgumentException("Multiple contacts in the preload state");
            }
        }
        return new double[]{q, yc, h[0], yc + h[1], p[ANGLE] + q * slope(0), sx, sy, torque, sigma, index};
    }

    private static void param(Model model, String name, double value, String unit, String description) {
        model.param().set(name, Double.toString(value) + (unit.isEmpty() ? "" : "[" + unit + "]"), description);
    }

    private static void setParameters(Model model, double[] p, double[] ref, double perturbation,
                                      boolean flexible, double inset) {
        param(model, "rodL", LENGTH, "m", "Free chalk length");
        param(model, "rodR", RADIUS, "m", "Shank radius");
        param(model, "rhoC", DENSITY, "kg/m^3", "Chalk density");
        param(model, "grav", GRAVITY, "m/s^2", "Gravity");
        param(model, "thetaRef", p[ANGLE], "rad", "Steady-slide angle from vertical");
        param(model, "speedBoard", p[SPEED], "m/s", "Speed of the board to the left");
        param(model, "normalRef", p[PRELOAD], "N", "Normal steady-slide preload");
        param(model, "kxG", p[KX], "N/m", "Grip horizontal stiffness");
        param(model, "kyG", p[KY], "N/m", "Grip vertical stiffness");
        param(model, "ktG", p[KT], "N*m", "Grip torsional stiffness per radian");
        param(model, "youngC", p[YOUNG], "Pa", "Uncalibrated chalk Young modulus");
        param(model, "knC", p[KN], "N/m", "Normal penalty stiffness at each sampled surface point");
        param(model, "cxG", p[CX], "N*s/m", "Grip horizontal damping");
        param(model, "cyG", p[CY], "N*s/m", "Grip vertical damping");
        param(model, "ctG", p[CT], "N*m*s", "Grip rotational damping");
        param(model, "zetaB", p[FLEX_DAMPING], "", "Assumed bending-mode damping ratio");
        param(model, "cnC", p[CN], "N*s/m", "Closing contact damping");
        param(model, "staticMu", p[MUS], "", "Upper friction coefficient");
        param(model, "slideMu", p[MUK], "", "High-speed sliding coefficient");
        param(model, "vStrib", p[VS], "m/s", "Stribeck velocity scale");
        param(model, "bristleLen", p[SLIP_LENGTH], "m", "Characteristic bristle slip length");
        param(model, "pSmooth", 2e-6, "m", "Contact activity transition length");
        param(model, "airRelax", .0005, "s", "Out-of-contact bristle relaxation");
        param(model, "ycRef", ref[REF_YC], "m", "Reference centre height");
        param(model, "bendRef", ref[REF_BEND], "m", "Reference bending coordinate");
        param(model, "xGripRef", ref[REF_GRIP_X], "m", "Reference grip x");
        param(model, "yGripRef", ref[REF_GRIP_Y], "m", "Reference grip y");
        param(model, "thetaGripRef", ref[REF_GRIP_THETA], "rad", "Reference grip angle");
        param(model, "fxRef", ref[REF_FORCE_X], "N", "Grip preload x force");
        param(model, "fyRef", ref[REF_FORCE_Y], "N", "Grip preload y force");
        param(model, "tauRef", ref[REF_TORQUE], "N*m", "Grip twisting preload");
        param(model, "thetaKick", perturbation, "rad", "Initial angular perturbation");
        param(model, "bendOn", flexible ? 1 : 0, "", "1 = elastic mode active; 0 = locked-bending control");
        param(model, "tipInset", inset, "m", "Radial inset over the final 3% of the rod");
        model.param().set("massC", "rhoC*pi*rodR^2*rodL");
        model.param().set("inertiaC", "massC*rodL^2/12");
        model.param().set("modeMass", "massC*9/2800");
        model.param().set("kbC", "3*youngC*pi*rodR^4/(4*rodL^3)");
        model.param().set("cbC", "2*zetaB*sqrt(kbC*modeMass)");
        model.param().set("lScale", "1[mm]");
        model.param().set("aScale", "0.01[rad]");
        model.param().set("vScale", "1[m/s]");
        model.param().set("oScale", "10[1/s]");
    }

    private static void pointVariables(ModelNode comp, String tag, double s, String radial) {
        var v = comp.variable("vars");
        v.set(tag + "Phi", Double.toString(shape(s)));
        v.set(tag + "Slope", "(" + ((3 * s - 1.5 * s * s - 1.05)) + ")/rodL");
        v.set(tag + "A", "(" + (s - .5) + ")*rodL-(" + radial + ")*sin(bendC*" + tag + "Slope)");
        v.set(tag + "B", "bendC*" + tag + "Phi+(" + radial + ")*cos(bendC*" + tag + "Slope)");
        v.set(tag + "Aq", "-(" + radial + ")*cos(bendC*" + tag + "Slope)*" + tag + "Slope");
        v.set(tag + "Bq", tag + "Phi-(" + radial + ")*sin(bendC*" + tag + "Slope)*" + tag + "Slope");
        v.set(tag + "rx", tag + "A*sin(angleC)+" + tag + "B*cos(angleC)");
        v.set(tag + "ry", "-" + tag + "A*cos(angleC)+" + tag + "B*sin(angleC)");
        v.set(tag + "xq", tag + "Aq*sin(angleC)+" + tag + "Bq*cos(angleC)");
        v.set(tag + "yq", "-" + tag + "Aq*cos(angleC)+" + tag + "Bq*sin(angleC)");
        v.set(tag + "vx", "vxC-" + tag + "ry*omegaC+" + tag + "xq*bendVel");
        v.set(tag + "vy", "vyC+" + tag + "rx*omegaC+" + tag + "yq*bendVel");
    }

    private static String sum(List<String> parts) { return String.join("+", parts); }

    private static void mechanics(ModelNode comp) {
        var v = comp.variable().create("vars");
        v.set("xCentre", "qcx*lScale");
        v.set("yCentre", "ycRef+qcy*lScale");
        v.set("angleC", "thetaRef+qtheta*aScale");
        v.set("bendC", "bendRef+qbend*lScale");
        v.set("vxC", "qux*vScale");
        v.set("vyC", "quy*vScale");
        v.set("omegaC", "qomega*oScale");
        v.set("bendVel", "qubend*vScale");
        pointVariables(comp, "grip", 0, "0[m]");
        v.set("dxG", "xCentre+griprx-xGripRef");
        v.set("dyG", "yCentre+gripry-yGripRef");
        v.set("dthetaG", "angleC+bendC*gripSlope-thetaGripRef");
        v.set("omegaG", "omegaC+bendVel*gripSlope");
        v.set("fxG", "fxRef-kxG*dxG-cxG*gripvx");
        v.set("fyG", "fyRef-kyG*dyG-cyG*gripvy");
        v.set("tauG", "tauRef-ktG*dthetaG-ctG*omegaG");
        List<String> normals = new ArrayList<>(), sides = new ArrayList<>(), gaps = new ArrayList<>();
        List<String> tangential = new ArrayList<>(), torques = new ArrayList<>(), modal = new ArrayList<>();
        List<String> energies = new ArrayList<>(), fric = new ArrayList<>(), damp = new ArrayList<>();
        for (int i = 0; i < ZETA.length; i++) {
            String point = "s" + i;
            String sign = i % 2 == 0 ? "-" : "";
            pointVariables(comp, point, ZETA[i], sign + (i < 2 ? "(rodR-tipInset)" : "rodR"));
            v.set(point + "Gap", "yCentre+" + point + "ry", "Signed plane gap at surface point " + i);
            v.set(point + "Pen", "max(-" + point + "Gap,0[m])");
            v.set(point + "Active", point + "Pen/(" + point + "Pen+pSmooth)");
            v.set(point + "Close", "max(-" + point + "vy,0[m/s])");
            v.set(point + "Normal", "knC*" + point + "Pen+cnC*" + point + "Active*" + point + "Close");
            v.set(point + "Slip", point + "vx+speedBoard");
            v.set(point + "Mu", "slideMu+(staticMu-slideMu)*exp(-(" + point + "Slip/vStrib)^2)");
            v.set(point + "Ft", "-" + point + "Normal*zbr" + i);
            v.set(point + "BrRate", point + "Active*(" + point + "Slip-abs(" + point + "Slip)*zbr" + i + "/" + point
                  + "Mu)/bristleLen-(1-" + point + "Active)*zbr" + i + "/airRelax");
            v.set(point + "Board", "xCentre+" + point + "rx+speedBoard*t");
            v.set(point + "Wear", point + "Normal*abs(" + point + "Slip)", "Load-slip powder source up to a wear/transfer factor");
            v.set(point + "Loss", point + "Wear*zbr" + i + "^2/" + point + "Mu", "Bristle relaxation deposition proxy");
            normals.add(point + "Normal");
            if (i >= 2) sides.add(point + "Normal");
            gaps.add(point + "Gap");
            tangential.add(point + "Ft");
            torques.add("(-" + point + "ry*" + point + "Ft+" + point + "rx*" + point + "Normal)");
            modal.add("(" + point + "xq*" + point + "Ft+" + point + "yq*" + point + "Normal)");
            energies.add("0.5*knC*" + point + "Pen^2");
            fric.add("(-" + point + "Ft*" + point + "Slip)");
            damp.add("cnC*" + point + "Active*" + point + "Close^2");
        }
        String min = gaps.get(0);
        for (int i = 1; i < gaps.size(); i++) min = "min(" + min + "," + gaps.get(i) + ")";
        v.set("gapMin", min, "All-point geometric opening when positive");
        v.set("allN", sum(normals));
        v.set("sideN", sum(sides));
        v.set("allFt", sum(tangential));
        v.set("allTau", "-gripry*fxG+griprx*fyG+tauG+" + sum(torques));
        v.set("allModal", "gripxq*fxG+gripyq*fyG+gripSlope*tauG-kbC*bendC-cbC*bendVel+" + sum(modal));
        v.set("accX", "(fxG+allFt)/massC");
        v.set("accY", "(fyG+allN)/massC-grav");
        v.set("accOmega", "(allTau-2*modeMass*bendC*bendVel*omegaC)/(inertiaC+modeMass*bendC^2)");
        v.set("accB", "bendOn*(allModal/modeMass+bendC*omegaC^2)");
        v.set("mechE", "0.5*massC*(vxC^2+vyC^2)+0.5*(inertiaC+modeMass*bendC^2)*omegaC^2"
              + "+0.5*modeMass*bendVel^2+massC*grav*yCentre+0.5*kbC*bendC^2"
              + "+0.5*kxG*dxG^2-fxRef*dxG+0.5*kyG*dyG^2-fyRef*dyG"
              + "+0.5*ktG*dthetaG^2-tauRef*dthetaG+" + sum(energies));
        v.set("boardPower", "-allFt*speedBoard");
        v.set("fricPower", sum(fric));
        v.set("dampingPower", "cxG*gripvx^2+cyG*gripvy^2+ctG*omegaG^2+cbC*bendVel^2+" + sum(damp));
    }

    private static void solve(String label, double[] p, double perturbation, double endTime, double sample,
                              double maxStep, double tolerance, boolean save, boolean flexible, double inset)
            throws IOException {
        System.out.println("Solving flexible chalk case " + label);
        double[] ref = equilibrium(p, flexible, inset);
        Model model = ModelUtil.create("ChalkV4");
        model.label("chalk_v4_" + label + ".mph");
        setParameters(model, p, ref, perturbation, flexible, inset);
        ModelNode comp = model.component().create("comp1", true);
        comp.label("Four mechanical coordinates and eight contact bristles");
        mechanics(comp);
        comp.physics().create("ge", "GlobalEquations");
        var equations = comp.physics("ge").feature("ge1");
        equations.label("Free translation, rotation, elastic bending and surface friction");
        String[] rhs = {"vxC/lScale", "vyC/lScale", "omegaC/aScale", "bendVel/lScale", "accX/vScale",
                        "accY/vScale", "accOmega/oScale", "accB/vScale"};
        for (int i = 0; i < DYNAMIC_STATES.length; i++) {
            initialize(equations, i, DYNAMIC_STATES[i], rhs[i], i == 2 ? "thetaKick/aScale" : "0");
        }
        for (int i = 0; i < ZETA.length; i++) {
            initialize(equations, DYNAMIC_STATES.length + i, "zbr" + i, "s" + i + "BrRate",
                       i == ref[REF_RIM] ? Double.toString(ref[REF_BRISTLE]) : "0");
        }
        model.study().create("std1");
        model.study("std1").label("Sliding and free-flight limit cycle");
        var step = model.study("std1").feature().create("time", "Transient");
        step.set("tlist", "range(0," + sample + "," + endTime + ")");
        step.set("usertol", true);
        step.set("rtol", tolerance);
        model.study("std1").createAutoSequences("all");
        String sol = model.sol().tags()[0];
        for (String tag : model.sol(sol).feature().tags()) {
            SolverFeature feature = model.sol(sol).feature(tag);
            if (feature.getType().equals("Time")) {
                feature.set("timemethod", "bdf");
                feature.set("consistent", "off");
                feature.set("maxstepconstraintbdf", "const");
                feature.set("maxstepbdf", maxStep);
            }
        }
        model.sol(sol).runAll();
        String dataset = model.result().dataset().tags()[0];
        exportTrace(model, dataset, label + ".csv");
        if (save) {
            plot(model, dataset, "gap", "Minimum surface gap", "gapMin", "mm");
            plot(model, dataset, "load", "Normal contact force", "allN", "N");
            plot(model, dataset, "side", "Sidewall contribution to normal force", "sideN", "N");
            plot(model, dataset, "bend", "Elastic bending coordinate", "bendC", "um");
            plot(model, dataset, "phase", "Centre velocity along board", "vxC+speedBoard", "m/s");
            model.save("chalk_v4_" + label + ".mph");
        }
        ModelUtil.remove(model.tag());
    }

    private static void initialize(com.comsol.model.physics.PhysicsFeature equations, int i, String state,
                                   String rhs, String initial) {
        equations.setIndex("name", state, i, 0);
        equations.setIndex("equation", "1[s]*(" + state + "t-(" + rhs + "))", i, 0);
        equations.setIndex("initialValueU", initial, i, 0);
        equations.setIndex("initialValueUt", "0", i, 0);
    }

    private static void plot(Model model, String dataset, String tag, String label, String expr, String unit) {
        var group = model.result().create(tag, "PlotGroup1D");
        group.label(label);
        group.set("data", dataset);
        group.create("curve", "Global");
        group.feature("curve").set("expr", new String[]{expr});
        group.feature("curve").set("unit", new String[]{unit});
    }

    private static void exportTrace(Model model, String dataset, String filename) {
        String[][] common = {
            {"time_s", "t", "s"}, {"board_speed_m_s", "speedBoard", "m/s"},
            {"gap_m", "gapMin", "m"}, {"normal_n", "allN", "N"}, {"side_n", "sideN", "N"},
            {"angle_rad", "angleC", "rad"}, {"bend_m", "bendC", "m"}, {"centre_x_m", "xCentre", "m"},
            {"centre_y_m", "yCentre", "m"}, {"vx_m_s", "vxC", "m/s"}, {"vy_m_s", "vyC", "m/s"},
            {"omega_rad_s", "omegaC", "1/s"}, {"bend_rate_m_s", "bendVel", "m/s"},
            {"mechanical_j", "mechE", "J"}, {"board_power_w", "boardPower", "W"},
            {"friction_power_w", "fricPower", "W"}, {"damping_power_w", "dampingPower", "W"}
        };
        List<String[]> columns = new ArrayList<>(List.of(common));
        for (int i = 0; i < ZETA.length; i++) {
            String point = "s" + i;
            columns.add(new String[]{point + "_board_m", point + "Board", "m"});
            columns.add(new String[]{point + "_wear_w", point + "Wear", "W"});
            columns.add(new String[]{point + "_loss_w", point + "Loss", "W"});
        }
        var output = model.result().numerical().create("trajectory", "EvalGlobal");
        output.set("data", dataset);
        output.set("expr", columns.stream().map(x -> x[1]).toArray(String[]::new));
        output.set("unit", columns.stream().map(x -> x[2]).toArray(String[]::new));
        double[][] rows = output.getReal(true);
        if (rows.length < 2 || rows[0].length != columns.size()) {
            throw new IllegalStateException(String.format(Locale.ROOT, "Unexpected %d-column export", columns.size()));
        }
        var table = model.result().table().create("raw", "Table");
        table.label("Flexible chalk transient");
        table.comments("SI columns and time samples");
        table.setTableData(rows);
        table.setColumnHeaders(columns.stream().map(x -> x[0]).toArray(String[]::new));
        table.save(filename, true);
        model.result().table().remove("raw");
    }
}
