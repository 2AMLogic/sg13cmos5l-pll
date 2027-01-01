* Open-loop probe 3 (issue #31): pinned pfd + cp + loop_filter near the locked delay,
* with nominal NMOS bias (b...) and with IBN = ICN = 12 uA as in the `inject` run (i...).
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
* arm b175: tau = 1.75 ns, IBN = ICN = 10 uA
Vfbb175 fbb175 0 pulse(0 3.3 21.75n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdb175 ref fbb175 upb175 dnb175 vdd 0 pfd
Ibpb175 ibpb175 0 10u
Icpb175 icpb175 0 10u
Ibnb175 0 ibnb175 10u
Icnb175 0 icnb175 10u
Xcpb175 upb175 dnb175 ibpb175 icpb175 ibnb175 icnb175 ob175 vdd 0 cp
Vsb175 ob175 vcb175 0
Xlfb175 vcb175 0 loop_filter
.ic v(vcb175)=1.19 v(ob175)=1.19 v(xlfb175.nz)=1.19 v(upb175)=0 v(dnb175)=0
* arm b200: tau = 2.0 ns, IBN = ICN = 10 uA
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
* arm b225: tau = 2.25 ns, IBN = ICN = 10 uA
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
* arm i200: tau = 2.0 ns, IBN = ICN = 12 uA
Vfbi200 fbi200 0 pulse(0 3.3 22.0n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdi200 ref fbi200 upi200 dni200 vdd 0 pfd
Ibpi200 ibpi200 0 10u
Icpi200 icpi200 0 10u
Ibni200 0 ibni200 12u
Icni200 0 icni200 12u
Xcpi200 upi200 dni200 ibpi200 icpi200 ibni200 icni200 oi200 vdd 0 cp
Vsi200 oi200 vci200 0
Xlfi200 vci200 0 loop_filter
.ic v(vci200)=1.19 v(oi200)=1.19 v(xlfi200.nz)=1.19 v(upi200)=0 v(dni200)=0
* arm i225: tau = 2.25 ns, IBN = ICN = 12 uA
Vfbi225 fbi225 0 pulse(0 3.3 22.25n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdi225 ref fbi225 upi225 dni225 vdd 0 pfd
Ibpi225 ibpi225 0 10u
Icpi225 icpi225 0 10u
Ibni225 0 ibni225 12u
Icni225 0 icni225 12u
Xcpi225 upi225 dni225 ibpi225 icpi225 ibni225 icni225 oi225 vdd 0 cp
Vsi225 oi225 vci225 0
Xlfi225 vci225 0 loop_filter
.ic v(vci225)=1.19 v(oi225)=1.19 v(xlfi225.nz)=1.19 v(upi225)=0 v(dni225)=0
* arm i250: tau = 2.5 ns, IBN = ICN = 12 uA
Vfbi250 fbi250 0 pulse(0 3.3 22.5n 100p 100p 5.323333e-08 1.066667e-07)
Xpfdi250 ref fbi250 upi250 dni250 vdd 0 pfd
Ibpi250 ibpi250 0 10u
Icpi250 icpi250 0 10u
Ibni250 0 ibni250 12u
Icni250 0 icni250 12u
Xcpi250 upi250 dni250 ibpi250 icpi250 ibni250 icni250 oi250 vdd 0 cp
Vsi250 oi250 vci250 0
Xlfi250 vci250 0 loop_filter
.ic v(vci250)=1.19 v(oi250)=1.19 v(xlfi250.nz)=1.19 v(upi250)=0 v(dni250)=0
.control
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/cap_cmomi.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/r3_cmc.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/mosvar.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103_nqs.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103.osdi
set numdgt=10
set num_threads=1
tran 10p 229.3333n 0 10p
meas tran qb175_0 integ i(vsb175) from=1.500000e-08 to=1.216667e-07
meas tran qb175_1 integ i(vsb175) from=1.216667e-07 to=2.283333e-07
meas tran vdumpb175_pre find v(xcpb175.vdump) at=1.246667e-07
meas tran vcb175_pre find v(vcb175) at=1.246667e-07
meas tran wupb175 trig v(upb175) val=1.65 rise=2 targ v(upb175) val=1.65 fall=2
meas tran wdnb175 trig v(dnb175) val=1.65 rise=2 targ v(dnb175) val=1.65 fall=2
meas tran qb200_0 integ i(vsb200) from=1.500000e-08 to=1.216667e-07
meas tran qb200_1 integ i(vsb200) from=1.216667e-07 to=2.283333e-07
meas tran vdumpb200_pre find v(xcpb200.vdump) at=1.246667e-07
meas tran vcb200_pre find v(vcb200) at=1.246667e-07
meas tran wupb200 trig v(upb200) val=1.65 rise=2 targ v(upb200) val=1.65 fall=2
meas tran wdnb200 trig v(dnb200) val=1.65 rise=2 targ v(dnb200) val=1.65 fall=2
meas tran qb225_0 integ i(vsb225) from=1.500000e-08 to=1.216667e-07
meas tran qb225_1 integ i(vsb225) from=1.216667e-07 to=2.283333e-07
meas tran vdumpb225_pre find v(xcpb225.vdump) at=1.246667e-07
meas tran vcb225_pre find v(vcb225) at=1.246667e-07
meas tran wupb225 trig v(upb225) val=1.65 rise=2 targ v(upb225) val=1.65 fall=2
meas tran wdnb225 trig v(dnb225) val=1.65 rise=2 targ v(dnb225) val=1.65 fall=2
meas tran qi200_0 integ i(vsi200) from=1.500000e-08 to=1.216667e-07
meas tran qi200_1 integ i(vsi200) from=1.216667e-07 to=2.283333e-07
meas tran vdumpi200_pre find v(xcpi200.vdump) at=1.246667e-07
meas tran vci200_pre find v(vci200) at=1.246667e-07
meas tran wupi200 trig v(upi200) val=1.65 rise=2 targ v(upi200) val=1.65 fall=2
meas tran wdni200 trig v(dni200) val=1.65 rise=2 targ v(dni200) val=1.65 fall=2
meas tran qi225_0 integ i(vsi225) from=1.500000e-08 to=1.216667e-07
meas tran qi225_1 integ i(vsi225) from=1.216667e-07 to=2.283333e-07
meas tran vdumpi225_pre find v(xcpi225.vdump) at=1.246667e-07
meas tran vci225_pre find v(vci225) at=1.246667e-07
meas tran wupi225 trig v(upi225) val=1.65 rise=2 targ v(upi225) val=1.65 fall=2
meas tran wdni225 trig v(dni225) val=1.65 rise=2 targ v(dni225) val=1.65 fall=2
meas tran qi250_0 integ i(vsi250) from=1.500000e-08 to=1.216667e-07
meas tran qi250_1 integ i(vsi250) from=1.216667e-07 to=2.283333e-07
meas tran vdumpi250_pre find v(xcpi250.vdump) at=1.246667e-07
meas tran vci250_pre find v(vci250) at=1.246667e-07
meas tran wupi250 trig v(upi250) val=1.65 rise=2 targ v(upi250) val=1.65 fall=2
meas tran wdni250 trig v(dni250) val=1.65 rise=2 targ v(dni250) val=1.65 fall=2
rusage time
.endc
.end
