* Open-loop probe 4 (issue #31): pinned pfd + cp + loop_filter at two delays,
* repeated at five maximum time steps. Charge into the filter in the second cycle.
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib mos_tt
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include pfd.spice
.include cp.spice
.include loop_filter.spice
.global sub!
Vsub sub! 0 0
Vdd vdd 0 3.3
.temp 27
Vref ref 0 pulse(0 3.3 20n 100p 100p 5.323333e-08 1.066667e-07)
* arm b200: tau = 2.0 ns
Vfbb200 fbb200 0 pulse(0 3.3 22.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdb200 ref fbb200 upb200 dnb200 vdd 0 pfd
Ibpb200 ibpb200 0 10u
Icpb200 icpb200 0 10u
Ibnb200 0 ibnb200 10u
Icnb200 0 icnb200 10u
Xcpb200 upb200 dnb200 ibpb200 icpb200 ibnb200 icnb200 ob200 vdd 0 cp
Vsb200 ob200 vcb200 0
Xlfb200 vcb200 0 loop_filter
.ic v(vcb200)=1.19 v(ob200)=1.19 v(xlfb200.nz)=1.19 v(upb200)=0 v(dnb200)=0
* arm b225: tau = 2.25 ns
Vfbb225 fbb225 0 pulse(0 3.3 22.25n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdb225 ref fbb225 upb225 dnb225 vdd 0 pfd
Ibpb225 ibpb225 0 10u
Icpb225 icpb225 0 10u
Ibnb225 0 ibnb225 10u
Icnb225 0 icnb225 10u
Xcpb225 upb225 dnb225 ibpb225 icpb225 ibnb225 icnb225 ob225 vdd 0 cp
Vsb225 ob225 vcb225 0
Xlfb225 vcb225 0 loop_filter
.ic v(vcb225)=1.19 v(ob225)=1.19 v(xlfb225.nz)=1.19 v(upb225)=0 v(dnb225)=0
.control
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/cap_cmomi.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/r3_cmc.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/mosvar.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103_nqs.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103.osdi
set numdgt=10
set num_threads=1
foreach st 100p 50p 25p 10p 5p
  echo maximum step $st
  tran $st 229.3333n 0 $st
  meas tran qb200 integ i(vsb200) from=1.216667e-07 to=2.283333e-07
  meas tran wupb200 trig v(upb200) val=1.65 rise=2 targ v(upb200) val=1.65 fall=2
  meas tran wdnb200 trig v(dnb200) val=1.65 rise=2 targ v(dnb200) val=1.65 fall=2
  meas tran qb225 integ i(vsb225) from=1.216667e-07 to=2.283333e-07
  meas tran wupb225 trig v(upb225) val=1.65 rise=2 targ v(upb225) val=1.65 fall=2
  meas tran wdnb225 trig v(dnb225) val=1.65 rise=2 targ v(dnb225) val=1.65 fall=2
end
rusage time
.endc
.end
