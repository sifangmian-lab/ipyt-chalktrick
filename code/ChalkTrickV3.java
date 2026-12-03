import com.comsol.model.Model;
import com.comsol.model.ModelNode;
import com.comsol.model.NumericalFeature;
import com.comsol.model.SolverFeature;
import com.comsol.model.util.ModelUtil;
import java.io.IOException;

/** Reproduce the v3 dry-LuGre penalty-contact model in COMSOL Global ODEs. */
public class ChalkTrickV3 {
    private static final String[][] PARAMETERS = {
        {"rodL", "0.08[m]", "Chalk length"},
        {"rodR", "0.0035[m]", "Chalk radius"},
        {"rhoChalk", "2300[kg/m^3]", "Chalk density"},
        {"grav", "9.8[m/s^2]", "Gravitational acceleration"},
        {"theta0", "20[deg]", "Initial angle from vertical"},
        {"n0", "4[N]", "Initial normal force"},
        {"kxH", "300[N/m]", "Horizontal support stiffness"},
        {"kyH", "1e6[N/m]", "Vertical support stiffness"},
        {"knT", "2e4[N/m]", "Normal contact stiffness"},
        {"cnT", "1[N*s/m]", "Normal contact damping"},
        {"mus", "0.62", "Static friction coefficient"},
        {"muk", "0.51", "Kinetic friction coefficient"},
        {"vstr", "0.01[m/s]", "Stribeck speed"},
        {"sig0", "1e5[N/m]", "LuGre bristle stiffness"},
        {"armRatio", "0.5", "Support lever arm divided by chalk length"},
        {"massC", "rhoChalk*pi*rodR^2*rodL", "Chalk mass"},
        {"inertiaC", "massC*rodL^2/12", "v3 transverse moment of inertia"},
        {"weightC", "massC*grav", "Weight"},
        {"armT", "rodL/2", "Tip lever arm"},
        {"armH", "armRatio*rodL", "Support lever arm"},
        {"yC0", "armT*cos(theta0)-n0/knT", "Initial centre height"},
        {"sx0", "(n0-weightC*armH/(armT+armH))*tan(theta0)", "Initial bristle and horizontal spring force"},
        {"sy0", "weightC-n0", "Initial vertical spring force"},
        {"xH0", "-armH*sin(theta0)", "Initial support x position"},
        {"yH0", "yC0+armH*cos(theta0)", "Initial support y position"},
        {"qLen", "1[mm]", "Position state scale"},
        {"qAng", "0.01", "Angle state scale (rad)"},
        {"qVel", "1[m/s]", "Velocity state scale"},
        {"qRot", "10[1/s]", "Angular velocity state scale"},
        {"qBristle", "10[um]", "Bristle state scale"}
    };
    private static final String[][] VARIABLES = {
        {"xc", "qx*qLen", "Centre x"},
        {"yc", "yC0+qy*qLen", "Centre y"},
        {"th", "theta0+qa*qAng", "Angle from vertical"},
        {"vxC", "qu*qVel", "Horizontal centre velocity"},
        {"vyC", "qv*qVel", "Vertical centre velocity"},
        {"omegaC", "qw*qRot", "Angular velocity"},
        {"bristleZ", "qb*qBristle", "Signed LuGre bristle deflection"},
        {"xtip", "xc+armT*sin(th)", "Tip x in lab coordinates"},
        {"ytip", "yc-armT*cos(th)", "Tip height above undeformed board"},
        {"xSupport", "xc-armH*sin(th)", "Spring attachment x"},
        {"ySupport", "yc+armH*cos(th)", "Spring attachment y"},
        {"sxH", "sx0-kxH*(xSupport-xH0)", "Horizontal spring force"},
        {"syH", "sy0-kyH*(ySupport-yH0)", "Vertical spring force"},
        {"vTipY", "vyC+armT*sin(th)*omegaC", "Vertical tip velocity"},
        {"nTrial", "-knT*ytip-cnT*vTipY", "Normal trial force before unilateral clipping"},
        {"fnT", "if(ytip<0[m],max(nTrial,0[N]),0[N])", "Normal force on chalk"},
        {"vSlip", "vxC+armT*cos(th)*omegaC+vBoard", "Signed tip velocity in board frame"},
        {"fricMu", "muk+(mus-muk)*exp(-(vSlip/vstr)^2)", "Stribeck friction coefficient"},
        {"fricBound", "fnT*fricMu", "LuGre friction force scale"},
        {"fricB", "sig0*bristleZ", "Signed bristle force"},
        {"dzB", "if(fnT>1e-9*n0,vSlip-abs(vSlip)*fricB/max(fricBound,1e-12[N]),0[m/s])", "Bristle rate"},
        {"fricT", "if(fnT>1e-9*n0,fricB,0[N])", "Signed resistance; force on chalk is minus this"},
        {"torqueC", "armT*(-cos(th)*fricT+sin(th)*fnT)-armH*(cos(th)*sxH+sin(th)*syH)", "Net torque about centre"},
        {"xiBoard", "xtip-armT*sin(theta0)+vBoard*t", "Tip coordinate on moving board"},
        {"rateM1", "fnT*abs(vSlip)", "M1 load times absolute slip speed"},
        {"rateM2", "fricT^2*abs(vSlip)/max(fricBound,1e-12[N])", "M2 dry LuGre irreversible power"}
    };
    private static final String[][] EQUATIONS = {
        {"qx", "qxt-vxC/qLen", "0", "Horizontal displacement"},
        {"qy", "qyt-vyC/qLen", "0", "Vertical displacement"},
        {"qa", "qat-omegaC/qAng", "0", "Angular displacement"},
        {"qu", "qut-(sxH-fricT)/(massC*qVel)", "0", "Horizontal velocity"},
        {"qv", "qvt-(syH+fnT-weightC)/(massC*qVel)", "0", "Vertical velocity"},
        {"qw", "qwt-torqueC/(inertiaC*qRot)", "0", "Angular velocity"},
        {"qb", "qbt-dzB/qBristle", "sx0/(sig0*qBristle)", "LuGre bristle deflection"}
    };
    private static final String[][] TRACE = {
        {"time_s", "t", "s"}, {"xi_m", "xiBoard", "m"},
        {"x_c_m", "xc", "m"}, {"y_c_m", "yc", "m"}, {"theta_deg", "th", "deg"},
        {"x_tip_m", "xtip", "m"}, {"y_tip_m", "ytip", "m"},
        {"relative_speed_m_s", "vSlip", "m/s"}, {"normal_n", "fnT", "N"},
        {"tangential_force_n", "-fricT", "N"}, {"lugre_z_m", "bristleZ", "m"},
        {"m1_rate_n_m_s", "rateM1", "W"}, {"m2_rate_w", "rateM2", "W"},
        {"trial_normal_n", "nTrial", "N"}, {"tip_vy_m_s", "vTipY", "m/s"},
        {"friction_scale_n", "fricBound", "N"}
    };

    public static void main(String[] args) throws IOException {
        runCase("nominal", 0.50, 0.200, 4e-6, 5e-6, 1e-9, true);
        runCase("nominal_check", 0.50, 0.200, 8e-6, 20e-6, 1e-7, false);
        runCase("speed_0p10", 0.10, 0.050, 5e-6, 10e-6, 1e-8, true);
        runCase("speed_1p00", 1.00, 0.050, 5e-6, 10e-6, 1e-8, true);
    }

    private static void runCase(String name, double speed, double end, double sample,
                                double step, double relativeTolerance, boolean saveModel) throws IOException {
        Model model = ModelUtil.create("ChalkV3");
        model.label("chalk_v3_" + name + ".mph");
        for (String[] row : PARAMETERS) {
            model.param().set(row[0], row[1], row[2]);
        }
        model.param().set("vBoard", speed + "[m/s]", "Board translation to the left");
        if (Math.abs(model.param().evaluate("sx0")) > model.param().evaluate("mus*n0")) {
            throw new IllegalArgumentException("The requested preload exceeds static friction.");
        }
        ModelNode component = model.component().create("comp1", true);
        component.label("Rigid chalk and moving board");
        component.variable().create("var1");
        for (String[] row : VARIABLES) {
            component.variable("var1").set(row[0], row[1], row[2]);
        }
        component.physics().create("ge", "GlobalEquations");
        var equation = component.physics("ge").feature("ge1");
        equation.label("3-DOF rigid body and dry LuGre");
        for (int i = 0; i < EQUATIONS.length; i++) {
            String[] row = EQUATIONS[i];
            equation.setIndex("name", row[0], i, 0);
            equation.setIndex("equation", "1[s]*(" + row[1] + ")", i, 0);
            equation.setIndex("initialValueU", row[2], i, 0);
            equation.setIndex("initialValueUt", "0", i, 0);
            equation.setIndex("description", row[3], i, 0);
        }
        model.study().create("std1");
        model.study("std1").label("Time-dependent sliding and contact");
        model.study("std1").feature().create("time", "Transient");
        model.study("std1").feature("time").set("tlist", "range(0," + sample + "," + end + ")");
        model.study("std1").feature("time").set("usertol", true);
        model.study("std1").feature("time").set("rtol", relativeTolerance);
        model.study("std1").createAutoSequences("all");
        String solution = model.sol().tags()[0];
        for (String tag : model.sol(solution).feature().tags()) {
            SolverFeature feature = model.sol(solution).feature(tag);
            if (feature.getType().equals("Time")) {
                feature.set("timemethod", "bdf");
                // This is an explicit first-order ODE in its seven states. Preserve the
                // prescribed state at the board speed step, including the preload bristle.
                feature.set("consistent", "off");
                feature.set("maxstepconstraintbdf", "const");
                feature.set("maxstepbdf", step);
            }
        }
        System.out.println("Solving " + name + " at " + speed + " m/s");
        model.sol(solution).runAll();
        String dataset = model.result().dataset().tags()[0];
        writeTrace(model, dataset, name + ".csv");
        if (saveModel) {
            addPlot(model, dataset, "pgslip", "Relative slip speed", "vSlip", "m/s");
            addPlot(model, dataset, "pgnormal", "Normal contact force", "fnT", "N");
            addPlot(model, dataset, "pgheight", "Tip height (negative = penetration)", "ytip", "mm");
            addPlot(model, dataset, "pgpower", "M2 irreversible power", "rateM2", "W");
            model.save("chalk_v3_" + name + ".mph");
        }
        ModelUtil.remove(model.tag());
    }

    private static void addPlot(Model model, String dataset, String tag, String label,
                                String expression, String unit) {
        model.result().create(tag, "PlotGroup1D");
        model.result(tag).label(label);
        model.result(tag).set("data", dataset);
        model.result(tag).create("curve", "Global");
        model.result(tag).feature("curve").set("expr", new String[]{expression});
        model.result(tag).feature("curve").set("unit", new String[]{unit});
    }

    private static void writeTrace(Model model, String dataset, String filename) {
        NumericalFeature evaluation = model.result().numerical().create("trace", "EvalGlobal");
        evaluation.label("Chalk trajectory and deposition proxies");
        evaluation.set("data", dataset);
        String[] headers = new String[TRACE.length];
        String[] expressions = new String[TRACE.length];
        String[] units = new String[TRACE.length];
        for (int i = 0; i < TRACE.length; i++) {
            headers[i] = TRACE[i][0];
            expressions[i] = TRACE[i][1];
            units[i] = TRACE[i][2];
        }
        evaluation.set("expr", expressions);
        evaluation.set("unit", units);
        double[][] rows = evaluation.getReal(true);
        if (rows.length < 2 || rows[0].length != TRACE.length) {
            throw new IllegalStateException("COMSOL global evaluation has unexpected dimensions.");
        }
        var table = model.result().table().create("raw", "Table");
        table.setTableData(rows);
        table.setColumnHeaders(headers);
        table.save(filename, true);
        model.result().table().remove("raw");
    }
}
