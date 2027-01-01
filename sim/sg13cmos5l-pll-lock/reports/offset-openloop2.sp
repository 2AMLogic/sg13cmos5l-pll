* Open-loop probe 2 (issue #31): equal REF and FB edges (tau = 0), one substitution per arm.
* Charge the pump delivers to the filter per reference cycle, through a 0 V source.
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib mos_tt
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include pfd.spice
.include cp.spice
.include loop_filter.spice
.subckt cp_skew UP DN IBP ICP IBN ICN VOUT VDD VSS
*.ipin UP
*.ipin DN
*.iopin IBP
*.iopin ICP
*.iopin IBN
*.iopin ICN
*.opin VOUT
*.iopin VDD
*.iopin VSS
BUP UPB 0 V=3.3*(1-(0.5*(1+tanh((v(up)-1.65)/0.1))))
BDN DNB 0 V=3.3*(1-(0.5*(1+tanh((v(dn)-1.65)/0.1))))
XLEGP IBP ICP UP UPB VOUT VDUMP VDD cp_leg_p
XLEGN IBN ICN DN DNB VOUT VDUMP VSS cp_leg_n
XBUF VOUT IBN IBP VDUMP VDD VSS cp_dumpbuf
XMBP nxp IBP VDD VDD sg13_hv_pmos w=24u l=1u ng=1 m=1
XMBPC IBP ICP nxp VDD sg13_hv_pmos w=24u l=1u ng=1 m=1
XMCP ICP ICP VDD VDD sg13_hv_pmos w=6u l=3u ng=1 m=1
XMBN nxn IBN VSS VSS sg13_hv_nmos w=8u l=1u ng=1 m=1
XMBNC IBN ICN nxn VSS sg13_hv_nmos w=8u l=1u ng=1 m=1
XMCN ICN ICN VSS VSS sg13_hv_nmos w=2u l=3u ng=1 m=1
.ends
.subckt cp_idump UP DN IBP ICP IBN ICN VOUT VDD VSS
*.ipin UP
*.ipin DN
*.iopin IBP
*.iopin ICP
*.iopin IBN
*.iopin ICN
*.opin VOUT
*.iopin VDD
*.iopin VSS
XIUP UP UPB VDD VSS inv_hv
XIDN DN DNB VDD VSS inv_hv
XLEGP IBP ICP UP UPB VOUT VDUMP VDD cp_leg_p
XLEGN IBN ICN DN DNB VOUT VDUMP VSS cp_leg_n
XBUF VOUT IBN IBP VDUMPX VDD VSS cp_dumpbuf
EBUF VDUMP VSS VOUT VSS 1
XMBP nxp IBP VDD VDD sg13_hv_pmos w=24u l=1u ng=1 m=1
XMBPC IBP ICP nxp VDD sg13_hv_pmos w=24u l=1u ng=1 m=1
XMCP ICP ICP VDD VDD sg13_hv_pmos w=6u l=3u ng=1 m=1
XMBN nxn IBN VSS VSS sg13_hv_nmos w=8u l=1u ng=1 m=1
XMBNC IBN ICN nxn VSS sg13_hv_nmos w=8u l=1u ng=1 m=1
XMCN ICN ICN VSS VSS sg13_hv_nmos w=2u l=3u ng=1 m=1
.ends
.global sub!
Vsub sub! 0 0
Vdd vdd 0 3.3
.temp 27
Vref ref 0 pulse(0 3.3 20n 100p 100p 5.323333e-08 1.066667e-07)
Vfb fb 0 pulse(0 3.3 20n 100p 100p 5.323333e-08 1.066667e-07)
* arm skew: pump cp_skew, stiff bias False, VCTRL starts at 1.19 V
Xpfdskew ref fb upskew dnskew vdd 0 pfd
Ibpskew ibpskew 0 10u
Icpskew icpskew 0 10u
Ibnskew 0 ibnskew 10u
Icnskew 0 icnskew 10u
Xcpskew upskew dnskew ibpskew icpskew ibnskew icnskew oskew vdd 0 cp_skew
Vsskew oskew vcskew 0
Xlfskew vcskew 0 loop_filter
.ic v(vcskew)=1.19 v(oskew)=1.19 v(xlfskew.nz)=1.19 v(upskew)=0 v(dnskew)=0
* arm bias: pump cp, stiff bias True, VCTRL starts at 1.19 V
Xpfdbias ref fb upbias dnbias vdd 0 pfd
Ibpbias ibpbias 0 10u
Icpbias icpbias 0 10u
Ibnbias 0 ibnbias 10u
Icnbias 0 icnbias 10u
Vbpbias ibpbias 0 2.5122
Vcpbias icpbias 0 2.04467
Vbnbias ibnbias 0 0.768005
Vcnbias icnbias 0 1.15736
Xcpbias upbias dnbias ibpbias icpbias ibnbias icnbias obias vdd 0 cp
Vsbias obias vcbias 0
Xlfbias vcbias 0 loop_filter
.ic v(vcbias)=1.19 v(obias)=1.19 v(xlfbias.nz)=1.19 v(upbias)=0 v(dnbias)=0
* arm idump: pump cp_idump, stiff bias False, VCTRL starts at 1.19 V
Xpfdidump ref fb upidump dnidump vdd 0 pfd
Ibpidump ibpidump 0 10u
Icpidump icpidump 0 10u
Ibnidump 0 ibnidump 10u
Icnidump 0 icnidump 10u
Xcpidump upidump dnidump ibpidump icpidump ibnidump icnidump oidump vdd 0 cp_idump
Vsidump oidump vcidump 0
Xlfidump vcidump 0 loop_filter
.ic v(vcidump)=1.19 v(oidump)=1.19 v(xlfidump.nz)=1.19 v(upidump)=0 v(dnidump)=0
* arm vc080: pump cp, stiff bias False, VCTRL starts at 0.8 V
Xpfdvc080 ref fb upvc080 dnvc080 vdd 0 pfd
Ibpvc080 ibpvc080 0 10u
Icpvc080 icpvc080 0 10u
Ibnvc080 0 ibnvc080 10u
Icnvc080 0 icnvc080 10u
Xcpvc080 upvc080 dnvc080 ibpvc080 icpvc080 ibnvc080 icnvc080 ovc080 vdd 0 cp
Vsvc080 ovc080 vcvc080 0
Xlfvc080 vcvc080 0 loop_filter
.ic v(vcvc080)=0.8 v(ovc080)=0.8 v(xlfvc080.nz)=0.8 v(upvc080)=0 v(dnvc080)=0
* arm vc165: pump cp, stiff bias False, VCTRL starts at 1.65 V
Xpfdvc165 ref fb upvc165 dnvc165 vdd 0 pfd
Ibpvc165 ibpvc165 0 10u
Icpvc165 icpvc165 0 10u
Ibnvc165 0 ibnvc165 10u
Icnvc165 0 icnvc165 10u
Xcpvc165 upvc165 dnvc165 ibpvc165 icpvc165 ibnvc165 icnvc165 ovc165 vdd 0 cp
Vsvc165 ovc165 vcvc165 0
Xlfvc165 vcvc165 0 loop_filter
.ic v(vcvc165)=1.65 v(ovc165)=1.65 v(xlfvc165.nz)=1.65 v(upvc165)=0 v(dnvc165)=0
* arm vc210: pump cp, stiff bias False, VCTRL starts at 2.1 V
Xpfdvc210 ref fb upvc210 dnvc210 vdd 0 pfd
Ibpvc210 ibpvc210 0 10u
Icpvc210 icpvc210 0 10u
Ibnvc210 0 ibnvc210 10u
Icnvc210 0 icnvc210 10u
Xcpvc210 upvc210 dnvc210 ibpvc210 icpvc210 ibnvc210 icnvc210 ovc210 vdd 0 cp
Vsvc210 ovc210 vcvc210 0
Xlfvc210 vcvc210 0 loop_filter
.ic v(vcvc210)=2.1 v(ovc210)=2.1 v(xlfvc210.nz)=2.1 v(upvc210)=0 v(dnvc210)=0
.control
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/cap_cmomi.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/r3_cmc.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/mosvar.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103_nqs.osdi
pre_osdi $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/osdi/psp103.osdi
set numdgt=10
set num_threads=1
tran 10p 229.3333n 0 10p
meas tran qskew_0 integ i(vsskew) from=1.500000e-08 to=1.216667e-07
meas tran qskew_1 integ i(vsskew) from=1.216667e-07 to=2.283333e-07
meas tran vswskew_pre find v(xcpskew.xlegp.sw) at=1.246667e-07
meas tran vdumpskew_pre find v(xcpskew.vdump) at=1.246667e-07
meas tran vcskew_pre find v(vcskew) at=1.246667e-07
meas tran wupskew trig v(upskew) val=1.65 rise=2 targ v(upskew) val=1.65 fall=2
meas tran wdnskew trig v(dnskew) val=1.65 rise=2 targ v(dnskew) val=1.65 fall=2
meas tran qbias_0 integ i(vsbias) from=1.500000e-08 to=1.216667e-07
meas tran qbias_1 integ i(vsbias) from=1.216667e-07 to=2.283333e-07
meas tran vswbias_pre find v(xcpbias.xlegp.sw) at=1.246667e-07
meas tran vdumpbias_pre find v(xcpbias.vdump) at=1.246667e-07
meas tran vcbias_pre find v(vcbias) at=1.246667e-07
meas tran wupbias trig v(upbias) val=1.65 rise=2 targ v(upbias) val=1.65 fall=2
meas tran wdnbias trig v(dnbias) val=1.65 rise=2 targ v(dnbias) val=1.65 fall=2
meas tran qidump_0 integ i(vsidump) from=1.500000e-08 to=1.216667e-07
meas tran qidump_1 integ i(vsidump) from=1.216667e-07 to=2.283333e-07
meas tran vswidump_pre find v(xcpidump.xlegp.sw) at=1.246667e-07
meas tran vdumpidump_pre find v(xcpidump.vdump) at=1.246667e-07
meas tran vcidump_pre find v(vcidump) at=1.246667e-07
meas tran wupidump trig v(upidump) val=1.65 rise=2 targ v(upidump) val=1.65 fall=2
meas tran wdnidump trig v(dnidump) val=1.65 rise=2 targ v(dnidump) val=1.65 fall=2
meas tran qvc080_0 integ i(vsvc080) from=1.500000e-08 to=1.216667e-07
meas tran qvc080_1 integ i(vsvc080) from=1.216667e-07 to=2.283333e-07
meas tran vswvc080_pre find v(xcpvc080.xlegp.sw) at=1.246667e-07
meas tran vdumpvc080_pre find v(xcpvc080.vdump) at=1.246667e-07
meas tran vcvc080_pre find v(vcvc080) at=1.246667e-07
meas tran wupvc080 trig v(upvc080) val=1.65 rise=2 targ v(upvc080) val=1.65 fall=2
meas tran wdnvc080 trig v(dnvc080) val=1.65 rise=2 targ v(dnvc080) val=1.65 fall=2
meas tran qvc165_0 integ i(vsvc165) from=1.500000e-08 to=1.216667e-07
meas tran qvc165_1 integ i(vsvc165) from=1.216667e-07 to=2.283333e-07
meas tran vswvc165_pre find v(xcpvc165.xlegp.sw) at=1.246667e-07
meas tran vdumpvc165_pre find v(xcpvc165.vdump) at=1.246667e-07
meas tran vcvc165_pre find v(vcvc165) at=1.246667e-07
meas tran wupvc165 trig v(upvc165) val=1.65 rise=2 targ v(upvc165) val=1.65 fall=2
meas tran wdnvc165 trig v(dnvc165) val=1.65 rise=2 targ v(dnvc165) val=1.65 fall=2
meas tran qvc210_0 integ i(vsvc210) from=1.500000e-08 to=1.216667e-07
meas tran qvc210_1 integ i(vsvc210) from=1.216667e-07 to=2.283333e-07
meas tran vswvc210_pre find v(xcpvc210.xlegp.sw) at=1.246667e-07
meas tran vdumpvc210_pre find v(xcpvc210.vdump) at=1.246667e-07
meas tran vcvc210_pre find v(vcvc210) at=1.246667e-07
meas tran wupvc210 trig v(upvc210) val=1.65 rise=2 targ v(upvc210) val=1.65 fall=2
meas tran wdnvc210 trig v(dnvc210) val=1.65 rise=2 targ v(dnvc210) val=1.65 fall=2
rusage time
.endc
.end
