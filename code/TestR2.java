import com.comsol.model.*;
import com.comsol.model.util.*;
import java.io.*;
import java.util.*;
public class TestR2 {
 static String root="D:/vibelab/iypt/",out=root+"simulations/FEA_v4r2_2026-12-16/";
 public static void main(String[] args) throws Exception {
 for(String path:new String[]{"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/P00_gantry_z_adapter.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/P01_flexure_base_mount.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/P09_z_column_spacer.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/P10A_loadcell_top_spacer.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/01_cnc_6061_al/P10B_loadcell_rigid_bypass.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/02_mjf_pa12/P02_flexure_mid_bridge.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/02_mjf_pa12/P03_flexure_floating_stage.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/02_mjf_pa12/P04A_theta_hinge_rotor.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/02_mjf_pa12/P04B_swivel_chalk_holder.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/02_mjf_pa12/P08_blackboard_corner_clamp.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/03_sla_tough_resin/P04C_collet_taper_8to11mm.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/03_sla_tough_resin/P04D_collet_cyl_7mm.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/03_sla_tough_resin/P04E_collet_cyl_10mm.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S01_blade_X_routeA_SUS301EH_0p15mm_qty2.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S02_blade_Y_routeA_SUS301EH_0p50mm_qty2.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S03_blade_theta_routeA_SUS301EH_0p20mm_qty4.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S04_blade_X_routeB_SUS301EH_0p15mm_qty2.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S05_blade_Y_routeB_SUS301EH_0p30mm_qty2.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/04_etch_edm_sus301_blades/S06_blade_theta_routeB_SUS301EH_0p15mm_qty4.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/05_laser_edm_plates_shims/H01_clamp_plate_XY_6061T6_2p0mm_qty8.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/05_laser_edm_plates_shims/H02_clamp_plate_theta_6061T6_2p0mm_qty8.step",
"D:/vibelab/iypt/assets/实验装置/chalk-apparatus-v4r2/05_laser_edm_plates_shims/H03_lock_u_shim_304SS_2p0mm_qty4.step"}){
 File file=new File(path);
 String id=file.getName().split("_")[0];
 boolean spring=id.startsWith("S"),lip=id.equals("P08"),resin=path.contains("/03_"),nylon=path.contains("/02_"),ss=id.equals("H03");
 boolean side=id.matches("P04[AB]");
 if(!(side||lip))continue;
 for(int level=0;level<((spring||lip)?2:1);level++){
 try{
 Model m=ModelUtil.create("Model");
 var c=m.component().create("comp1",true);
 var g=c.geom().create("geom1",3);
 g.lengthUnit("mm");
 g.create("imp","Import").set("filename",path);
 boolean rot=id.matches("S0[36]"), horizontal=id.matches("S0[14]");
 double L=rot?15:horizontal?48:50;
 if(spring){
 var block=g.create("cutbox","Block");
 block.set("base","center"); block.set("size",new double[]{L,30,2});
 g.create("span","Intersection").selection("input").set("imp","cutbox");
 }
 g.run();
 double[] bb=g.getBoundingBox(); double h=bb[5]-.0025;
 var mat=c.material().create("mat1","Common");
 mat.label(spring?"SUS301-EH":ss?"304":resin?"Somos Taurus UV":nylon?"MJF PA12 XY":"6061-T6");
 var p=mat.propertyGroup("def");
 p.set("youngsmodulus",(spring?197:ss?193:resin?2.31:nylon?1.7:69)+"[GPa]");
 p.set("poissonsratio",spring||ss?"0.29":resin?"0.38":nylon?"0.39":"0.33");
 p.set("density",(spring?7900:ss?8000:resin?1130:nylon?1010:2700)+"[kg/m^3]");
 var sol=c.physics().create("solid","SolidMechanics","geom1");
 for(int i=0;i<2;i++){
 String tag="end"+i;
 if(resin && i==1){
 var press=sol.create("press","BoundaryLoad",2);
 press.selection().all();
 String q="if(abs(sqrt(x^2+y^2)-6.9[mm])<0.005[mm] && z>3[mm],0.1[MPa],0[Pa])";
 press.set("FperArea",new String[]{"-x/6.9[mm]*"+q,"-y/6.9[mm]*"+q,"0"});
 break;
 }
 var sel=c.selection().create(tag,"Box");
 sel.set("entitydim",2);sel.set("condition","inside");
 double pos=spring?(i-.5)*L:i==0?0:lip?5.52:h;
 sel.set(spring?"xmin":"zmin",pos-.01);sel.set(spring?"xmax":"zmax",pos+.01);
 if(side){
 sel.set("zmin",-100);sel.set("zmax",100);
 sel.set("condition","inside");
 sel.set(i==0?"ymax":"ymin",i==0?bb[2]+.05:bb[3]-.05);
 }
 System.out.println(id+" "+tag+" "+Arrays.toString(sel.entities(2)));
 if(sel.entities(2).length==0) throw new Exception("empty");
 if(lip && i==1){
 var load=sol.create("load","BoundaryLoad",2);
 load.selection().named(tag);
 load.set("FperArea",new String[]{"0","0","10[N]/(5.1[mm]*18[mm])"});
 break;
 }
 var f=sol.create(tag,i==0?"Fixed":"Displacement2",2);
 f.selection().named(tag);
 if(i==1){
 f.set("Direction",lip?new int[]{0,0,1}:new int[]{1,1,1});
 f.set("U0",new String[]{rot?"(z-("+h+"[mm]/2))*pi/30":"0",side?"-0.001[mm]":"0",side?"0":rot?"-x*pi/30":spring?(horizontal?"3[mm]":"2[mm]"):lip?"0.48[mm]":"-0.001[mm]"});
 }
 }
 var mesh=c.mesh().create("mesh1");
 mesh.autoMeshSize(level==0?5:3);
 if(spring){
 var size=mesh.feature("size");
 size.set("custom","on");
 size.set("hmax",level==0?"1.2":"0.65");
 size.set("hmin","0.08");
 var sw=mesh.create("sw","Sweep");
 sw.create("dis","Distribution").set("numelem",level+2);
 }
 mesh.run();
 System.out.println("MESH "+id+" "+mesh.getMinQuality());
 m.study().create("std1").create("stat","Stationary");
 m.study("std1").run();
 var en=m.result().numerical().create("energy","IntVolume");
 en.selection().all();en.set("expr","solid.Ws");
 var vm=m.result().numerical().create("peak","MaxVolume");
 vm.selection().all();vm.set("expr","solid.mises");
 var disp=m.result().numerical().create("motion","MaxVolume");
 disp.selection().all();disp.set("expr","solid.disp");
 System.out.println("DISP "+id+" "+disp.getReal()[0][0]);
 System.out.println("DATA "+id+" "+level+" "+en.getReal()[0][0]+" "+vm.getReal()[0][0]);
 if(level==1||(!spring&&!lip))m.save(out+"test_"+id+".mph");
 }catch(Exception e){System.out.println("FAIL "+id+" "+e);}
 ModelUtil.remove("Model");
 }
 }
 }
}
