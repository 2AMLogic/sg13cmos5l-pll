* Open-loop probe (issue #31): pinned pfd + cp + loop_filter, FB delayed after REF by tau.
* Charge the pump delivers to the filter per reference cycle, through a 0 V source.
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
* arm 0: tau = 0.0 ns
Vfb0 fb0 0 pulse(0 3.3 20.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfd0 ref fb0 up0 dn0 vdd 0 pfd
Ibp0 ibp0 0 10u
Icp0 icp0 0 10u
Ibn0 0 ibn0 10u
Icn0 0 icn0 10u
Xcp0 up0 dn0 ibp0 icp0 ibn0 icn0 o0 vdd 0 cp
Vs0 o0 vc0 0
Xlf0 vc0 0 loop_filter
.ic v(vc0)=1.19 v(o0)=1.19 v(xlf0.nz)=1.19 v(up0)=0 v(dn0)=0
* arm 1: tau = 1.0 ns
Vfb1 fb1 0 pulse(0 3.3 21.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfd1 ref fb1 up1 dn1 vdd 0 pfd
Ibp1 ibp1 0 10u
Icp1 icp1 0 10u
Ibn1 0 ibn1 10u
Icn1 0 icn1 10u
Xcp1 up1 dn1 ibp1 icp1 ibn1 icn1 o1 vdd 0 cp
Vs1 o1 vc1 0
Xlf1 vc1 0 loop_filter
.ic v(vc1)=1.19 v(o1)=1.19 v(xlf1.nz)=1.19 v(up1)=0 v(dn1)=0
* arm 2: tau = 2.0 ns
Vfb2 fb2 0 pulse(0 3.3 22.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfd2 ref fb2 up2 dn2 vdd 0 pfd
Ibp2 ibp2 0 10u
Icp2 icp2 0 10u
Ibn2 0 ibn2 10u
Icn2 0 icn2 10u
Xcp2 up2 dn2 ibp2 icp2 ibn2 icn2 o2 vdd 0 cp
Vs2 o2 vc2 0
Xlf2 vc2 0 loop_filter
.ic v(vc2)=1.19 v(o2)=1.19 v(xlf2.nz)=1.19 v(up2)=0 v(dn2)=0
* arm 3: tau = 3.0 ns
Vfb3 fb3 0 pulse(0 3.3 23.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfd3 ref fb3 up3 dn3 vdd 0 pfd
Ibp3 ibp3 0 10u
Icp3 icp3 0 10u
Ibn3 0 ibn3 10u
Icn3 0 icn3 10u
Xcp3 up3 dn3 ibp3 icp3 ibn3 icn3 o3 vdd 0 cp
Vs3 o3 vc3 0
Xlf3 vc3 0 loop_filter
.ic v(vc3)=1.19 v(o3)=1.19 v(xlf3.nz)=1.19 v(up3)=0 v(dn3)=0
.control
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/cap_cmomi.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/r3_cmc.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/mosvar.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103_nqs.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103.osdi
set numdgt=10
set num_threads=1
tran 10p 553.3333n 0 10p
meas tran q0_0 integ i(vs0) from=1.500000e-08 to=1.216667e-07
meas tran q0_1 integ i(vs0) from=1.216667e-07 to=2.283333e-07
meas tran q0_2 integ i(vs0) from=2.283333e-07 to=3.350000e-07
meas tran q0_3 integ i(vs0) from=3.350000e-07 to=4.416667e-07
meas tran q0_4 integ i(vs0) from=4.416667e-07 to=5.483333e-07
meas tran vdump0_min min v(xcp0.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump0_max max v(xcp0.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump0_pre find v(xcp0.vdump) at=2.313333e-07
meas tran vc0_pre find v(vc0) at=2.313333e-07
meas tran wup0 trig v(up0) val=1.65 rise=3 targ v(up0) val=1.65 fall=3
meas tran wdn0 trig v(dn0) val=1.65 rise=3 targ v(dn0) val=1.65 fall=3
meas tran q1_0 integ i(vs1) from=1.500000e-08 to=1.216667e-07
meas tran q1_1 integ i(vs1) from=1.216667e-07 to=2.283333e-07
meas tran q1_2 integ i(vs1) from=2.283333e-07 to=3.350000e-07
meas tran q1_3 integ i(vs1) from=3.350000e-07 to=4.416667e-07
meas tran q1_4 integ i(vs1) from=4.416667e-07 to=5.483333e-07
meas tran vdump1_min min v(xcp1.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump1_max max v(xcp1.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump1_pre find v(xcp1.vdump) at=2.313333e-07
meas tran vc1_pre find v(vc1) at=2.313333e-07
meas tran wup1 trig v(up1) val=1.65 rise=3 targ v(up1) val=1.65 fall=3
meas tran wdn1 trig v(dn1) val=1.65 rise=3 targ v(dn1) val=1.65 fall=3
meas tran q2_0 integ i(vs2) from=1.500000e-08 to=1.216667e-07
meas tran q2_1 integ i(vs2) from=1.216667e-07 to=2.283333e-07
meas tran q2_2 integ i(vs2) from=2.283333e-07 to=3.350000e-07
meas tran q2_3 integ i(vs2) from=3.350000e-07 to=4.416667e-07
meas tran q2_4 integ i(vs2) from=4.416667e-07 to=5.483333e-07
meas tran vdump2_min min v(xcp2.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump2_max max v(xcp2.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump2_pre find v(xcp2.vdump) at=2.313333e-07
meas tran vc2_pre find v(vc2) at=2.313333e-07
meas tran wup2 trig v(up2) val=1.65 rise=3 targ v(up2) val=1.65 fall=3
meas tran wdn2 trig v(dn2) val=1.65 rise=3 targ v(dn2) val=1.65 fall=3
meas tran q3_0 integ i(vs3) from=1.500000e-08 to=1.216667e-07
meas tran q3_1 integ i(vs3) from=1.216667e-07 to=2.283333e-07
meas tran q3_2 integ i(vs3) from=2.283333e-07 to=3.350000e-07
meas tran q3_3 integ i(vs3) from=3.350000e-07 to=4.416667e-07
meas tran q3_4 integ i(vs3) from=4.416667e-07 to=5.483333e-07
meas tran vdump3_min min v(xcp3.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump3_max max v(xcp3.vdump) from=2.283333e-07 to=3.350000e-07
meas tran vdump3_pre find v(xcp3.vdump) at=2.313333e-07
meas tran vc3_pre find v(vc3) at=2.313333e-07
meas tran wup3 trig v(up3) val=1.65 rise=3 targ v(up3) val=1.65 fall=3
meas tran wdn3 trig v(dn3) val=1.65 rise=3 targ v(dn3) val=1.65 fall=3
rusage time
.endc
.end
