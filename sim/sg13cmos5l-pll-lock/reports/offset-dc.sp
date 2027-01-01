* DC probe: pump currents, leakage and loop filter at VCTRL = 1.19 V
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib mos_tt
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerRES.lib res_typ
.lib $PDK_ROOT/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib cap_typ
.include <workdir>/cp.spice
.include <workdir>/loop_filter.spice
.include <workdir>/vco.spice
.global sub!
Vsub sub! 0 0
Vdd vdd 0 3.3
Vuup uup 0 3.3
Vdup dup 0 0
I1up ibpup 0 10u
I2up icpup 0 10u
I3up 0 ibnup 10.000000u
I4up 0 icnup 10.000000u
Voup oup 0 1.19
Xup uup dup ibpup icpup ibnup icnup oup vdd 0 cp
Vudn udn 0 0
Vddn ddn 0 3.3
I1dn ibpdn 0 10u
I2dn icpdn 0 10u
I3dn 0 ibndn 10.000000u
I4dn 0 icndn 10.000000u
Vodn odn 0 1.19
Xdn udn ddn ibpdn icpdn ibndn icndn odn vdd 0 cp
Vuoff uoff 0 0
Vdoff doff 0 0
I1off ibpoff 0 10u
I2off icpoff 0 10u
I3off 0 ibnoff 10.000000u
I4off 0 icnoff 10.000000u
Vooff ooff 0 1.19
Xoff uoff doff ibpoff icpoff ibnoff icnoff ooff vdd 0 cp
Vumatch umatch 0 0
Vdmatch dmatch 0 3.3
I1match ibpmatch 0 10u
I2match icpmatch 0 10u
I3match 0 ibnmatch 9.991070u
I4match 0 icnmatch 9.991070u
Vomatch omatch 0 1.19
Xmatch umatch dmatch ibpmatch icpmatch ibnmatch icnmatch omatch vdd 0 cp
Vuinj uinj 0 0
Vdinj dinj 0 3.3
I1inj ibpinj 0 10u
I2inj icpinj 0 10u
I3inj 0 ibninj 12.000000u
I4inj 0 icninj 12.000000u
Voinj oinj 0 1.19
Xinj uinj dinj ibpinj icpinj ibninj icninj oinj vdd 0 cp
Vf f 0 1.19 ac 1
Xf f 0 loop_filter
Vg g 0 1.19 ac 1
R1 g nz 3.476400e+05
C1 nz 0 1.691200e-12
C2 g 0 1.001500e-13
Vv v 0 1.19
Vdv vv 0 3.3
Xv v 0 0 clk vv 0 vco
.control
set numdgt=10
op
print i(voup) i(vodn) i(vooff) i(vomatch) i(voinj)
print i(vf) i(vv)
ac lin 1 1meg 1meg
print real(i(vf)) imag(i(vf)) real(i(vg)) imag(i(vg))
ac lin 1 9.375meg 9.375meg
print real(i(vf)) imag(i(vf)) real(i(vg)) imag(i(vg))
ac lin 1 100meg 100meg
print real(i(vf)) imag(i(vf)) real(i(vg)) imag(i(vg))
.endc
.end
