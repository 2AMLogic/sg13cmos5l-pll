* Whole schematic PLL with bias_trim: start from zero supply, or the supplies-up comparison (up=1)
.param ramp_ns=2000 late=1 up=1
.param t_start=250e-9
.param t_end={t_start+ramp_ns*1e-9}
.param t_ref={late*(t_end+250e-9)}
.include pfd.spice
.include cp.spice
.include loop_filter.spice
.include vco.spice
.include divider_chain.spice
.include lock_detector.spice
.include bias_trim.spice
.include pll_top.spice
.global sub!
Vsub sub! 0 0
* six ideal supplies, ramped together; up=1 holds them at the endpoint
Vvdd_pfd vdd_pfd 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
Vvdd_cp vdd_cp 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
Vvdd_bias vdd_bias 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
Vvdd_vco vdd_vco 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
Vvdd_div vdd_div 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
Vvdd_ld vdd_ld 0 pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)
* REF: a 0-to-1 generator times the instantaneous PFD supply
Vdrive refdrive 0 pulse(0 1 {t_ref} 100p 100p 5.32333333333e-08 1.06666666667e-07)
Bref ref 0 v=v(refdrive)*v(vdd_pfd)
* band 00 and the divider program are low; high trim bits follow VDD_BIAS
Vb0 b0 0 0
Vb1 b1 0 0
Vp0 p0 0 0
Vp1 p1 0 0
Vp2 p2 0 0
Vp3 p3 0 0
Vp4 p4 0 0
Vp5 p5 0 0
Bt0 t0 0 v=v(vdd_bias)
Bt1 t1 0 v=v(vdd_bias)
Vt2 t2 0 0
* external reference: 10 uA from VDD_BIAS into IREF, rolled off linearly
* below 0.3 V of headroom (the law of sim/sg13cmos5l-bias-trim, DR-001)
Biref vdd_bias irefx i=10u*min(1,max(0,(v(vdd_bias)-v(iref))/0.3))
Viref irefx iref 0
Xpll ref p0 p1 p2 p3 p4 p5 b0 b1 t2 t1 t0 iref clk lock
+ vdd_pfd vdd_cp vdd_bias vdd_vco vdd_div vdd_ld 0 0 pll_top
* supplies-up comparison only: the presets of RECORD-002's operating-point start
.ic v(xpll.vctrl)=1.23 v(xpll.xlf.nz)=1.23
.ic v(xpll.xvco.ring1)=0.5
.ic v(xpll.xdiv.xd0.xdffq.m)=0 v(xpll.xdiv.xd0.xdffq.s)=0
.ic v(xpll.xdiv.xd0.xdffm.m)=0 v(xpll.xdiv.xd0.xdffm.s)=0
.ic v(xpll.xdiv.xd1.xdffq.m)=0 v(xpll.xdiv.xd1.xdffq.s)=0
.ic v(xpll.xdiv.xd1.xdffm.m)=0 v(xpll.xdiv.xd1.xdffm.s)=0
.ic v(xpll.xdiv.xd2.xdffq.m)=0 v(xpll.xdiv.xd2.xdffq.s)=0
.ic v(xpll.xdiv.xd2.xdffm.m)=0 v(xpll.xdiv.xd2.xdffm.s)=0
.ic v(xpll.xdiv.xd3.xdffq.m)=0 v(xpll.xdiv.xd3.xdffq.s)=0
.ic v(xpll.xdiv.xd3.xdffm.m)=0 v(xpll.xdiv.xd3.xdffm.s)=0
.ic v(xpll.xdiv.xd4.xdffq.m)=0 v(xpll.xdiv.xd4.xdffq.s)=0
.ic v(xpll.xdiv.xd4.xdffm.m)=0 v(xpll.xdiv.xd4.xdffm.s)=0
.ic v(xpll.xdiv.xd5.xdffq.m)=0 v(xpll.xdiv.xd5.xdffq.s)=0
.ic v(xpll.xdiv.xd5.xdffm.m)=0 v(xpll.xdiv.xd5.xdffm.s)=0
.ic v(xpll.xdiv.xfrt.m)=0 v(xpll.xdiv.xfrt.s)=0
